// Phone-size screenshots of the live site (390x844 at 3x) for the commercial.
// usage: SWARAVEDA_EMAIL=... SWARAVEDA_PASSWORD=... node capture_phone.js OUT_DIR
const { chromium } = require('playwright');
const path = require('path');
const OUT = process.argv[2];
const SITE = 'https://swara-veda.vercel.app';
(async () => {
  require('fs').mkdirSync(OUT, { recursive: true });
  const b = await chromium.launch();
  const p = await (await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true })).newPage();
  const shot = async (n, wait = 4000) => { await p.waitForTimeout(wait); await p.screenshot({ path: path.join(OUT, n + '.png') }); console.log('shot', n); };
  await p.goto(SITE + '/'); await shot('m_login', 5000);
  for (let i = 0; i < 6; i++) await p.screenshot({ path: path.join(OUT, `m_logo_${i}.png`) });
  await p.getByPlaceholder('you@example.com').fill(process.env.SWARAVEDA_EMAIL);
  await p.getByPlaceholder('Your password').fill(process.env.SWARAVEDA_PASSWORD);
  await p.getByPlaceholder('Your password').press('Enter');
  await p.waitForTimeout(6000);
  await p.goto(SITE + '/'); await shot('m_home', 6000);
  await p.goto(SITE + '/recordings/new'); await shot('m_new1', 4000);
  await p.goto(SITE + '/recordings/4a25ece8-b3be-46ae-99dd-9c69a85cd420'); await shot('m_rec', 8000);
  await p.evaluate(() => window.scrollTo(0, 420)); await shot('m_rec2', 1500);
  await p.goto(SITE + '/dialects'); await shot('m_shelf', 12000);
  await p.goto(SITE + '/review'); await shot('m_review', 8000);
  await b.close();
})();
