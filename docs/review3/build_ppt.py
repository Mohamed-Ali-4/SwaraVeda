"""Build the Review 3 deck from the department's template.

usage: python build_ppt.py TEMPLATE.pptx MEDIA_DIR OUT.pptx   (MEDIA_DIR may be "-": the images are
then taken from docs/review3/assets, docs and docs/diagrams)

MEDIA_DIR holds the screenshots and diagrams the slides use (see IMAGES).
The template's own slides are kept: slide 1 (title) is filled in, slide 2
(Contents) is reused as is and duplicated for every content slide, and
slide 3 (Thank You) stays last.
"""
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

TEMPLATE, MEDIA, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
SKILL = Path("/root/.claude/skills/synced/a7354f77-5f33-4073-b933-24eb27e67cf9_b510fed2-7fa9-4195-8dc6-daab537b082f/pptx/scripts")
WORK = OUT.with_suffix(".work")
ROOT = Path(__file__).resolve().parents[2]


def find_media(name):
    """MEDIA_DIR first, then the repository's own copies of the images."""
    for d in (MEDIA, ROOT / "docs" / "review3" / "assets", ROOT / "docs", ROOT / "docs" / "diagrams"):
        if (d / name).exists():
            return d / name
    raise FileNotFoundError(name)

EMU = 914400  # per inch
NAVY, SAFFRON, INK, GREY, CARD, LINE = "1F3A68", "C8691C", "212121", "595959", "EEF1F6", "C9D1DE"
TNR = '<a:latin typeface="Times New Roman"/><a:cs typeface="Times New Roman"/>'


def E(inches):
    return int(round(inches * EMU))


# ---------------------------------------------------------------- shapes
_id = [100]


def nid():
    _id[0] += 1
    return _id[0]


def run(text, sz=16, b=False, i=False, color=GREY, font=""):
    attrs = f' sz="{int(sz * 100)}"' + (' b="1"' if b else "") + (' i="1"' if i else "")
    return (f'<a:r><a:rPr lang="en-IN"{attrs} dirty="0"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill>{font}</a:rPr>'
            f'<a:t>{escape(text)}</a:t></a:r>')


def rich(text, sz=16, color=GREY, font="", base_b=False):
    """**bold** spans inside a line."""
    out = []
    for k, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if part:
            out.append(run(part, sz, b=base_b or k % 2 == 1, color=INK if k % 2 == 1 else color, font=font))
    return "".join(out)


def para(content, algn="l", bullet=None, before=6, lvl=0, ln=100):
    bu = '<a:buNone/>'
    ind = ""
    if bullet == "dot":
        bu = '<a:buFont typeface="Arial"/><a:buChar char="&#8226;"/>'
        ind = f' marL="{228600 + lvl * 228600}" indent="-228600"'
    elif bullet == "num":
        bu = '<a:buFont typeface="+mj-lt"/><a:buAutoNum type="arabicPeriod"/>'
        ind = ' marL="342900" indent="-342900"'
    return (f'<a:p><a:pPr algn="{algn}"{ind}><a:lnSpc><a:spcPct val="{ln * 1000}"/></a:lnSpc>'
            f'<a:spcBef><a:spcPts val="{before * 100}"/></a:spcBef>{bu}</a:pPr>{content}</a:p>')


def textbox(x, y, w, h, paras, anchor="t", fill=None, line=None, name="Text", inset=0.08):
    sp = f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>' if fill else "<a:noFill/>"
    ln = f'<a:ln w="9525"><a:solidFill><a:srgbClr val="{line}"/></a:solidFill></a:ln>' if line else "<a:ln><a:noFill/></a:ln>"
    geom = "roundRect" if fill else "rect"
    adj = '<a:avLst><a:gd name="adj" fmla="val 6000"/></a:avLst>' if fill else "<a:avLst/>"
    ins = E(inset)
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{nid()}" name="{name}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(w)}" cy="{E(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="{geom}">{adj}</a:prstGeom>{sp}{ln}</p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square" lIns="{ins}" tIns="{ins}" rIns="{ins}" bIns="{ins}" anchor="{anchor}"><a:normAutofit/></a:bodyPr>'
            f'<a:lstStyle/>{"".join(paras)}</p:txBody></p:sp>')


def title(text):
    # Same box, font and size as the template's "Contents" title.
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{nid()}" name="Title"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            '<p:spPr><a:xfrm><a:off x="628650" y="515816"/><a:ext cx="7886700" cy="890954"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln></p:spPr>'
            '<p:txBody><a:bodyPr wrap="square" lIns="68569" tIns="34275" rIns="68569" bIns="34275" anchor="ctr"><a:normAutofit/></a:bodyPr>'
            f'<a:lstStyle/><a:p><a:pPr algn="ctr"><a:lnSpc><a:spcPct val="90000"/></a:lnSpc></a:pPr>'
            f'<a:r><a:rPr lang="en-GB" sz="{3200 if len(text) <= 22 else 2600}" dirty="0">{TNR}</a:rPr><a:t>{escape(text)}</a:t></a:r></a:p></p:txBody></p:sp>')


def picture(rid, x, y, w, h, descr, border=True):
    ln = f'<a:ln w="9525"><a:solidFill><a:srgbClr val="{LINE}"/></a:solidFill></a:ln>' if border else ""
    return (f'<p:pic><p:nvPicPr><p:cNvPr id="{nid()}" name="{escape(descr)}" descr="{escape(descr)}"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
            f'<p:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
            f'<p:spPr><a:xfrm><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(w)}" cy="{E(h)}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{ln}</p:spPr></p:pic>')


def arrow(x, y, w, h):
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{nid()}" name="Arrow"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(w)}" cy="{E(h)}"/></a:xfrm><a:prstGeom prst="rightArrow"><a:avLst/></a:prstGeom>'
            f'<a:solidFill><a:srgbClr val="{SAFFRON}"/></a:solidFill><a:ln><a:noFill/></a:ln></p:spPr></p:sp>')


def table(x, y, widths, rows, sz=11, row_h=0.3, highlight=()):
    cols = "".join(f'<a:gridCol w="{E(w)}"/>' for w in widths)
    trs = []
    for r_i, row in enumerate(rows):
        head = r_i == 0
        cells = []
        for c_i, cell in enumerate(row):
            hl = r_i in highlight
            fill = NAVY if head else ("FBEBDD" if hl else ("FFFFFF" if r_i % 2 else "F5F7FA"))
            color = "FFFFFF" if head else INK
            algn = "l" if c_i == 0 else "ctr"
            cells.append(
                f'<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p><a:pPr algn="{algn}"/>'
                f'{run(cell, sz, b=head or hl, color=color)}</a:p></a:txBody>'
                f'<a:tcPr marL="64008" marR="64008" marT="36576" marB="36576" anchor="ctr">'
                f'<a:lnL w="6350"><a:solidFill><a:srgbClr val="{LINE}"/></a:solidFill></a:lnL>'
                f'<a:lnR w="6350"><a:solidFill><a:srgbClr val="{LINE}"/></a:solidFill></a:lnR>'
                f'<a:lnT w="6350"><a:solidFill><a:srgbClr val="{LINE}"/></a:solidFill></a:lnT>'
                f'<a:lnB w="6350"><a:solidFill><a:srgbClr val="{LINE}"/></a:solidFill></a:lnB>'
                f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill></a:tcPr></a:tc>')
        trs.append(f'<a:tr h="{E(row_h)}">{"".join(cells)}</a:tr>')
    return (f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{nid()}" name="Table"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
            f'<p:xfrm><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(sum(widths))}" cy="{E(row_h * len(rows))}"/></p:xfrm>'
            f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl><a:tblPr firstRow="1" bandRow="1"/>'
            f'<a:tblGrid>{cols}</a:tblGrid>{"".join(trs)}</a:tbl></a:graphicData></a:graphic></p:graphicFrame>')


def bullets(lines, sz=16, before=8):
    return [para(rich(t, sz), bullet="dot", before=before) for t in lines]


def stat(x, y, w, big, label, color=NAVY):
    return textbox(x, y, w, 1.05, [para(run(big, 28, b=True, color=color), algn="ctr", before=0),
                                   para(run(label, 11, color=GREY), algn="ctr", before=2)],
                   anchor="ctr", fill=CARD, name="Stat")


def card(x, y, w, h, head, body, sz=12, head_color=NAVY):
    ps = [para(run(head, 14, b=True, color=head_color), before=0)]
    ps += [para(rich(t, sz), before=4) for t in (body if isinstance(body, list) else [body])]
    return textbox(x, y, w, h, ps, fill=CARD, name=head, inset=0.12)


# ---------------------------------------------------------------- content
IMAGES = {
    "arch": "SwaraVeda_Architecture.png",
    "signin": "results_1.jpeg",
    "home": "results_2.jpeg",
    "archive": "results_3.jpeg",
    "shelf": "results_4.jpeg",
    "recording": "recording.png",
    "seq": "8_sequence_diagram.png",
    "usecase": "2_use_case_diagram.png",
}


def fit(img, max_w, max_h):
    from PIL import Image
    w, h = Image.open(find_media(IMAGES[img])).size
    s = min(max_w / w, max_h / h)
    return w * s, h * s


def S_abstract():
    return [title("Abstract"),
            textbox(0.55, 1.45, 8.9, 3.3, [
                para(rich("Most of India's spoken varieties, such as **Tulu, Kodava and Beary**, have little written text and no speech technology. Their songs, stories and everyday speech survive only orally.", 15), before=0),
                para(rich("We built **SwaraVeda**, a consent-first web archive. Members record speech in the browser (also offline); **Vani**, our speech assistant, drafts a time-aligned transcript with Whisper large-v3; native speakers correct it and verifiers approve it. Passages are searchable by words and by meaning and are exported as a training dataset.", 15), before=10),
                para(rich("Because every passage keeps both the machine draft and the human correction, we use that **correction effort** to choose the best stand-in (proxy) language for each dialect. On Odia, a language Whisper does not support, this lowered the character error rate from **44.6% to 37.7%**.", 15), before=10),
            ]),
            stat(0.55, 5.0, 2.1, "139", "dialects catalogued"),
            stat(2.82, 5.0, 2.1, "37.7%", "CER with chosen proxy", SAFFRON),
            stat(5.09, 5.0, 2.1, "127", "automated tests pass"),
            stat(7.36, 5.0, 2.1, "Live", "swara-veda.vercel.app")]


def S_intro():
    return [title("Introduction"),
            textbox(0.55, 1.45, 5.4, 4.8, bullets([
                "Many Indian dialects are **purely oral**: no written texts, no dictionaries, no speech technology",
                "Elders carry songs, rituals and knowledge (e.g. Tulu **paddanas**) that are lost when they are",
                "Speech AI such as Whisper covers Hindi, Kannada or Tamil, but **not Tulu, Toda, Kodava or Beary**",
                "Manual transcription is slow and needs native speakers, so field recordings sit unused",
                "A workaround is to transcribe a dialect **as if** it were a related language, but which language works best is not obvious",
            ], 15, 10)),
            card(6.2, 1.55, 3.25, 1.45, "The gap", "No platform combines consent, AI drafts and community correction for unwritten dialects."),
            card(6.2, 3.15, 3.25, 1.45, "Our idea", "AI writes the first draft; native speakers fix it; every fix is data.", head_color=SAFFRON),
            card(6.2, 4.75, 3.25, 1.45, "The result", "Verified, searchable text and a dataset to train speech AI for these dialects.")]


def S_objectives():
    return [title("Objectives and Problem Statement"),
            textbox(0.55, 1.45, 8.9, 1.25, [
                para(run("Problem statement", 14, b=True, color=SAFFRON), before=0),
                para(run("There is no simple, consent-aware platform where communities can record endangered dialects, get machine-drafted transcripts, correct and verify them, and turn them into a reusable dataset for speech technology; and no method to pick the right proxy language for each dialect.", 14, color=INK), before=4)],
                fill=CARD, inset=0.14),
            textbox(0.55, 2.9, 8.9, 3.4, [para(run("Objectives", 15, b=True, color=NAVY), before=0)] + [
                para(rich(t, 14), bullet="num", before=7) for t in [
                    "Collect recordings in the browser or by upload, with **two separate consents**, even without internet",
                    "Clean the audio and generate **timestamped transcripts** automatically with Vani",
                    "Let native speakers **correct**, and verifiers **approve**, every passage",
                    "Make the archive **searchable** by words and by meaning, with passage playback",
                    "**Choose each dialect's proxy language** from correction effort, and export consented data for training",
                ]])]


def S_arch():
    w, h = fit("arch", 8.9, 4.75)
    return [title("Proposed Model - Methodology"),
            picture("rIdArch", (10 - w) / 2, 1.4, w, h, "SwaraVeda architecture: browser app, FastAPI service, Supabase database and storage, Whisper and LLM APIs"),
            textbox(0.55, 1.4 + h + 0.05, 8.9, 0.4, [para(run("Fig. 1  Architecture: React web app, FastAPI service on Render, Supabase (PostgreSQL + pgvector, storage), Groq Whisper and LLM APIs", 11, i=True), algn="ctr", before=0)])]


def S_flow():
    steps = [("1  Record", "Browser or upload; consent to listen and to train AI; works offline"),
             ("2  Clean", "ffmpeg: 16 kHz mono, 80 Hz high-pass, -18 LUFS, Opus"),
             ("3  Draft", "Vani: Whisper large-v3 with the dialect's proxy language"),
             ("4  Correct", "Native speaker edits each passage while listening"),
             ("5  Verify", "Verifier approves; passage becomes verified"),
             ("6  Use", "Search by words or meaning; export dataset; re-rank proxies")]
    shapes = [title("Proposed Model - Workflow")]
    cw, gap = 2.75, 0.35
    for k, (h, b) in enumerate(steps):
        col, row = k % 3, k // 3
        x, y = 0.55 + col * (cw + gap), 1.6 + row * 2.0
        shapes.append(card(x, y, cw, 1.55, h, b, sz=12, head_color=SAFFRON if k in (2, 5) else NAVY))
        if col < 2:
            shapes.append(arrow(x + cw + 0.05, y + 0.62, 0.25, 0.3))
    shapes.append(textbox(0.55, 5.75, 8.9, 0.55, [para(rich("Each passage moves **needs correction -> needs verification -> verified**; every correction is stored next to Vani's draft.", 13), algn="ctr", before=0)]))
    return shapes


def S_algo_vani():
    lines = [
        "If a job for recording R is queued or running, return it; otherwise create job J",
        "Download R's audio (up to 200 MB)",
        "a <- ffmpeg(audio): mono, 16 kHz, high-pass 80 Hz, loudness -18 LUFS, Opus 32 kbit/s",
        "S <- Whisper-large-v3(a, language = D.proxy, temperature 0) -> timestamped segments",
        "Replace R's segments with S;  R.status <- transcribed",
        "For each segment s:  s.embedding <- MiniLM(s.text)  (384 dimensions)",
        "J.status <- completed (progress 5 -> 25 -> 70 -> 85 -> 100 %); on error J.status <- failed",
    ]
    return [title("Implementation Details (Algorithm)"),
            textbox(0.55, 1.4, 8.9, 0.4, [para(run("Algorithm 1: Transcription with Vani    input: recording R, dialect D", 15, b=True, color=NAVY), before=0)]),
            textbox(0.55, 1.85, 8.9, 3.2, [para(run(t, 14, color=INK), bullet="num", before=7) for t in lines], fill=CARD, inset=0.15),
            textbox(0.55, 5.25, 8.9, 1.0, [para(rich("**Search:** PostgreSQL full-text ranking for words; pgvector cosine distance for meaning. **Offline:** recordings wait in IndexedDB and upload when the connection returns. **Privacy:** every query and export checks both consents.", 13), before=0)])]


def S_algo_proxy():
    return [title("Implementation Details (Algorithm)"),
            textbox(0.55, 1.4, 8.9, 0.4, [para(run("Algorithm 2: Proxy-language selection from correction effort (our contribution)", 15, b=True, color=NAVY), before=0)]),
            textbox(0.55, 1.85, 5.2, 3.6, [para(run(t, 13, color=INK), bullet="num", before=6) for t in [
                "T <- sample of up to n corrected passages of dialect d (verified first)",
                "For each candidate language l in L(d) plus 'auto':",
                "    re-transcribe each clip of T with Whisper, language = l",
                "    C(d, l) <- total edit distance / total reference length",
                "l_best <- the candidate with the lowest C(d, l)",
                "Set d's proxy to l_best; repeat as verified passages grow",
            ]], fill=CARD, inset=0.15),
            card(6.0, 1.85, 3.45, 1.7, "Correction effort",
                 ["CER = Sum ED(draft, correction) / Sum |correction|", "ED = Levenshtein edit distance"], sz=12),
            card(6.0, 3.75, 3.45, 1.7, "Why it is free",
                 "The reference is the correction the community makes anyway: no extra labelling, only API calls.", sz=12, head_color=SAFFRON),
            textbox(0.55, 5.6, 8.9, 0.7, [para(rich("Built into the Manage page: per-dialect CER/WER, speakers, recordings, verified minutes, a background comparison job and **one-click switch** to the best proxy.", 13), before=0)])]


def S_stack():
    rows = [["Layer", "Technology", "Purpose"],
            ["Frontend", "React, TypeScript, Vite, Tailwind", "Recording wizard, synced transcript editor, search"],
            ["Backend", "FastAPI, SQLModel, Python 3", "Auth, recordings, review, search, export, jobs"],
            ["Database", "Supabase PostgreSQL + pgvector", "Data, full-text and vector search"],
            ["Storage", "Supabase Storage (signed URLs)", "Audio uploaded straight from the browser"],
            ["Speech AI", "Groq Whisper large-v3", "Timestamped drafts with a proxy language"],
            ["Language AI", "LLM API, MiniLM embeddings", "Translation, transliteration, meaning search"],
            ["Audio", "ffmpeg", "Cleaning and compression before recognition"],
            ["Deployment", "Vercel, Render, GitHub Actions", "Hosting and CI (127 tests, SQLite + PostgreSQL)"]]
    return [title("Implementation Details (Technology)"),
            table(0.55, 1.5, [1.6, 3.4, 3.9], rows, sz=12, row_h=0.47)]


def S_results1():
    shots = [("signin", "Sign-in: logo in 10 scripts"), ("home", "Home: live archive numbers"),
             ("archive", "Archive: recordings with review status"), ("shelf", "Dialect shelf: 139 dialects, search")]
    out = [title("Results")]
    for k, (img, cap) in enumerate(shots):
        col, row = k % 2, k // 2
        x, y = 0.85 + col * 4.3, 1.4 + row * 2.68
        out.append(picture(f"rId_{img}", x, y, 4.0, 4.0 * 910 / 1600, cap))
        out.append(textbox(x, y + 4.0 * 910 / 1600 + 0.02, 4.0, 0.3, [para(run(cap, 11, i=True), algn="ctr", before=0)]))
    return out


def S_results2():
    w, h = fit("recording", 5.0, 3.2)
    return [title("Results (continued)"),
            picture("rId_recording", 0.55, 1.45, w, h, "Recording page with Vani's transcript synced to the audio"),
            textbox(0.55, 1.45 + h, w, 0.3, [para(run("Recording page: transcript synced with the audio", 11, i=True), algn="ctr", before=0)]),
            textbox(5.8, 1.4, 3.7, 3.6, bullets([
                "**Deployed live** on Vercel, Render and Supabase",
                "Full record, transcribe, correct and verify cycle passes end-to-end browser tests",
                "**Offline** recordings upload by themselves later",
                "A 2 MB stereo WAV becomes **24 KB** before recognition",
                "**127 automated tests** pass on SQLite and PostgreSQL",
            ], 13, 7)),
            textbox(0.55, 5.15, 8.9, 0.35, [para(run("Pilot data in the live archive (per dialect, Review 3 snapshot)", 13, b=True, color=NAVY), before=0)]),
            table(0.55, 5.5, [2.6, 1.26, 1.26, 1.26, 1.26, 1.26],
                  [["Archive total", "Dialects", "Recordings", "Speakers", "Corrected", "Verified"],
                   ["11 recordings, 75 s of speech", "8", "11", "11", "5 of 12", "2"]], sz=11, row_h=0.34)]


def S_results3():
    rows = [["Proxy language", "CER (%)", "WER (%)", "Better / worse than auto"],
            ["Bengali (bn)", "44.5", "91.6", "16 / 9"],
            ["Assamese (as)", "60.7", "105.1", "19 / 80"],
            ["Hindi (hi)  - chosen", "37.7", "108.8", "52 / 42"],
            ["Automatic detection", "44.6", "92.9", "-"]]
    return [title("Results: Proxy-Language Selection"),
            textbox(0.55, 1.35, 8.9, 0.75, [para(rich("Benchmark: **Odia**, an Indian language Whisper does not support, from the public **FLEURS** dataset: 100 utterances (81 sentences, 19.1 min), run through Vani's own pipeline.", 13), before=0)]),
            table(0.55, 2.2, [2.9, 1.6, 1.6, 2.8], rows, sz=13, row_h=0.42, highlight=(3,)),
            stat(0.55, 4.5, 2.85, "-6.9 pts", "CER vs automatic detection (95% CI 4.2 to 9.6)", SAFFRON),
            stat(3.58, 4.5, 2.85, "Hindi", "chosen by correction effort, not by language family"),
            stat(6.6, 4.5, 2.85, "60.7%", "Assamese, a close relative, was worst"),
            textbox(0.55, 5.65, 8.9, 0.7, [para(run("Limitations: read speech, female speakers only; the per-utterance gain is not significant (sign test p = 0.35); WER is high because Hindi drafts split Odia words.", 11, i=True), before=0)])]


def S_outcome():
    return [title("Project Outcome (Publication/IPR)"),
            card(0.55, 1.5, 4.35, 2.45, "Publication",
                 ["\u201cChoosing Proxy Languages for Speech Recognition of Unwritten Indian Dialects Using Correction Effort\u201d",
                  "Submitted to **NCDTE 2026**; revised to address all three reviewer comments"], sz=13),
            card(5.1, 1.5, 4.35, 2.45, "Product",
                 ["**SwaraVeda** web archive, live at swara-veda.vercel.app",
                  "API at swaraveda-api.onrender.com; source on GitHub"], sz=13, head_color=SAFFRON),
            card(0.55, 4.15, 4.35, 2.05, "Dataset",
                 ["Consent-scoped export (JSON Lines / CSV) of every verified passage: audio link, times, draft, correction, translation, licence"], sz=13),
            card(5.1, 4.15, 4.35, 2.05, "IPR",
                 ["No patent or copyright filing yet. The correction-effort proxy selection is the novel element that could be protected."], sz=13)]


def S_conclusion():
    return [title("Conclusion"),
            textbox(0.55, 1.45, 5.3, 4.8, bullets([
                "SwaraVeda turns community recordings into **verified, searchable text** with explicit consent",
                "Vani gives a usable first draft even for dialects no speech model supports",
                "**Correction effort** picks each dialect's proxy language with no extra labelling",
                "On Odia it chose Hindi and cut CER by **6.9 points**, while a close relative (Assamese) was far worse",
                "The archive is deployed, tested and ready for field data",
            ], 15, 10)),
            card(6.1, 1.55, 3.35, 4.6, "Future work", [
                "Record Tulu, Kodava and Beary in the field",
                "Repeat the proxy comparison on verified field data",
                "Fine-tune Whisper on the exported data (LoRA)",
                "Speaker diarisation",
                "Interface in Kannada, Hindi and more"], sz=13, head_color=SAFFRON)]


def S_refs():
    refs = [
        "A. Radford et al., \u201cRobust speech recognition via large-scale weak supervision,\u201d Proc. ICML, 2023.",
        "V. Pratap et al., \u201cScaling speech technology to 1,000+ languages,\u201d JMLR, vol. 25, 2024.",
        "A. Conneau et al., \u201cFLEURS: Few-shot learning evaluation of universal representations of speech,\u201d Proc. IEEE SLT, 2023.",
        "A. Baevski et al., \u201cwav2vec 2.0: A framework for self-supervised learning of speech representations,\u201d Proc. NeurIPS, 2020.",
        "T. Javed et al., \u201cTowards building ASR systems for the next billion users,\u201d Proc. AAAI, 2022.",
        "R. Ardila et al., \u201cCommon Voice: A massively-multilingual speech corpus,\u201d Proc. LREC, 2020.",
        "S. Bird et al., \u201cAikuma: A mobile app for collaborative language documentation,\u201d ComputEL workshop, ACL, 2014.",
        "N. Reimers and I. Gurevych, \u201cSentence-BERT,\u201d Proc. EMNLP-IJCNLP, 2019.",
        "V. I. Levenshtein, \u201cBinary codes capable of correcting deletions, insertions, and reversals,\u201d Soviet Physics Doklady, 1966.",
        "S. R. Carroll et al., \u201cThe CARE principles for Indigenous data governance,\u201d Data Science Journal, 2020.",
        "C. Moseley, Ed., Atlas of the World's Languages in Danger, 3rd ed., UNESCO, 2010.",
    ]
    return [title("References"),
            textbox(0.55, 1.4, 8.9, 4.9, [para(run(r, 12, color=INK), bullet="num", before=5) for r in refs])]


CONTENT = [S_abstract, S_intro, S_objectives, S_arch, S_flow, S_algo_vani, S_algo_proxy, S_stack,
           S_results1, S_results2, S_results3, S_outcome, S_conclusion, S_refs]
RELS = {S_arch: {"rIdArch": "arch"},
        S_results1: {f"rId_{k}": k for k in ("signin", "home", "archive", "shelf")},
        S_results2: {"rId_recording": "recording"}}


# ---------------------------------------------------------------- assemble
def main():
    if WORK.exists():
        shutil.rmtree(WORK)
    zipfile.ZipFile(TEMPLATE).extractall(WORK)
    slides = WORK / "ppt" / "slides"
    # Duplicate the Contents slide once per content slide (structure first).
    names = []
    after = "slide2.xml"
    for _ in CONTENT:
        out = subprocess.run([sys.executable, str(SKILL / "add_slide.py"), str(WORK), "slide2.xml", "--after", after],
                             capture_output=True, text=True, check=True).stdout
        name = re.search(r"(slide\d+\.xml)", out.split("Created")[-1]).group(1)
        names.append(name)
        after = name

    # Title slide.
    s1 = (slides / "slide1.xml").read_text(encoding="utf-8")
    s1 = s1.replace("<a:t> TITLE</a:t>", "<a:t>SwaraVeda: A Community-Driven Digital Archive for Endangered Indian Dialects</a:t>", 1)
    s1 = s1.replace("Review 2 Presentation", "Review 3 Presentation")
    s1 = s1.replace("Academic year 2025 – 2026 Odd", "Academic year 2026 – 2027 Odd")
    people = iter(["Laksh Yadav - 1RF24CS094", "Mikul Swamy - 1RF24CS103", "Mohamad Aashim - 1RF24CS105", "Mohamed Ali - 1RF24CS106"])
    s1 = re.sub(r"<a:t>Name ?- ?USN</a:t>", lambda m: f"<a:t>{next(people)}</a:t>", s1)
    guide = iter(["Mrs. Priyanka K R", "Assistant Professor"])
    s1 = re.sub(r"<a:t>(Name|Designation)</a:t>", lambda m: f"<a:t>{next(guide)}</a:t>", s1)
    (slides / "slide1.xml").write_text(s1, encoding="utf-8")

    media = WORK / "ppt" / "media"
    for fn, name in zip(CONTENT, names):
        xml = (slides / name).read_text(encoding="utf-8")
        head, rest = xml.split("<p:sp>", 1)
        tail = xml[xml.rindex("</p:spTree>"):]
        _id[0] = 100
        xml = head + "".join(fn()) + tail
        (slides / name).write_text(xml, encoding="utf-8")
        rels_path = slides / "_rels" / f"{name}.rels"
        rels = rels_path.read_text(encoding="utf-8")
        # drop the duplicated notes of the Contents slide
        rels = re.sub(r'<Relationship [^>]*notesSlide[^>]*/>', "", rels)
        for rid, key in RELS.get(fn, {}).items():
            src = find_media(IMAGES[key])
            dest = f"sv_{key}{src.suffix.lower()}"
            shutil.copy(src, media / dest)
            rels = rels.replace("</Relationships>",
                                f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/{dest}"/></Relationships>')
        rels_path.write_text(rels, encoding="utf-8")

    ct = WORK / "[Content_Types].xml"
    c = ct.read_text(encoding="utf-8")
    for ext, mime in (("png", "image/png"), ("jpeg", "image/jpeg")):
        if f'Extension="{ext}"' not in c:
            c = c.replace("<Default ", f'<Default Extension="{ext}" ContentType="{mime}"/><Default ', 1)
    ct.write_text(c, encoding="utf-8")
    subprocess.run([sys.executable, str(SKILL / "clean.py"), str(WORK)], check=True, capture_output=True)
    if OUT.exists():
        OUT.unlink()
    subprocess.run(["zip", "-qXrD", str(OUT.resolve()), "."], cwd=WORK, check=True)
    shutil.rmtree(WORK)
    print("wrote", OUT, "with", 3 + len(CONTENT), "slides")


main()
