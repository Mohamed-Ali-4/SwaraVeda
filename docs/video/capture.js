// Screenshots of the live site for the intro video (2x, 1600x900 pages).
// usage: SWARAVEDA_EMAIL=... SWARAVEDA_PASSWORD=... node capture.js OUT_DIR
// The account only needs the ordinary contributor role. Nothing is saved on the
// site: the new-recording wizard is filled in but never uploaded.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const OUT = path.resolve(process.argv[2] || 'shots');
const SITE = 'https://swara-veda.vercel.app';
const RECORDING = '/recordings/4a25ece8-b3be-46ae-99dd-9c69a85cd420'; // the verified Beary recording
const SEARCH_WORD = 'ತುಂಬ'; // a word in a corrected Tulu passage

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const sample = path.join(OUT, 'sample.wav');
  require('child_process').execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'lavfi', '-i', 'sine=frequency=220:duration=4', '-ar', '16000', sample]);
  const b = await chromium.launch();
  const opts = { viewport: { width: 1600, height: 900 }, deviceScaleFactor: 2 };
  const p = await (await b.newContext(opts)).newPage();
  const shot = async (n, wait = 4000) => { await p.waitForTimeout(wait); await p.screenshot({ path: path.join(OUT, n + '.png') }); console.log('shot', n); };

  // Signed out: the sign-in page, whose logo cycles through scripts (frames ~0.6 s apart).
  await p.goto(SITE + '/'); await p.waitForTimeout(4000);
  for (let i = 0; i < 14; i++) await p.screenshot({ path: path.join(OUT, `login_${String(i).padStart(2, '0')}.png`) });

  await p.getByPlaceholder('you@example.com').fill(process.env.SWARAVEDA_EMAIL);
  await p.getByPlaceholder('Your password').fill(process.env.SWARAVEDA_PASSWORD);
  await p.getByRole('button', { name: 'Sign in', exact: true }).click();
  await p.waitForTimeout(6000);

  await p.goto(SITE + '/'); await shot('home', 6000);
  await p.goto(SITE + '/recordings/new'); await p.waitForTimeout(4000);
  await p.setInputFiles('input[type=file]', sample); await shot('new1', 1500);
  await p.getByRole('button', { name: /Continue/ }).click(); await p.waitForTimeout(1200);
  await p.fill('#rec-title', 'Harvest song from Udupi');
  await p.selectOption('#rec-dialect', { label: 'Tulu' });
  await p.fill('#rec-speaker', 'Village elder');
  await p.fill('#rec-place', 'Udupi');
  await shot('new2', 800);
  await p.getByRole('button', { name: /Continue/ }).click(); await shot('new3', 1500);
  await p.goto(SITE + '/recordings'); await shot('archive', 7000);
  await p.goto(SITE + RECORDING); await shot('rec', 8000);
  await p.mouse.click(1, 1); await p.keyboard.press('Space'); await shot('rec_play', 2600);
  await p.goto(SITE + '/search'); await p.waitForTimeout(3500);
  await p.getByPlaceholder('Words that were said').fill(SEARCH_WORD);
  await p.getByRole('button', { name: 'Search', exact: true }).click(); await shot('search', 6000);
  await p.goto(SITE + '/review'); await shot('review', 8000);
  await p.goto(SITE + '/dialects'); await shot('shelf1', 12000);
  for (let i = 0; i < 4; i++) { await p.keyboard.press('ArrowRight'); await p.waitForTimeout(350); }
  await shot('shelf2', 1500);
  await p.keyboard.press('Enter'); await shot('shelf3', 2500);
  await b.close();
})();
