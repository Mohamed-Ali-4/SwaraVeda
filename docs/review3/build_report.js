// Mini project report, built to the department's "Format for Preparation of
// Project Report" (Times New Roman; chapter 16/18 pt, sections 16, sub-
// sections 14, body 12 justified at 1.5 spacing; margins L 1.25", R 1.0",
// T/B 0.75"; college name in the header; department, academic year and page
// number in the footer; preliminary pages in lower-case Roman numerals).
//
// usage: node build_report.js OUT.docx [pages.json]
// pages.json (optional) holds the page numbers found by a first render, so the
// contents, figure and table lists carry real numbers (see make_report.sh).
const fs = require('fs');
const path = require('path');
const {
  Document, Packer, Paragraph, TextRun, AlignmentType, Table, TableRow, TableCell, WidthType, BorderStyle,
  ImageRun, ShadingType, VerticalAlign, LevelFormat, TabStopType, Header, Footer, PageNumber, NumberFormat,
  PageBreak, SectionType, LeaderType,
} = require('docx');

const OUT = process.argv[2];
const PAGES = process.argv[3] && fs.existsSync(process.argv[3]) ? JSON.parse(fs.readFileSync(process.argv[3], 'utf8')) : {};
const ROOT = path.resolve(__dirname, '..', '..');
const A = (p) => path.join(ROOT, p);
const F = 'Times New Roman';
const YEAR = '2026-27';
const TEXT_W = 8640; // A4 width 11906 - 1800 left - 1440 right, in DXA (twips)

// ---------------------------------------------------------------- helpers
const r = (text, o = {}) => new TextRun({ text, font: F, size: (o.size || 12) * 2, bold: o.b, italics: o.i,
  superScript: o.sup, subScript: o.sub, break: o.br });
// **bold**, *italic*, _{sub}, ^{sup}
function runs(str, size = 12) {
  const out = [];
  const re = /\*\*(.+?)\*\*|\*(.+?)\*|_\{((?:[^{}]|\{[^{}]*\})+)\}|\^\{((?:[^{}]|\{[^{}]*\})+)\}/g;
  let last = 0; let m;
  while ((m = re.exec(str))) {
    if (m.index > last) out.push(r(str.slice(last, m.index), { size }));
    if (m[1]) out.push(r(m[1], { size, b: true }));
    else if (m[2]) out.push(r(m[2], { size, i: true }));
    else if (m[3]) out.push(r(m[3], { size, sub: true }));
    else if (m[4]) out.push(r(m[4], { size, sup: true }));
    last = re.lastIndex;
  }
  if (last < str.length) out.push(r(str.slice(last), { size }));
  return out;
}
const LINE15 = { line: 360 };
const P = (str, o = {}) => new Paragraph({ children: runs(str, o.size || 12), alignment: o.align || AlignmentType.JUSTIFIED,
  spacing: { ...LINE15, before: 0, after: o.after ?? 160 }, indent: o.indent, keepNext: o.keepNext });
const C = (str, o = {}) => P(str, { ...o, align: AlignmentType.CENTER });
const blank = (n = 1) => Array.from({ length: n }, () => new Paragraph({ children: [r('')], spacing: { after: 0 } }));
const pageBreak = () => new Paragraph({ children: [new PageBreak()] });
const Bul = (str) => new Paragraph({ children: runs(str), numbering: { reference: 'bul', level: 0 },
  alignment: AlignmentType.JUSTIFIED, spacing: { ...LINE15, after: 60 } });
const Num = (str, ref = 'num') => new Paragraph({ children: runs(str), numbering: { reference: ref, level: 0 },
  alignment: AlignmentType.JUSTIFIED, spacing: { ...LINE15, after: 60 } });
let numRefs = 0;
const numbered = (items) => { const ref = `n${++numRefs}`; NUMS.push(ref); return items.map((t) => Num(t, ref)); };
const NUMS = [];

// Headings, figures and tables are recorded for the contents lists.
const TOC = []; const LOF = []; const LOT = [];
let chap = 0; let sec = 0; let sub = 0; let figN = 0; let tabN = 0;
function chapter(title) {
  chap += 1; sec = 0; figN = 0; tabN = 0;
  TOC.push({ level: 0, label: `${chap}`, text: title, key: `ch${chap}` });
  return [
    new Paragraph({ children: [r(`CHAPTER ${chap}`, { size: 16, b: true })], alignment: AlignmentType.CENTER, pageBreakBefore: true, spacing: { after: 120 }, keepNext: true }),
    new Paragraph({ children: [r(title.toUpperCase(), { size: 18, b: true })], alignment: AlignmentType.CENTER, spacing: { after: 360 }, keepNext: true }),
  ];
}
function section(title) {
  sec += 1; sub = 0;
  const label = `${chap}.${sec}`;
  TOC.push({ level: 1, label, text: title, key: `s${label}` });
  return new Paragraph({ children: [r(`${label}  ${title}`, { size: 16, b: true })], spacing: { before: 240, after: 160, ...LINE15 }, keepNext: true });
}
function subsection(title) {
  sub += 1;
  const label = `${chap}.${sec}.${sub}`;
  TOC.push({ level: 2, label, text: title, key: `s${label}` });
  return new Paragraph({ children: [r(`${label}  ${title}`, { size: 14, b: true })], spacing: { before: 180, after: 120, ...LINE15 }, keepNext: true });
}
function figure(file, caption, widthIn = 6.0) {
  figN += 1;
  const num = `${chap}.${figN}`;
  LOF.push({ num, text: caption, key: `f${num}` });
  const buf = fs.readFileSync(A(file));
  const { w, h } = imageSize(buf);
  let wpx = widthIn * 96; let hpx = wpx * h / w;
  if (hpx > 6.2 * 96) { hpx = 6.2 * 96; wpx = hpx * w / h; }
  return [
    new Paragraph({ children: [new ImageRun({ data: buf, type: file.endsWith('.png') ? 'png' : 'jpg', transformation: { width: Math.round(wpx), height: Math.round(hpx) },
      altText: { title: caption, description: caption, name: `Fig ${num}` } })], alignment: AlignmentType.CENTER, spacing: { before: 120, after: 60 }, keepNext: true }),
    new Paragraph({ children: [r(`Fig ${num}: ${caption}`, { size: 12, b: true })], alignment: AlignmentType.CENTER, spacing: { after: 240 } }),
  ];
}
function imageSize(buf) {
  if (buf[0] === 0x89) return { w: buf.readUInt32BE(16), h: buf.readUInt32BE(20) };
  let i = 2; // JPEG: walk the markers to the frame header
  while (i < buf.length) {
    const marker = buf[i + 1]; const len = buf.readUInt16BE(i + 2);
    if (marker >= 0xc0 && marker <= 0xc3) return { h: buf.readUInt16BE(i + 5), w: buf.readUInt16BE(i + 7) };
    i += 2 + len;
  }
  throw new Error('unknown image size');
}
const thin = { style: BorderStyle.SINGLE, size: 4, color: '000000' };
function table(caption, rows, widths, o = {}) {
  tabN += 1;
  const num = `${chap}.${tabN}`;
  LOT.push({ num, text: caption, key: `t${num}` });
  const total = widths.reduce((a, b) => a + b, 0);
  const scale = TEXT_W / total;
  const w = widths.map((x) => Math.floor(x * scale));
  w[w.length - 1] += TEXT_W - w.reduce((a, b) => a + b, 0);
  const size = o.size || 11;
  return [
    new Paragraph({ children: [r(`Table ${num}: ${caption}`, { size: 12, b: true })], alignment: AlignmentType.CENTER, spacing: { before: 120, after: 120 }, keepNext: true }),
    new Table({
      width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: w,
      rows: rows.map((row, i) => new TableRow({
        tableHeader: i === 0, cantSplit: true,
        children: row.map((c, j) => new TableCell({
          width: { size: w[j], type: WidthType.DXA }, verticalAlign: VerticalAlign.CENTER,
          margins: { top: 50, bottom: 50, left: 90, right: 90 },
          borders: { top: thin, bottom: thin, left: thin, right: thin },
          shading: i === 0 ? { type: ShadingType.CLEAR, fill: 'D9D9D9', color: 'auto' } : undefined,
          children: [new Paragraph({ children: runs(i === 0 ? `**${c}**` : c, size),
            alignment: (o.center || []).includes(j) || i === 0 ? AlignmentType.CENTER : AlignmentType.LEFT, keepNext: i < rows.length - 1 })],
        })),
      })),
    }),
    new Paragraph({ children: [r('')], spacing: { after: 160 } }),
  ];
}
const Eq = (str, n) => new Paragraph({
  children: [r('\t'), ...runs(str), r(`\t(${n})`)],
  tabStops: [{ type: TabStopType.CENTER, position: TEXT_W / 2 }, { type: TabStopType.RIGHT, position: TEXT_W }],
  spacing: { before: 120, after: 160 },
});
function algo(title, lines) {
  const rows = [new TableRow({ cantSplit: true, children: [new TableCell({
    width: { size: TEXT_W, type: WidthType.DXA }, margins: { top: 80, bottom: 80, left: 140, right: 140 },
    borders: { top: thin, bottom: thin, left: thin, right: thin },
    children: [new Paragraph({ children: runs(`**${title}**`), spacing: { after: 80 } }),
      ...lines.map((l) => new Paragraph({ children: runs(l.replace(/^\s+/, ''), 11), indent: /^\s/.test(l) ? { left: 400 } : undefined, spacing: { after: 30, line: 300 } }))],
  })] })];
  return [new Table({ width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: [TEXT_W], rows }), new Paragraph({ children: [r('')], spacing: { after: 160 } })];
}
const pageOf = (key) => (PAGES[key] !== undefined ? String(PAGES[key]) : '0');
function listLine(left, right, size, indent = 0, bold = false) {
  return new Paragraph({
    children: [r(left, { size, b: bold }), r('\t'), r(right, { size, b: bold })],
    tabStops: [{ type: TabStopType.RIGHT, position: TEXT_W, leader: LeaderType.DOT }],
    indent: { left: indent, hanging: 0 }, spacing: { ...LINE15, after: 0 },
  });
}
const heading = (text, key) => {
  if (key) TOC.push({ level: -1, text, key });
  return new Paragraph({ children: [r(text, { size: 16, b: true })], alignment: AlignmentType.CENTER, spacing: { after: 360 }, pageBreakBefore: true });
};

// ---------------------------------------------------------------- people
const TEAM = [['Laksh Yadav', '1RF24CS094'], ['Mikul Swamy', '1RF24CS103'], ['Mohamad Aashim', '1RF24CS105'], ['Mohamed Ali', '1RF24CS106']];
const TITLE = 'SwaraVeda: A Community-Driven Digital Archive for Endangered Indian Dialects';
const GUIDE = ['Mrs. Priyanka K R', 'Assistant Professor', 'Department of Computer Science and Engineering'];
const NO_BORDER = { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' };
const NO_BORDERS = { top: NO_BORDER, bottom: NO_BORDER, left: NO_BORDER, right: NO_BORDER };
// Team names and USNs. On the cover: a centred two-column block. On the declaration:
// Name / USN / Signature columns with a heading row and a line to sign on.
function teamTable(withSign) {
  const w = withSign ? [3300, 2300, 3066] : [3000, 2000];
  const total = w.reduce((a, b) => a + b, 0);
  const cell = (text, j, head) => new TableCell({
    width: { size: w[j], type: WidthType.DXA }, verticalAlign: VerticalAlign.BOTTOM,
    borders: head ? { ...NO_BORDERS, bottom: { style: BorderStyle.SINGLE, size: 6, color: '000000' } }
      : (withSign && j === 2 ? { ...NO_BORDERS, bottom: { style: BorderStyle.DOTTED, size: 4, color: '808080' } } : NO_BORDERS),
    margins: { left: 120, right: 120 },
    children: [new Paragraph({ children: [r(text, { size: 12, b: head || j === 0 })],
      alignment: withSign ? (j === 0 ? AlignmentType.LEFT : AlignmentType.CENTER) : (j === 0 ? AlignmentType.LEFT : AlignmentType.RIGHT),
      spacing: { before: withSign && !head ? 200 : 0, after: withSign ? 80 : 60 } })],
  });
  const rows = (withSign ? [['Name', 'USN', 'Signature', true]] : []).concat(TEAM.map(([n, u]) => [n, u, '', false]));
  return new Table({
    width: { size: total, type: WidthType.DXA }, columnWidths: w, alignment: AlignmentType.CENTER,
    rows: rows.map(([n, u, sgn, head]) => new TableRow({ children: [n, u, ...(withSign ? [sgn] : [])].map((c, j) => cell(c, j, head)) })),
  });
}
const logo = () => new Paragraph({ children: [new ImageRun({ data: fs.readFileSync(A('docs/review3/assets/rvitm_logo.png')), type: 'png', transformation: { width: 300, height: 86 }, altText: { title: 'RVITM', description: 'RV Institute of Technology and Management logo', name: 'logo' } })], alignment: AlignmentType.CENTER, spacing: { after: 200 } });

const vtuLogo = () => new Paragraph({ children: [new ImageRun({ data: fs.readFileSync(A('docs/review3/assets/vtu_logo.png')), type: 'png', transformation: { width: 104, height: 104 }, altText: { title: 'VTU', description: 'Visvesvaraya Technological University logo', name: 'vtu-logo' } })], alignment: AlignmentType.CENTER, spacing: { after: 200 } });

// ---------------------------------------------------------------- cover
const cover = [
  C('**VISVESVARAYA TECHNOLOGICAL UNIVERSITY**', { size: 14, after: 0 }),
  C('Jnana Sangama, Belagavi - 590018', { after: 160 }),
  vtuLogo(),
  C('A Mini Project Report (BCS586) on', { size: 13, after: 120 }),
  C(`**${TITLE}**`, { size: 18, after: 300 }),
  C('*Submitted in partial fulfilment of the requirements for the award of the degree of*', { after: 0 }),
  C('**BACHELOR OF ENGINEERING**', { size: 14, after: 0 }),
  C('in', { after: 0 }),
  C('**COMPUTER SCIENCE AND ENGINEERING**', { size: 14, after: 240 }),
  C('Submitted by', { after: 120 }),
  teamTable(false),
  C('Under the guidance of', { after: 60 }),
  C(`**${GUIDE[0]}**`, { after: 0 }), C(GUIDE[1], { after: 0 }), C(GUIDE[2], { after: 300 }),
  logo(),
  C('**DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING**', { size: 13, after: 0 }),
  C('**RV INSTITUTE OF TECHNOLOGY AND MANAGEMENT**', { size: 13, after: 0 }),
  C('JP Nagar 8th Phase, Kothanur, Bengaluru - 560076', { after: 0 }),
  C(`**${YEAR}**`, { size: 13, after: 0 }),
];

// ---------------------------------------------------------------- preliminary pages
const certificate = [
  logo(),
  C('**DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING**', { size: 14, after: 300 }),
  C('**CERTIFICATE**', { size: 16, after: 300 }),
  P(`Certified that the mini project work titled **"${TITLE}"** is carried out by **Laksh Yadav (1RF24CS094), Mikul Swamy (1RF24CS103), Mohamad Aashim (1RF24CS105)** and **Mohamed Ali (1RF24CS106)**, bonafide students of RV Institute of Technology and Management, Bengaluru, in partial fulfilment of the requirements of the Mini Project (BCS586) of the Bachelor of Engineering in Computer Science and Engineering of the Visvesvaraya Technological University, Belagavi, during the academic year ${YEAR}. It is certified that all corrections and suggestions indicated during the internal assessment have been incorporated in the report. The project report has been approved as it satisfies the academic requirements in respect of the mini project work prescribed for the said degree.`),
  ...blank(4),
  new Table({
    width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: [2880, 2880, 2880],
    rows: [new TableRow({ children: [
      ['Signature of the Guide', GUIDE[0], GUIDE[1]],
      ['Signature of the HOD', 'Head of the Department', 'Dept. of CSE, RVITM'],
      ['Signature of the Principal', 'Principal', 'RVITM, Bengaluru'],
    ].map((lines) => new TableCell({ width: { size: 2880, type: WidthType.DXA },
      borders: { top: { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' }, bottom: { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' }, left: { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' }, right: { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' } },
      children: lines.map((l, k) => new Paragraph({ children: [r(l, { size: 12, b: k === 0 })], alignment: AlignmentType.CENTER })) })) })],
  }),
  ...blank(3),
  C('**External Viva**', { size: 13, after: 200 }),
  new Table({
    width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: [4320, 4320],
    rows: [['Name of the Examiners', 'Signature with Date'], ['1.', ''], ['2.', '']].map((row, i) => new TableRow({ children: row.map((c) => new TableCell({
      width: { size: 4320, type: WidthType.DXA }, borders: { top: { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' }, bottom: { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' }, left: { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' }, right: { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' } },
      children: [new Paragraph({ children: [r(c, { b: i === 0 })], spacing: { after: 300 } })] })) })),
  }),
];

const declaration = [
  heading('DECLARATION'),
  P(`We, the students of the fifth semester B.E. in Computer Science and Engineering, RV Institute of Technology and Management, Bengaluru, hereby declare that the mini project titled **"${TITLE}"** has been carried out by us and submitted in partial fulfilment of the requirements of the Mini Project (BCS586) of the Bachelor of Engineering in Computer Science and Engineering of the Visvesvaraya Technological University, Belagavi, during the academic year ${YEAR}. We further declare that the work reported here has not been submitted, in part or in full, for the award of any other degree or diploma, and that all sources used are acknowledged in the references.`),
  ...blank(1),
  P('Place: Bengaluru', { after: 0 }), P('Date:', { after: 400 }),
  teamTable(true),
];

const acknowledgement = [
  heading('ACKNOWLEDGEMENT'),
  P('The successful completion of this project would not have been possible without the guidance and support of many people, and we take this opportunity to thank them.'),
  P('We thank the **Management of RV Institute of Technology and Management** and our **Principal** for providing the infrastructure and an environment that encourages project work.'),
  P('We thank the **Head of the Department of Computer Science and Engineering** for constant encouragement and for the facilities provided in the department.'),
  P(`We express our sincere gratitude to our guide, **${GUIDE[0]}**, ${GUIDE[1]}, Department of Computer Science and Engineering, for her valuable guidance, patient reviews and suggestions at every stage of this project and of the accompanying conference paper.`),
  P('We thank the project coordinators and the review panel members for their feedback during the reviews, and all the teaching and non-teaching staff of the department for their help.'),
  P('We are grateful to the speakers who shared their voices for testing the archive, and to our families and friends for their support throughout the project.'),
  ...blank(2),
  ...TEAM.map(([n, u]) => new Paragraph({ children: [r(`${n} (${u})`, { b: true })], alignment: AlignmentType.RIGHT, spacing: { after: 60 } })),
];

const abstract = [
  heading('ABSTRACT', 'abstract'),
  P('Most of India\'s spoken varieties have little or no written text: the 2011 Census recorded 19,569 mother tongues, and many dialects such as Tulu, Kodava and Beary survive mainly through songs, rituals and everyday speech. Multilingual speech recognition (Automatic Speech Recognition, ASR) models such as Whisper cover the major Indian languages but none of these dialects, and manual transcription by linguists is slow, so field recordings remain unused. A practical workaround is to transcribe a dialect as if it were a related supported language, the proxy language, but the best choice of proxy is not obvious, and existing documentation tools neither draft transcripts with large pretrained models nor collect separate consents for listening and for AI training.'),
  P('We designed and implemented SwaraVeda, a consent-first community web archive. It is a React and TypeScript single-page application with a FastAPI service, a PostgreSQL database with the pgvector extension and object storage (Supabase). Members record speech in the browser, also offline, with two separate consents. The audio is cleaned with ffmpeg (16 kHz mono, 80 Hz high-pass filter, loudness normalisation to -18 LUFS, Opus encoding), and our speech assistant Vani drafts a time-aligned transcript with Whisper large-v3 using the dialect\'s proxy language. Native speakers correct every passage while listening and verifiers approve it; passages can be searched by words (PostgreSQL full-text search) and by meaning (multilingual sentence embeddings with cosine distance), and verified, consented passages are exported as a training dataset. Because every passage keeps both the machine draft and the human correction, we proposed using this correction effort, the character error rate (CER) between draft and correction, to rank candidate proxy languages for each dialect, and built this selection into the archive.'),
  P('The archive was deployed on Vercel, Render and Supabase with a catalogue of 139 dialects, and 127 automated tests cover it. Pre-processing reduced a 2 MB stereo recording to 24 KB. On 100 utterances of Odia, an Indian language that Whisper does not support, from the public FLEURS benchmark, correction effort selected Hindi rather than the related Bengali and Assamese and lowered the CER from 44.6% with automatic language identification to 37.7% (a reduction of 6.9 points, 95% confidence interval 4.2 to 9.6 points), while Assamese, a close relative of Odia, performed worst at 60.7%. The work was written up as a conference paper submitted to NCDTE 2026.'),
];

// ---------------------------------------------------------------- chapters
const B = [];
// 1 ---------------------------------------------------------------------------
B.push(...chapter('Introduction'));
B.push(P('Language is the main carrier of a community\'s memory. In India, a large part of that memory is held in varieties that are spoken but rarely written: lullabies, harvest songs, ritual chants, folk epics and the vocabulary of farming, fishing and medicine. When the last fluent speakers of such a variety pass away, this knowledge is lost with them. Digital technology can help preserve it, but only if the tools fit the reality of these communities: speakers who may not read or write the language, recordings made on phones in villages without reliable internet, and a natural wish to decide how their voices are used. This report describes SwaraVeda, a web archive built for that reality, and a method for improving its automatic transcripts that emerged from building it.'));
B.push(section('Background'));
B.push(P('The 2011 Census of India recorded 19,569 raw mother tongues; after linguistic scrutiny these were grouped into 1,369 rationalised mother tongues and classified under 121 languages [1]. Many of the remaining varieties are spoken by small and ageing communities, and UNESCO\'s Atlas of the World\'s Languages in Danger lists close to two hundred Indian languages as vulnerable or endangered [2]. Examples close to our institution include Tulu, spoken in coastal Karnataka and known for its oral *paddana* epics, Kodava in Kodagu, and Beary, a variety of the Muslim community of the Karnataka coast.'));
B.push(P('Speech technology has advanced rapidly. Whisper, trained on 680,000 hours of weakly labelled audio, transcribes about one hundred languages [3], and Meta\'s Massively Multilingual Speech (MMS) project extends recognition to over 1,100 languages [4]. These models, however, still cover only languages with enough written or transcribed data. None of the dialects above has its own language code in Whisper, and only recent models fine-tuned on new Indian corpora begin to include a few of them [5].'));
B.push(section('State of the Art'));
B.push(P('Three lines of work are relevant. First, language documentation tools such as Aikuma [6], LIG-Aikuma [7] and ELPIS [8] help linguists record, respeak and transcribe endangered languages, and train recognisers with toolkits such as Kaldi [9]. Second, crowdsourced corpora such as Mozilla Common Voice [10], Karya [11] and the Kathbath corpus of IndicSUPERB [12] collect read speech for many languages, including Indian ones. Third, self-supervised models such as wav2vec 2.0 [13] and IndicWav2Vec [14] reduce the amount of labelled speech needed for a new language. For a language without its own model, the common practice is to reuse the language tag of the closest supported language; recent work combines several tags using the model\'s predicted language probabilities [15] or studies how much transfer between Indic varieties depends on their linguistic distance [16]. Chapter 2 reviews these works in detail.'));
B.push(section('Unresolved Issues and Emerging Opportunities'));
B.push(Bul('**Read speech needs written prompts.** Crowdsourced corpora ask volunteers to read sentences aloud, which an unwritten dialect cannot supply, and they miss songs, stories and conversation.'));
B.push(Bul('**Documentation tools do not use pretrained models for drafting.** A linguist still transcribes or curates every recording by hand.'));
B.push(Bul('**The choice of proxy language is made once, by intuition.** It is based on script or family, for example Tulu with Kannada, and is not checked against data.'));
B.push(Bul('**Consent is usually all or nothing.** Speakers may be happy for their community to listen but not for their voice to train a commercial model.'));
B.push(P('At the same time, hosted speech and language models are now cheap to call, browsers can record and store audio offline, and managed databases offer vector search. Together these make it possible for a small team to build an archive that drafts transcripts automatically and lets the community do the rest.'));
B.push(section('Motivation'));
B.push(P('Members of our team grew up hearing languages at home that they rarely see written. While testing Whisper on short recordings, we noticed that the quality of the draft depended strongly on which language we told the model to use, and that the obvious choice was not always the best. Since every correction a native speaker makes already measures how wrong the draft was, we asked whether the archive itself could learn which proxy language suits each dialect. This combination of a social need and a measurable technical question motivated the project.'));
B.push(section('Problem Statement and Objectives'));
B.push(P('**Problem statement.** There is no simple, consent-aware platform where communities can record endangered dialects, obtain machine-drafted transcripts, correct and verify them, and turn them into a reusable dataset for speech technology; and there is no method to choose, from data, the proxy language with which each unsupported dialect should be transcribed.'));
B.push(P('The objectives of the project are:', { after: 60, keepNext: true }));
B.push(...numbered([
  'To collect recordings in the browser or by upload, with two separate consents (public listening and AI training), also without an internet connection.',
  'To clean the audio and generate timestamped transcripts automatically with a speech assistant, Vani.',
  'To let native speakers correct, and verifiers approve, every passage, keeping the machine draft beside the correction.',
  'To make the archive searchable by words and by meaning, with playback of the matching passage.',
  'To select each dialect\'s proxy language from the correction effort of the community, and to export verified, consented passages as a training dataset.',
]));
B.push(P('**Scope.** The project covers the web application, its server, database and AI pipeline, a catalogue of Indian dialects, and an evaluation of the proxy-selection method. Training a new speech model on the exported data, speaker diarisation and an interface in Indian languages are left for future work.', { after: 160 }));
B.push(section('Methodology in Brief'));
B.push(P('We followed an iterative, incremental process. Requirements were collected from the literature and from the needs of contributors, native-speaker correctors, verifiers and administrators. We designed a three-tier architecture (Chapter 4), implemented the backend and frontend in short cycles with automated tests and continuous integration (Chapter 5), deployed each increment, and tested the full record, transcribe, correct and verify cycle in the browser. Finally, we formalised the proxy-selection method (Chapter 3) and evaluated it on a public benchmark (Chapter 6).'));
B.push(section('Organisation of the Report'));
B.push(P('Chapter 2 surveys the literature. Chapter 3 presents the theory: speech recognition with Whisper, edit distance and error rates, semantic search, and the correction-effort method. Chapter 4 describes the requirements and the design with architecture and UML diagrams. Chapter 5 explains the implementation. Chapter 6 reports testing and results, including the proxy-selection benchmark. Chapter 7 concludes, and the appendices give the CO-PO and SDG mappings and the project outcomes.'));

// 2 ---------------------------------------------------------------------------
B.push(...chapter('Literature Survey'));
B.push(P('This chapter reviews the work our project builds on, grouped by theme, and identifies the gap SwaraVeda addresses. Table 2.1 summarises the main works, their methods and their limitations for unwritten dialects.'));
B.push(section('Tools for Language Documentation'));
B.push(P('Bird *et al.* introduced Aikuma, an Android app for recording speech, respeaking it slowly and translating it orally, so that speakers of endangered languages can build parallel corpora without writing [6]. Blachon *et al.* extended it as LIG-Aikuma, adding elicitation from text and images and using it for field collection in Congo-Brazzaville [7]. Foley *et al.* built ELPIS, which lets documentary linguists train Kaldi-based [9] recognisers on their own transcribed recordings without programming [8]. These tools are valuable for linguists but assume that a linguist transcribes or curates the data; they do not use a large pretrained model to produce a first draft for a community to correct, and they do not address the choice of proxy language.'));
B.push(section('Crowdsourced Speech Corpora'));
B.push(P('Mozilla Common Voice collects read sentences from volunteers in more than one hundred languages and validates each clip by community votes [10]. Abraham *et al.* showed with Karya that low-income workers in India can provide high-quality speech data for low-resource languages when paid fairly [11]. Javed *et al.* released IndicSUPERB with the Kathbath corpus of read speech in 12 Indian languages [12]. All three rely on written prompts, which unwritten dialects lack, and none captures songs, stories or spontaneous conversation, which are the genres most at risk.'));
B.push(section('Multilingual and Low-Resource Speech Recognition'));
B.push(P('wav2vec 2.0 learns speech representations from unlabelled audio and can be fine-tuned with as little as ten minutes of labelled data [13]. IndicWav2Vec pre-trains this model on 40 Indian languages and reaches strong results on nine of them [14]. MMS scales recognition to over 1,100 languages with small language-specific adapters, trained mostly on readings of religious texts [4]. Whisper is an encoder-decoder Transformer trained on 680,000 hours of weakly supervised audio; it outputs timestamps and translations and is robust to noise, but it supports only about one hundred languages and may produce fluent but wrong text in languages it has not seen [3]. Fine-tuned models such as SraVaani begin to cover dialects from the Vaani corpus [5]. All these approaches need labelled data or a supported language identifier for every target variety.'));
B.push(section('Choosing a Stand-in Language'));
B.push(P('When fine-tuning is not possible, practitioners transcribe an unsupported language with the tag of the closest supported language. Huang *et al.* improve on this by combining the embeddings of several language tags, weighted by Whisper\'s predicted language probabilities [15]. Dhasmana *et al.* study 30 Indic varieties of the Vaani corpus and find that phylogenetic distance explains cross-lingual transfer only in part [16]. Kumar *et al.* compare recognisers for Awadhi, Bhojpuri, Braj and Magahi against a zero-shot Hindi system [17], and Rajkhowa *et al.* transliterate the unwritten Lambani and Soliga languages of Karnataka into Kannada script [18]. These works choose or combine languages from linguistic similarity or model probabilities, once and offline; none uses the correction effort of community post-editing, or updates the choice as verified data grows.'));
B.push(section('Search and Data Governance'));
B.push(P('Sentence-BERT produces sentence embeddings that can be compared by cosine similarity [19], and multilingual variants trained by knowledge distillation map sentences in 50+ languages into one space [20]; the pgvector extension adds such vector search to PostgreSQL [21]. On governance, the CARE principles argue that data about Indigenous peoples should serve collective benefit and remain under community authority [22]. Many collection efforts nevertheless record a single consent that covers every use.'));
B.push(...table('Summary of the literature survey', [
  ['Work', 'Method', 'Use', 'Limitation for unwritten dialects'],
  ['Bird et al., 2014 [6]', 'Mobile recording, respeaking, oral translation', 'Field documentation', 'No machine drafting; linguist curates'],
  ['Foley et al., 2018 [8]', 'Kaldi HMM-DNN training for linguists', 'Recognisers for documented languages', 'Needs hours of transcribed audio'],
  ['Ardila et al., 2020 [10]', 'Crowdsourced read speech, vote validation', 'Corpora in 100+ languages', 'Needs written prompts'],
  ['Baevski et al., 2020 [13]', 'Self-supervised pre-training + CTC', 'Low-resource ASR', 'Still needs labelled data per language'],
  ['Javed et al., 2022 [14]', 'wav2vec 2.0 on 40 Indian languages', 'ASR for scheduled languages', 'Dialects not covered'],
  ['Radford et al., 2023 [3]', 'Weakly supervised Transformer', 'Transcription with timestamps', 'About 100 languages; none of these dialects'],
  ['Pratap et al., 2024 [4]', 'wav2vec 2.0 + language adapters', '1,100+ languages', 'Mostly read religious speech'],
  ['Huang et al., 2025 [15]', 'Weighted mix of language-tag embeddings', 'Unseen languages in Whisper', 'Uses model probabilities, fixed offline'],
  ['Dhasmana et al., 2026 [16]', 'Transfer study on 30 Vaani varieties', 'Choosing source languages', 'Linguistic distance only partly predictive'],
], [2200, 2600, 2000, 2600], { size: 10 }));
B.push(section('Research Gap'));
B.push(P('From the survey we identified the following gap. Existing systems either rely on written prompts, or on linguists to transcribe, or on a proxy language chosen by intuition. To the best of our knowledge, based on a search of IEEE Xplore, the ACL Anthology and arXiv in November 2026, no system combines AI drafting, community correction and dual consent for unwritten Indian dialects, and none selects the proxy language from the correction effort of community post-editing or keeps that choice up to date as verified data grows. SwaraVeda addresses both parts of this gap.'));

// 3 ---------------------------------------------------------------------------
B.push(...chapter('Theory and Fundamentals'));
B.push(P('This chapter explains the concepts the system is built on: how a modern speech recogniser produces a transcript, how the quality of a transcript is measured, how passages are searched by meaning, and how these combine into our proxy-selection method.'));
B.push(section('Speech Recognition with Whisper'));
B.push(P('Whisper is an encoder-decoder Transformer [3]. The audio is resampled to 16 kHz, split into 30-second windows and converted to an 80-channel log-Mel spectrogram. The encoder turns the spectrogram into a sequence of hidden states, and the decoder generates text tokens one by one, conditioned on special tokens that state the task (transcribe or translate), whether to output timestamps, and the **language**. When the language token is omitted, Whisper first predicts it from the audio. For a dialect without its own token, the language token we pass is therefore the proxy language: it decides which vocabulary, spelling and script the decoder favours. We run Whisper large-v3 with temperature 0 (greedy decoding) and segment-level timestamps, through the Groq API.'));
B.push(section('Audio Pre-processing'));
B.push(P('Field recordings vary widely in format, loudness and background noise. Before recognition, every recording is converted to 16 kHz mono, matching Whisper\'s input; a high-pass filter at 80 Hz removes rumble from wind and handling; loudness is normalised to -18 LUFS following the EBU R 128 recommendation [23], so that quiet and loud recordings reach the model at similar levels; and the result is encoded as Opus at 32 kbit/s, which keeps speech intelligible while staying well under the 25 MB upload limit of the recognition API. The audio is not trimmed, so timestamps match the original recording.'));
B.push(section('Edit Distance and Error Rates'));
B.push(P('The Levenshtein edit distance ED(*a*, *b*) between two sequences is the minimum number of insertions, deletions and substitutions that turn *a* into *b* [24]. It is computed by dynamic programming: with D(*i*, *j*) the distance between the first *i* symbols of *a* and the first *j* symbols of *b*,'));
B.push(Eq('D(i, j) = min{ D(i-1, j) + 1,  D(i, j-1) + 1,  D(i-1, j-1) + [a_{i} ≠ b_{j}] }', '3.1'));
B.push(P('with D(*i*, 0) = *i* and D(0, *j*) = *j*. Over characters, the **character error rate** (CER) of a draft *h* against a reference *r* is ED(*h*, *r*) / |*r*|; over words, the same ratio gives the **word error rate** (WER). Both can exceed 100% when the draft has many insertions. For a set of passages we use the micro-average, the total number of edits divided by the total reference length, so that long passages weigh more than short ones. Before scoring, both texts are normalised: Unicode NFC form, lower case, punctuation removed and spaces collapsed.', { indent: undefined }));
B.push(section('Semantic Search with Sentence Embeddings'));
B.push(P('Keyword search finds a passage only if it contains the exact word typed. To search by meaning, each passage is mapped by a multilingual MiniLM sentence encoder [19], [20] to a 384-dimensional vector, so that passages with similar meaning lie close together even across languages and scripts. A query is embedded the same way, and passages are ranked by cosine distance 1 - (*u*·*v*) / (|*u*||*v*|), computed in the database by pgvector [21]. Exact-word search uses PostgreSQL full-text search with the language-neutral *simple* configuration and ts_rank ranking.'));
B.push(section('Correction Effort as a Proxy-Selection Signal'));
B.push(P('Let *d* be a dialect and *L*(*d*) a small set of candidate proxy languages, chosen by script and family (for Tulu, {Kannada, Malayalam}). For a verified passage *s* of dialect *d*, let *r*_{s} be the human correction and *h*_{s}(ℓ) the draft produced with proxy ℓ. The **correction effort** of proxy ℓ for dialect *d* is the micro-averaged character error rate over the verified passages:'));
B.push(Eq('C(d, ℓ) = Σ_{s} ED(h_{s}(ℓ), r_{s}) / Σ_{s} |r_{s}|', '3.2'));
B.push(P('and the archive assigns to each dialect the proxy with the lowest effort:'));
B.push(Eq('ℓ_{best}(d) = argmin_{ℓ ∈ L(d) ∪ {auto}} C(d, ℓ)', '3.3'));
B.push(P('where "auto" lets Whisper identify the language itself and serves as the no-hint baseline. In normal operation each passage is transcribed only with the current proxy, so C(*d*, ℓ) is observed for one ℓ only. To compare candidates, the stored audio of a sample of verified passages is transcribed again with every candidate. This costs only recognition calls, because the human reference *r*_{s} already exists: the method needs **no labelling beyond the community\'s normal work**, and it can be repeated as the number of verified passages grows. We select by CER rather than WER because unwritten dialects have unstable word boundaries, so whether a sequence is written as one word or two says little about the quality of the draft.'));

// 4 ---------------------------------------------------------------------------
B.push(...chapter('System Design'));
B.push(P('This chapter states the requirements of SwaraVeda and presents its design: the architecture, the data model and the main interactions, documented with UML and data-flow diagrams in the style of Pressman [25].'));
B.push(section('Requirements'));
B.push(subsection('Users and roles'));
B.push(P('The system serves four kinds of users. A **contributor** records or uploads audio and corrects transcripts. A **native-speaker corrector** is a contributor who knows the dialect. A **verifier** approves corrected passages, sees correction statistics and exports data. An **administrator** manages dialects and user roles. Visitors who are not signed in can browse public recordings.'));
B.push(subsection('Functional requirements'));
B.push(...numbered([
  'Register and sign in with e-mail and password, phone number or Google account.',
  'Record in the browser with a live level meter, or upload audio or phone video up to 200 MB; save recordings offline and upload them later.',
  'Record title, dialect, speaker, age group, genre, place and date, and two separate consents.',
  'Pre-process and transcribe each recording in the background with visible progress.',
  'Play a recording with its transcript synchronised; correct a passage while it loops; suggest translation and transliteration.',
  'Move passages through the states needs correction, needs verification and verified; list waiting passages in a review queue.',
  'Search by exact words and by meaning, and play the matching passage.',
  'Show correction effort per dialect, compare candidate proxy languages and switch the proxy.',
  'Export verified passages with AI-training consent as JSON Lines or CSV.',
]));
B.push(subsection('Non-functional requirements'));
B.push(Bul('**Privacy:** recordings without public-listening consent are visible only to their uploader, verifiers and administrators, and never appear in search; exports include only AI-training consent.'));
B.push(Bul('**Cost:** the server must run without a GPU on free hosting tiers, by calling hosted models.'));
B.push(Bul('**Availability offline:** the app must open and record without a connection.'));
B.push(Bul('**Usability:** large controls, keyboard shortcuts for correction, and pages that work on phones.'));
B.push(Bul('**Maintainability:** automated tests for every endpoint and continuous integration on every pull request.'));
B.push(section('System Architecture'));
B.push(P('SwaraVeda is a three-tier web application (Fig 4.1). A React and TypeScript single-page application runs in the browser and talks to the server over REST with JSON Web Tokens. A stateless FastAPI service handles authentication, recordings, review, search, export and background jobs. PostgreSQL with the pgvector extension stores the data, and an object store holds the audio (both on Supabase). The browser uploads audio straight to storage through a short-lived signed URL, so large files never pass through the server. Speech recognition, translation and embeddings run through hosted model APIs. Fig 4.2 shows the system in its context as an architectural context diagram.'));
B.push(...figure('docs/SwaraVeda_Architecture.png', 'System architecture and methodology of SwaraVeda'));
B.push(...figure('docs/diagrams/1_architectural_context_diagram.png', 'Architectural context diagram'));
B.push(section('Use Case Model'));
B.push(P('Fig 4.3 shows the use cases of the four actors. Contributors record, upload and correct; verifiers additionally verify passages, compare proxy languages and export the dataset; administrators manage dialects and roles. The external speech and language services are secondary actors.'));
B.push(...figure('docs/diagrams/2_use_case_diagram.png', 'Use case diagram'));
B.push(section('Data Model'));
B.push(P('Fig 4.4 shows the class diagram, and Table 4.1 lists the database tables. A recording belongs to a dialect and a contributor and is divided into segments (passages); each segment stores Vani\'s draft (asr_text) and the human correction (corrected_text) side by side, which is what the proxy-selection method relies on. Jobs track background work, both transcription and proxy comparison.'));
B.push(...figure('docs/diagrams/3_class_diagram.png', 'Class diagram'));
B.push(...table('Database tables', [
  ['Table', 'Main fields', 'Purpose'],
  ['contributors', 'display_name, email, phone, password_hash, role, native_dialect', 'Users and their roles'],
  ['dialects', 'name, iso_code, region, script, endangerment_status, asr_language', 'Catalogue and proxy language'],
  ['recordings', 'title, audio_url, storage_path, duration, dialect_id, speaker, genre, place, date, consent_public, consent_ai_training, licence, status', 'One recorded session'],
  ['segments', 'recording_id, seq, start_ms, end_ms, asr_text, corrected_text, transliteration, translation_en, verified_by, verified_at, embedding', 'One passage with draft and correction'],
  ['tags, recording_tags', 'label, category', 'Topic labels for recordings'],
  ['jobs', 'kind, recording_id, dialect_id, status, progress, error, result', 'Background transcription and comparison'],
], [1800, 4600, 2240], { size: 10 }));
B.push(section('Data Flow'));
B.push(P('Fig 4.5 shows the level-1 data-flow diagram: recordings flow from the contributor through capture, pre-processing and transcription into the archive, then through correction and verification to search and export. Fig 4.6 refines the transcription process into its sub-processes.'));
B.push(...figure('docs/diagrams/5_level1_dfd.png', 'Level-1 data-flow diagram'));
B.push(...figure('docs/diagrams/6_level2_dfd.png', 'Level-2 data-flow diagram of transcription'));
B.push(section('Behavioural Design'));
B.push(P('The swimlane diagram in Fig 4.7 shows how the contributor, the web app, the server and the speech service share the work of turning a recording into verified text. Fig 4.8 shows the states of a passage, and Fig 4.9 the sequence of messages when a recording is transcribed.'));
B.push(...figure('docs/diagrams/4_swimlane_diagram.png', 'Swimlane (activity) diagram', 5.4));
B.push(...figure('docs/diagrams/7_state_diagram.png', 'State diagram of a passage'));
B.push(...figure('docs/diagrams/8_sequence_diagram.png', 'Sequence diagram of transcription'));
B.push(section('API Design'));
B.push(P('The server exposes a REST API documented automatically with OpenAPI. Table 4.2 lists its main groups of endpoints.'));
B.push(...table('Main REST API endpoints', [
  ['Endpoint', 'Purpose'],
  ['POST /auth/register, /auth/login, /auth/google, /auth/refresh', 'Accounts and tokens'],
  ['POST /recordings/upload-url, POST /recordings', 'Signed upload URL, then create a recording'],
  ['POST /recordings/{id}/transcribe, GET /jobs/{id}', 'Start transcription and follow its progress'],
  ['GET /recordings/{id}/segments, PATCH /segments/{id}', 'Read and correct passages'],
  ['POST /segments/{id}/verify, POST /segments/{id}/translate', 'Verify a passage; suggest a translation'],
  ['GET /review/segments', 'Review queue by state and dialect'],
  ['GET /search, GET /search/semantic', 'Search by words and by meaning'],
  ['GET /dialects/effort, POST/GET /dialects/{id}/proxy-eval', 'Correction effort and proxy comparison'],
  ['GET /export', 'Consent-scoped dataset export'],
  ['GET/PATCH /admin/users', 'Role management'],
], [4800, 3840], { size: 10 }));

// 5 ---------------------------------------------------------------------------
B.push(...chapter('Implementation'));
B.push(P('This chapter describes how the design was implemented: the technology stack, the transcription pipeline, the correction workflow, search, export and the proxy-selection feature.'));
B.push(section('Technology Stack'));
B.push(...table('Technology stack', [
  ['Layer', 'Technology', 'Purpose'],
  ['Frontend', 'React 18, TypeScript, Vite, Tailwind CSS', 'Recording wizard, synchronised editor, search'],
  ['Backend', 'Python 3, FastAPI, SQLModel', 'REST API and background jobs'],
  ['Database', 'Supabase PostgreSQL with pgvector', 'Data, full-text and vector search'],
  ['Storage', 'Supabase Storage with signed URLs', 'Audio uploaded directly from the browser'],
  ['Speech AI', 'Whisper large-v3 through the Groq API', 'Timestamped transcripts'],
  ['Language AI', 'LLM through the Groq API (with model fallback); multilingual MiniLM embeddings', 'Translation, transliteration, meaning search'],
  ['Audio', 'ffmpeg', 'Pre-processing and clip extraction'],
  ['Offline', 'IndexedDB, service worker', 'Offline recording and app caching'],
  ['Deployment', 'Vercel (web), Render (API), GitHub Actions (CI)', 'Hosting and automated tests'],
], [1500, 3800, 3340], { size: 10 }));
B.push(section('Capture and Consent'));
B.push(P('The recording page is a three-step wizard. In the first step the browser\'s MediaRecorder API records audio with a live level meter, or the user drops in an audio or video file. Echo cancellation and noise suppression are switched off, because they distort singing. The second step collects the title, dialect, speaker, age group, genre, place and date. The third step asks two consents separately: whether anyone may listen, and whether the passage may be used to train speech AI. The browser then requests a signed upload URL and sends the audio straight to storage with a progress bar. Without a connection, the recording is stored in IndexedDB and uploaded automatically when the browser comes back online; a service worker caches the application so that it opens offline.'));
B.push(section('Transcription Pipeline (Vani)'));
B.push(P('Transcription runs as a background job whose progress the client polls. Algorithm 5.1 summarises the pipeline, and Table 5.2 lists the pre-processing settings.'));
B.push(...algo('Algorithm 5.1  Transcription with Vani (input: recording R of dialect D)', [
  '1: if a job for R is queued or running then return it; otherwise create job J',
  '2: download the audio of R (streamed, at most 200 MB)',
  '3: a ← ffmpeg(audio): mono, 16 kHz, high-pass 80 Hz, loudness -18 LUFS, Opus 32 kbit/s',
  '4: S ← Whisper-large-v3(a, language = D.asr_language, temperature = 0)   (timestamped segments)',
  '5: replace the segments of R with S; R.status ← transcribed',
  '6: for each segment s in S do s.embedding ← MiniLM(s.text)   (384 dimensions)',
  '7: J.status ← completed, with progress 5 → 25 → 70 → 85 → 100%; on any error J.status ← failed',
]));
B.push(...table('Audio pre-processing settings', [
  ['Step', 'Setting', 'Reason'],
  ['Channels and rate', 'Mono, 16 kHz', 'Whisper\'s input format'],
  ['High-pass filter', '80 Hz', 'Removes wind and handling rumble'],
  ['Loudness', '-18 LUFS (EBU R 128)', 'Even levels across recordings'],
  ['Codec', 'Opus, 32 kbit/s', 'Small files, clear speech'],
  ['Trimming', 'None', 'Timestamps match the original'],
], [2400, 2800, 3440], { size: 11 }));
B.push(section('Correction and Verification'));
B.push(P('The recording page shows a waveform with the passages marked on it, and the transcript follows playback. A corrector edits a passage while it loops, at 0.75 times speed if needed; Ctrl+Enter saves the correction and moves to the next passage, and Space, J, K and E control playback. The machine draft is always kept beside the correction. Every passage moves through three states: *needs correction* (machine draft only), *needs verification* (corrected by a native speaker) and *verified* (approved by a verifier). The review queue lists waiting passages by state and dialect and plays them in place, so verifiers can approve with one click. A recording becomes verified when all of its passages are. One click on a passage suggests an English translation and a Latin-script transliteration from a language model, which the contributor reviews before saving.'));
B.push(section('Search and Export'));
B.push(P('Exact-word search uses PostgreSQL full-text search with ts_rank ranking and highlights the matching words; search by meaning embeds the query and ranks passages by cosine distance with pgvector. Every result plays just its passage and opens the recording at that moment, and the privacy rules apply to every query. Verifiers can export every verified passage whose speaker consented to AI training as JSON Lines or CSV; each row holds the audio link, start and end times, the machine draft, the human correction, the transliteration, the translation, the dialect and the licence.'));
B.push(section('Proxy-Language Selection Feature'));
B.push(P('The method of Section 3.5 is built into the Manage page under the heading "Vani\'s accuracy by dialect". For every dialect it shows the number of recordings, speakers, corrected and verified passages and verified minutes, together with the CER and WER between Vani\'s drafts and the community\'s corrections. A verifier can start a comparison of up to four candidate languages and automatic identification on 10, 30 or 100 passages, optionally on verified passages only. Algorithm 5.2 runs as a background job; it cuts each passage out of the stored recording with ffmpeg, transcribes it with every candidate, retries when the service rate-limits requests, and reports CER, WER and a passage-by-passage comparison with automatic identification. The verifier can then switch the dialect\'s proxy to the best candidate with one click, or copy the results as a table.'));
B.push(...algo('Algorithm 5.2  Proxy-language selection from correction effort', [
  'Input: dialect d, candidates L(d), corrected passages S_{d}, sample size n',
  '1: T ← random sample of min(n, |S_{d}|) passages of S_{d}, verified passages first',
  '2: for each ℓ ∈ L(d) ∪ {auto} do',
  '    for each s ∈ T do h_{s}(ℓ) ← Whisper(clip(s), language = ℓ)',
  '    C(d, ℓ) ← Σ ED(h_{s}(ℓ), r_{s}) / Σ |r_{s}|   (Eq. 3.2)',
  '3: ℓ_{best} ← argmin C(d, ℓ); offer to set the proxy of d to ℓ_{best}',
  '4: repeat when d gains k new verified passages',
]));
B.push(section('Security and Privacy'));
B.push(P('Passwords are hashed and sessions use short-lived JSON Web Tokens with refresh tokens; Google sign-in verifies the identity token on the server. Role-based access control restricts verification, statistics and export to verifiers and administrators. Privacy rules are enforced in the database queries themselves, so a private recording cannot leak through search or export. Secrets such as API keys are kept in the hosting provider\'s environment settings, never in the repository.'));

// 6 ---------------------------------------------------------------------------
B.push(...chapter('Results, Discussion and Inference'));
B.push(P('This chapter reports how the system was tested, what the deployed system does, how much data the live archive holds, and the evaluation of the proxy-selection method.'));
B.push(section('Testing'));
B.push(P('The backend has 127 automated tests written with pytest. They run against SQLite on every change and against a real PostgreSQL database with pgvector in continuous integration, where 5 further tests check database-specific behaviour; in our latest local run 122 passed and the 5 PostgreSQL tests were skipped because no server was available. The frontend is checked by its linter and a production build. Table 6.1 groups the tests by module. In addition, end-to-end browser tests on desktop and phone screen sizes completed the full record, transcribe, correct and verify cycle without errors, and recordings made offline were uploaded and transcribed automatically once the connection returned.'));
B.push(...table('Automated tests by module', [
  ['Module', 'What is tested'],
  ['Authentication', 'Registration, login, phone and Google sign-in, refresh, password change'],
  ['Recordings and segments', 'Create, update, delete, correct, verify, translate'],
  ['Privacy', 'Private recordings hidden from search, lists and export'],
  ['Review and search', 'Review queue states; full-text and semantic search'],
  ['Audio and pipeline', 'Pre-processing, clip cutting, transcription job states'],
  ['Proxy selection', 'Edit distance, CER/WER, effort per dialect, comparison job, validation'],
  ['Admin and export', 'Role management, consent-scoped JSONL and CSV export'],
  ['Health and storage', 'Database checks, storage errors, PostgreSQL-specific queries'],
], [2800, 5840], { size: 11 }));
B.push(section('Deployed System'));
B.push(P('Table 6.2 summarises the deployed system, available at swara-veda.vercel.app with its API at swaraveda-api.onrender.com. Figs 6.1 to 6.5 show its main pages.'));
B.push(...table('Deployed system', [
  ['Item', 'Value'],
  ['Dialects catalogued', '139, each with script, region, ISO 639-3 code and proxy hint'],
  ['Audio pre-processing', '2 MB stereo WAV → 24 KB Opus (about 1%)'],
  ['Automated backend tests', '127 (SQLite and PostgreSQL)'],
  ['Offline capture', 'IndexedDB queue and service worker'],
  ['Proxy selection', 'Per-dialect CER/WER and comparison of candidates'],
  ['Deployment', 'Vercel (web), Render (API), Supabase (data)'],
], [3000, 5640], { size: 11 }));
B.push(...figure('docs/review3/assets/results_1.jpeg', 'Sign-in page with the logo in ten scripts and Google sign-in'));
B.push(...figure('docs/review3/assets/results_2.jpeg', 'Home page with live archive numbers'));
B.push(...figure('docs/review3/assets/results_3.jpeg', 'Archive of recordings with their review status'));
B.push(...figure('docs/review3/assets/results_4.jpeg', 'Dialect shelf with search over the catalogue'));
B.push(...figure('docs/review3/assets/recording.png', 'Recording page with Vani\'s transcript synchronised to the audio'));
B.push(section('Pilot Data in the Live Archive'));
B.push(P('Table 6.3 lists everything the live archive held when this report was written: 11 recordings totalling 75 seconds from 11 speakers in 8 dialects (two recordings were saved without a dialect), made while testing the system. Of the 12 passages, 5 were corrected and 2 verified, and in every corrected passage the speaker kept Vani\'s draft unchanged. The table shows how the archive reports data per dialect, but these numbers are far too small to compare proxy languages, so we evaluated the method on a public benchmark (Section 6.4).'));
B.push(...table('Pilot data in the live archive, per dialect', [
  ['Dialect', 'Proxy', 'Recordings', 'Speakers', 'Passages', 'Corrected', 'Verified'],
  ['Beary', 'kn', '2', '2', '2', '1', '1'],
  ['Birhor', 'hi', '1', '1', '1', '1', '0'],
  ['Havyaka Kannada', 'kn', '2', '2', '3', '0', '0'],
  ['Kundagannada', 'kn', '1', '1', '1', '1', '1'],
  ['Paniya', 'ml', '1', '1', '1', '0', '0'],
  ['Tulu', 'kn', '1', '1', '1', '1', '0'],
  ['Yerukula', 'te', '1', '1', '1', '1', '0'],
  ['No dialect', '-', '2', '2', '2', '0', '0'],
  ['**Total**', '', '**11**', '**11**', '**12**', '**5**', '**2**'],
], [1900, 800, 1250, 1150, 1100, 1250, 1190], { size: 10, center: [1, 2, 3, 4, 5, 6] }));
B.push(section('Evaluation of Proxy-Language Selection'));
B.push(subsection('Experimental setup'));
B.push(P('To measure the method now, we applied Algorithm 5.2 to Odia. Odia is a scheduled language of India, but Whisper does not support it: the recognition API rejects its language code. It is therefore in the same position as an unsupported dialect, while the FLEURS benchmark [26] supplies human-verified transcripts that play the role of the community\'s verified corrections. We drew a random sample (fixed seed) of 100 utterances from the FLEURS Odia development split: 81 distinct sentences and 19.1 minutes of read speech. The candidates were Bengali and Assamese, Odia\'s closest supported relatives in the Eastern Indo-Aryan family; Hindi, the most widely used supported Indo-Aryan language; and automatic identification. Each clip passed through the same pre-processing and Whisper large-v3 call as in the archive. Whisper writes its draft in the script of the proxy language, so each draft was mapped into Odia script character by character, using the parallel layout of the Brahmic Unicode blocks, before scoring. CER and WER follow Eq. 3.2, and each candidate was also compared with automatic identification utterance by utterance with a two-sided sign test. The scripts and every draft are kept in the project repository so that the experiment can be repeated.'));
B.push(subsection('Results'));
B.push(...table('Proxy candidates on FLEURS Odia (100 utterances)', [
  ['Proxy language', 'CER (%)', 'WER (%)', 'Better / worse than auto (utterances)'],
  ['Bengali (bn)', '44.5', '91.6', '16 / 9'],
  ['Assamese (as)', '60.7', '105.1', '19 / 80'],
  ['**Hindi (hi), selected**', '**37.7**', '108.8', '52 / 42'],
  ['Automatic identification', '44.6', '92.9', '-'],
], [3000, 1500, 1500, 2640], { size: 11, center: [1, 2, 3] }));
B.push(P('Table 6.4 gives the results. Hindi had the lowest correction effort, a CER of 37.7% against 44.6% with automatic identification: a reduction of 6.9 percentage points, with a 95% bootstrap confidence interval of 4.2 to 9.6 points over utterances (10,000 resamples). The algorithm therefore selects Hindi. Automatic identification treated most clips as Bengali (its draft was identical to the Bengali draft for 75 of the 100 utterances), and Bengali performed like the baseline. Assamese, a close relative of Odia, was clearly the worst, with a CER of 60.7% and a higher CER than automatic identification on 80 of 99 utterances (sign test, p < 0.001).'));
B.push(subsection('Discussion'));
B.push(P('The gain from Hindi does not hold for every utterance: Hindi gave a lower CER than automatic identification on 52 utterances and a higher one on 42 (sign test, p = 0.35), so the advantage is clear on the whole sample but not uniform. WER ranks the candidates differently, with Bengali best and Hindi above 100%, because Hindi drafts often split one Odia word into two; for unwritten dialects, whose word boundaries are themselves unstable, this supports selecting by CER. Most importantly, the result illustrates the point of the method: the proxy suggested by language family (Assamese or Bengali) was not the one that minimised correction effort, and only measuring the effort revealed this.'));
B.push(subsection('Inference'));
B.push(Bul('A consent-first archive with AI drafts and community correction can be built and run on free hosting tiers, and it works offline.'));
B.push(Bul('Correction effort is a usable signal for choosing a proxy language: on Odia it lowered CER by 6.9 points relative to automatic identification and avoided a related language that performed far worse.'));
B.push(Bul('The benchmark uses read speech in a written language, and all 100 sampled utterances are by female speakers, so the results may differ for spontaneous speech, song and other voices; the comparison must be repeated on verified field recordings, which the archive is designed to do.'));

// 7 ---------------------------------------------------------------------------
B.push(...chapter('Conclusion and Future Work'));
B.push(section('Conclusion'));
B.push(P('We designed, implemented and deployed SwaraVeda, a community archive for endangered Indian dialects. Contributors record speech in the browser, also offline, with separate consents for listening and for AI training; Vani drafts a time-aligned transcript with Whisper large-v3; native speakers correct each passage while listening and verifiers approve it; and passages can be searched by words and by meaning and exported as a training dataset. The system catalogues 139 dialects, reduces audio to about 1% of its size before recognition, and is covered by 127 automated tests.'));
B.push(P('Building the archive led to its main technical contribution. Because every passage keeps both the machine draft and the human correction, the archive can measure how much correction each proxy language causes and choose the best one per dialect, without any extra labelling, and update the choice as verified data grows. On 100 utterances of Odia from the FLEURS benchmark, this method selected Hindi and lowered the character error rate from 44.6% to 37.7%, while Assamese, the obvious relative, performed worst. The work was written up as a conference paper for NCDTE 2026.'));
B.push(section('Contributions'));
B.push(...numbered([
  'A deployed, consent-first web archive combining in-browser and offline recording, AI drafting, community correction and verification, and search by words and by meaning.',
  'The use of correction effort to rank and update the proxy language of each dialect, built into the archive.',
  'A catalogue of 139 Indian dialects with script, region, ISO 639-3 code and proxy hint, and a consent-scoped dataset export that pairs every machine draft with its correction.',
  'An evaluation on Odia showing that the proxy chosen by correction effort beats automatic language identification and the languages suggested by family.',
]));
B.push(section('Scope for Future Work'));
B.push(Bul('Record Tulu, Kodava and Beary in the field with native speakers, and repeat the proxy comparison on their verified passages.'));
B.push(Bul('Fine-tune Whisper on the exported data with low-rank adapters (LoRA) [27] and report the reduction in error rate per dialect.'));
B.push(Bul('Offer the interface in Kannada, Hindi and other Indian languages, and add audio prompts for contributors who do not read.'));
B.push(Bul('Add speaker diarisation, and run the pipeline with local models for communities whose recordings must stay on their own servers.'));

// references ------------------------------------------------------------------
const REFS = [
  'Office of the Registrar General and Census Commissioner, India, "Census of India 2011: Language, India, States and Union Territories," Paper 1 of 2018, New Delhi, 2018.',
  'C. Moseley, Ed., *Atlas of the World\'s Languages in Danger*, 3rd ed. Paris, France: UNESCO Publishing, 2010.',
  'A. Radford, J. W. Kim, T. Xu, G. Brockman, C. McLeavey, and I. Sutskever, "Robust speech recognition via large-scale weak supervision," in *Proc. 40th Int. Conf. Machine Learning (ICML)*, PMLR vol. 202, 2023, pp. 28492-28518.',
  'V. Pratap *et al.*, "Scaling speech technology to 1,000+ languages," *J. Machine Learning Research*, vol. 25, no. 97, pp. 1-52, 2024.',
  'ARTPARK and Indian Institute of Science, "SraVaani: Speech recognition for Indian languages," model card. [Online]. Available: https://huggingface.co/ARTPARK-IISc/SraVaani',
  'S. Bird, F. R. Hanke, O. Adams, and H. Lee, "Aikuma: A mobile app for collaborative language documentation," in *Proc. 2014 Workshop on the Use of Computational Methods in the Study of Endangered Languages*, ACL, 2014, pp. 1-5.',
  'D. Blachon, E. Gauthier, L. Besacier, G.-N. Kouarata, M. Adda-Decker, and A. Rialland, "Parallel speech collection for under-resourced language studies using the LIG-Aikuma mobile device app," *Procedia Computer Science*, vol. 81, 2016.',
  'B. Foley *et al.*, "Building speech recognition systems for language documentation: The CoEDL Endangered Language Pipeline and Inference System (ELPIS)," in *Proc. 6th Workshop on Spoken Language Technologies for Under-Resourced Languages (SLTU)*, 2018.',
  'D. Povey *et al.*, "The Kaldi speech recognition toolkit," in *Proc. IEEE Workshop on Automatic Speech Recognition and Understanding (ASRU)*, 2011.',
  'R. Ardila *et al.*, "Common Voice: A massively-multilingual speech corpus," in *Proc. 12th Language Resources and Evaluation Conf. (LREC)*, 2020, pp. 4218-4222.',
  'B. Abraham *et al.*, "Crowdsourcing speech data for low-resource languages from low-income workers," in *Proc. 12th Language Resources and Evaluation Conf. (LREC)*, 2020, pp. 2819-2826.',
  'T. Javed, K. Bhogale, A. Raman, P. Kumar, A. Kunchukuttan, and M. M. Khapra, "IndicSUPERB: A speech processing universal performance benchmark for Indian languages," in *Proc. AAAI Conf. Artificial Intelligence*, vol. 37, no. 11, 2023, pp. 12942-12950.',
  'A. Baevski, H. Zhou, A. Mohamed, and M. Auli, "wav2vec 2.0: A framework for self-supervised learning of speech representations," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 33, 2020, pp. 12449-12460.',
  'T. Javed *et al.*, "Towards building ASR systems for the next billion users," in *Proc. AAAI Conf. Artificial Intelligence*, vol. 36, no. 10, 2022, pp. 10813-10821.',
  'S.-S. Huang, K.-P. Huang, A. T. Liu, and H.-y. Lee, "Enhancing multilingual ASR for unseen languages via language embedding modeling," in *Proc. IEEE Int. Conf. Acoustics, Speech and Signal Processing (ICASSP)*, 2025.',
  'A. Dhasmana, A. Srivastava, and D. Chiang, "Dialect matters: Cross-lingual ASR transfer for low-resource Indic language varieties," in *Proc. VarDial Workshop*, 2026.',
  'R. Kumar *et al.*, "Annotated speech corpus for low resource Indian languages: Awadhi, Bhojpuri, Braj and Magahi," in *Proc. Speech for Social Good Workshop, Interspeech*, 2022.',
  'T. Rajkhowa, A. Chowdhury, P. Bannulmath, D. K. T., and S. R. M. Prasanna, "Optimizing direct speech-to-text translation for un-orthographic low-resource tribal languages using source transliterations," in *Proc. 26th Conf. Oriental COCOSDA*, 2023.',
  'N. Reimers and I. Gurevych, "Sentence-BERT: Sentence embeddings using Siamese BERT-networks," in *Proc. EMNLP-IJCNLP*, 2019, pp. 3982-3992.',
  'N. Reimers and I. Gurevych, "Making monolingual sentence embeddings multilingual using knowledge distillation," in *Proc. EMNLP*, 2020, pp. 4512-4525.',
  'pgvector: Open-source vector similarity search for Postgres. [Online]. Available: https://github.com/pgvector/pgvector',
  'S. R. Carroll *et al.*, "The CARE principles for Indigenous data governance," *Data Science Journal*, vol. 19, no. 1, p. 43, 2020.',
  'European Broadcasting Union, "EBU R 128: Loudness normalisation and permitted maximum level of audio signals," Geneva, Switzerland, 2020.',
  'V. I. Levenshtein, "Binary codes capable of correcting deletions, insertions, and reversals," *Soviet Physics Doklady*, vol. 10, no. 8, pp. 707-710, 1966.',
  'R. S. Pressman and B. R. Maxim, *Software Engineering: A Practitioner\'s Approach*, 9th ed. New York, NY, USA: McGraw-Hill, 2020.',
  'A. Conneau, M. Ma, S. Khanuja, Y. Zhang, V. Axelrod, S. Dalmia, J. Riesa, C. Rivera, and A. Bapna, "FLEURS: Few-shot learning evaluation of universal representations of speech," in *Proc. IEEE Spoken Language Technology Workshop (SLT)*, 2023, pp. 798-805.',
  'E. J. Hu *et al.*, "LoRA: Low-rank adaptation of large language models," in *Proc. Int. Conf. Learning Representations (ICLR)*, 2022.',
];
B.push(heading('REFERENCES', 'refs'));
REFS.forEach((ref, i) => B.push(new Paragraph({
  children: [r(`[${i + 1}]`), r('\t'), ...runs(ref)], tabStops: [{ type: TabStopType.LEFT, position: 600 }],
  indent: { left: 600, hanging: 600 }, alignment: AlignmentType.JUSTIFIED, spacing: { after: 100, line: 300 },
})));

// appendices ------------------------------------------------------------------
B.push(heading('APPENDIX A: CO-PO MAPPING AND JUSTIFICATION', 'appA'));
B.push(P('The course outcomes (COs) of the mini project are mapped below to the programme outcomes PO1 to PO12 (1: low, 2: medium, 3: high correlation; blank: none).'));
B.push(...numbered([
  '**CO1:** Identify a real-world problem through a literature survey and define its objectives and scope.',
  '**CO2:** Design a solution with suitable architecture, data model and algorithms, documented with UML diagrams.',
  '**CO3:** Implement and deploy the solution with modern tools, and test it systematically.',
  '**CO4:** Analyse and evaluate the results and draw inferences.',
  '**CO5:** Work as a team, communicate the work in a report, presentation and paper, and consider ethics and society.',
]));
const coRows = [
  ['CO', 'PO1', 'PO2', 'PO3', 'PO4', 'PO5', 'PO6', 'PO7', 'PO8', 'PO9', 'PO10', 'PO11', 'PO12'],
  ['CO1', '2', '3', '1', '2', '', '2', '1', '', '', '1', '', '2'],
  ['CO2', '2', '2', '3', '2', '2', '', '', '', '', '', '1', ''],
  ['CO3', '2', '1', '3', '1', '3', '', '', '', '2', '', '2', '2'],
  ['CO4', '2', '3', '', '3', '2', '', '', '', '', '', '', '1'],
  ['CO5', '', '', '', '', '', '2', '2', '3', '3', '3', '2', '2'],
];
const coTable = (() => { const saved = chap; chap = 'A'; tabN = 0; const t = table('CO-PO mapping', coRows, [780, ...Array(12).fill(655)], { size: 9, center: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12] }); chap = saved; return t; })();
B.push(...coTable);
B.push(P('**Justification.** CO1 maps strongly to PO2 (problem analysis), since the gap was identified from a survey of 27 works. CO2 maps strongly to PO3 (design of solutions) through the three-tier architecture, data model and proxy-selection algorithm. CO3 maps strongly to PO3 and PO5 (modern tool usage): React, FastAPI, PostgreSQL with pgvector, Whisper and ffmpeg, with 127 automated tests and continuous integration. CO4 maps strongly to PO2 and PO4 (investigation of complex problems) through the benchmark with bootstrap confidence intervals and sign tests. CO5 maps strongly to PO8 (ethics), through dual consent and the CARE principles, and to PO9 and PO10 (teamwork and communication), through the report, the review presentations and the conference paper; PO6 and PO7 are addressed by preserving the cultural heritage of dialect communities, and PO12 by learning new speech technology independently.'));
B.push(heading('APPENDIX B: SUSTAINABLE DEVELOPMENT GOAL MAPPING', 'appB'));
const sdgTable = (() => { const saved = chap; chap = 'B'; tabN = 0; const t = table('Mapping to the UN Sustainable Development Goals', [
  ['SDG', 'Target', 'How SwaraVeda contributes'],
  ['SDG 11: Sustainable cities and communities', '11.4: Protect and safeguard the world\'s cultural and natural heritage', 'Records and preserves oral songs, stories and speech of endangered dialects'],
  ['SDG 4: Quality education', '4.7: Appreciation of cultural diversity', 'Makes dialect heritage searchable and playable for learners and teachers'],
  ['SDG 10: Reduced inequalities', '10.2: Social inclusion of all', 'Brings speech technology to communities that large AI systems ignore'],
  ['SDG 9: Industry, innovation and infrastructure', '9.5: Enhance research and technology capabilities', 'Produces consented datasets and a method for training dialect speech models'],
], [2600, 2800, 3240], { size: 10 }); chap = saved; return t; })();
B.push(...sdgTable);
B.push(heading('APPENDIX C: PROJECT OUTCOMES', 'appC'));
B.push(P('**Paper publication.** "Choosing Proxy Languages for Speech Recognition of Unwritten Indian Dialects Using Correction Effort," by Laksh Yadav, Mikul Swamy, Mohamad Aashim, Mohamed Ali and Priyanka K R, submitted to the National Conference NCDTE 2026; the paper was revised to address all three reviewer comments (a shorter title, error rates per candidate proxy, and data per dialect).'));
B.push(P('**Product.** The SwaraVeda web archive is deployed at swara-veda.vercel.app with its API at swaraveda-api.onrender.com, and its source code, tests, diagrams and experiment scripts are maintained in the project\'s GitHub repository.'));
B.push(P('**Dataset.** A consent-scoped export of verified passages (JSON Lines and CSV), pairing each machine draft with its human correction, ready for fine-tuning speech models.'));
B.push(P('**Patent / IPR.** No patent or copyright application has been filed.'));

// ---------------------------------------------------------------- lists
function contentsPages() {
  const out = [heading('TABLE OF CONTENTS', 'toc')];
  out.push(new Paragraph({ children: [r('Title', { b: true }), r('\t'), r('Page No.', { b: true })], tabStops: [{ type: TabStopType.RIGHT, position: TEXT_W }], spacing: { after: 120 } }));
  const pre = [['Abstract', 'abstract'], ['List of Figures', 'lof'], ['List of Tables', 'lot'], ['List of Symbols, Acronyms and Nomenclature', 'abbr']];
  pre.forEach(([t, k]) => out.push(listLine(t, pageOf(k), 12, 0, true)));
  TOC.filter((e) => e.level >= 0).forEach((e) => {
    if (e.level === 0) out.push(listLine(`${e.label}.  ${e.text}`, pageOf(e.key), 12, 0, true));
    else out.push(listLine(`${e.label}  ${e.text}`, pageOf(e.key), 11, e.level === 1 ? 400 : 900));
  });
  [['References', 'refs'], ['Appendix A: CO-PO Mapping and Justification', 'appA'], ['Appendix B: Sustainable Development Goal Mapping', 'appB'], ['Appendix C: Project Outcomes', 'appC']]
    .forEach(([t, k]) => out.push(listLine(t, pageOf(k), 12, 0, true)));
  return out;
}
function figuresPages() {
  const out = [heading('LIST OF FIGURES', 'lof')];
  out.push(new Paragraph({ children: [r('Fig No.', { b: true }), r('\t'), r('Title', { b: true }), r('\t'), r('Page No.', { b: true })], tabStops: [{ type: TabStopType.LEFT, position: 1100 }, { type: TabStopType.RIGHT, position: TEXT_W }], spacing: { after: 120 } }));
  LOF.forEach((f) => out.push(new Paragraph({ children: [r(f.num), r('\t'), r(f.text), r('\t'), r(pageOf(f.key))],
    tabStops: [{ type: TabStopType.LEFT, position: 1100 }, { type: TabStopType.RIGHT, position: TEXT_W, leader: LeaderType.DOT }], spacing: { ...LINE15, after: 0 } })));
  return out;
}
function tablesPages() {
  const out = [heading('LIST OF TABLES', 'lot')];
  out.push(new Paragraph({ children: [r('Table No.', { b: true }), r('\t'), r('Title', { b: true }), r('\t'), r('Page No.', { b: true })], tabStops: [{ type: TabStopType.LEFT, position: 1100 }, { type: TabStopType.RIGHT, position: TEXT_W }], spacing: { after: 120 } }));
  LOT.forEach((f) => out.push(new Paragraph({ children: [r(f.num), r('\t'), r(f.text), r('\t'), r(pageOf(f.key))],
    tabStops: [{ type: TabStopType.LEFT, position: 1100 }, { type: TabStopType.RIGHT, position: TEXT_W, leader: LeaderType.DOT }], spacing: { ...LINE15, after: 0 } })));
  return out;
}
const ABBR = [
  ['AI', 'Artificial Intelligence'], ['API', 'Application Programming Interface'], ['ASR', 'Automatic Speech Recognition'],
  ['CER', 'Character Error Rate'], ['CI', 'Continuous Integration'], ['CSV', 'Comma-Separated Values'], ['CTC', 'Connectionist Temporal Classification'],
  ['DFD', 'Data-Flow Diagram'], ['EBU', 'European Broadcasting Union'], ['ED(a, b)', 'Levenshtein edit distance between sequences a and b'],
  ['FLEURS', 'Few-shot Learning Evaluation of Universal Representations of Speech'], ['ISO 639-3', 'International standard three-letter language codes'],
  ['JSONL', 'JSON Lines (one JSON object per line)'], ['JWT', 'JSON Web Token'], ['LLM', 'Large Language Model'], ['LoRA', 'Low-Rank Adaptation'],
  ['LUFS', 'Loudness Units relative to Full Scale'], ['MMS', 'Massively Multilingual Speech'], ['NFC', 'Unicode Normalisation Form C'],
  ['REST', 'Representational State Transfer'], ['SDG', 'Sustainable Development Goal'], ['UML', 'Unified Modeling Language'], ['WER', 'Word Error Rate'],
  ['C(d, ℓ)', 'Correction effort (micro-averaged CER) of proxy ℓ for dialect d'], ['L(d)', 'Set of candidate proxy languages of dialect d'],
  ['ℓ_{best}(d)', 'Proxy language with the lowest correction effort for dialect d'], ['h_{s}(ℓ), r_{s}', 'Draft with proxy ℓ, and human correction, of passage s'],
  ['Proxy language', 'A supported language used to transcribe an unsupported dialect'], ['Vani', 'SwaraVeda\'s speech assistant that drafts transcripts'],
];
function abbrPages() {
  const out = [heading('LIST OF SYMBOLS, ACRONYMS AND NOMENCLATURE', 'abbr')];
  const w = [2400, 6240];
  out.push(new Table({ width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: w,
    rows: [['Symbol / Acronym', 'Meaning'], ...ABBR].map((row, i) => new TableRow({ children: row.map((c, j) => new TableCell({
      width: { size: w[j], type: WidthType.DXA }, margins: { top: 30, bottom: 30, left: 90, right: 90 },
      borders: { top: thin, bottom: thin, left: thin, right: thin },
      shading: i === 0 ? { type: ShadingType.CLEAR, fill: 'D9D9D9', color: 'auto' } : undefined,
      children: [new Paragraph({ children: runs(i === 0 ? `**${c}**` : c, 12), spacing: { line: 288 } })] })) })) }));
  return out;
}

// ---------------------------------------------------------------- document
const header = new Header({ children: [new Paragraph({ children: [r('RV Institute of Technology and Management', { size: 11, b: true })], alignment: AlignmentType.CENTER,
  border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: '000000', space: 4 } } })] });
const footer = new Footer({ children: [new Paragraph({
  children: [r('Department of Computer Science and Engineering', { size: 10 }), r('\t'), r(YEAR, { size: 10 }), r('\t'),
    new TextRun({ children: [PageNumber.CURRENT], font: F, size: 20 })],
  tabStops: [{ type: TabStopType.CENTER, position: TEXT_W / 2 + 900 }, { type: TabStopType.RIGHT, position: TEXT_W }],
  border: { top: { style: BorderStyle.SINGLE, size: 4, color: '000000', space: 4 } },
})] });
const page = { size: { width: 11906, height: 16838 }, margin: { top: 1080, bottom: 1080, left: 1800, right: 1440, header: 500, footer: 500 } };
const prelim = [...certificate, ...declaration, ...acknowledgement, ...abstract, ...contentsPages(), ...figuresPages(), ...tablesPages(), ...abbrPages()];
const doc = new Document({
  creator: 'SwaraVeda team', title: `${TITLE}: Mini Project Report`,
  styles: { default: { document: { run: { font: F, size: 24 } } } },
  numbering: { config: [
    { reference: 'bul', levels: [{ level: 0, format: LevelFormat.BULLET, text: '•', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 500, hanging: 300 } } } }] },
    ...NUMS.map((ref) => ({ reference: ref, levels: [{ level: 0, format: LevelFormat.DECIMAL, text: '%1.', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 500, hanging: 400 } } } }] })),
  ] },
  sections: [
    { properties: { page }, children: cover },
    { properties: { page: { ...page, pageNumbers: { start: 1, formatType: NumberFormat.LOWER_ROMAN } }, type: SectionType.NEXT_PAGE }, headers: { default: new Header({ children: [new Paragraph({ children: [] })] }) }, footers: { default: footer }, children: prelim },
    { properties: { page: { ...page, pageNumbers: { start: 1, formatType: NumberFormat.DECIMAL } }, type: SectionType.NEXT_PAGE }, headers: { default: header }, footers: { default: footer }, children: B },
  ],
});
// The keys the page finder must locate: every heading, figure and table.
fs.writeFileSync(OUT.replace(/\.docx$/, '.keys.json'), JSON.stringify({
  toc: TOC, lof: LOF, lot: LOT,
}, null, 1));
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(OUT, b); console.log('wrote', OUT); });
