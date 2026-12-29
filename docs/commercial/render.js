// Render ad.html frame by frame into a video with the music underneath.
// usage: node render.js MUSIC.wav OUT.mp4              (full 30 s video)
//        node render.js --preview OUT_PREFIX t1,t2,...  (still frames, for checking)
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');

const FPS = 30, DUR = 30;
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  await p.goto('file://' + path.join(__dirname, 'ad.html'));
  await p.evaluate(() => window.ready());

  if (process.argv[2] === '--preview') {
    for (const t of process.argv[4].split(',').map(Number)) {
      await p.evaluate((x) => window.render(x), t);
      await p.screenshot({ path: `${process.argv[3]}_${t.toFixed(2).padStart(5, '0')}.jpg`, type: 'jpeg', quality: 90 });
    }
    await b.close();
    return;
  }

  const [music, out] = process.argv.slice(2);
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error',
    '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-',
    '-i', music,
    '-filter:a', 'aresample=48000,lowpass=f=16000,loudnorm=I=-14:TP=-1.5:LRA=9,alimiter=limit=0.7:level=false',
    '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p',
    '-c:a', 'aac', '-b:a', '256k', '-t', String(DUR), '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] });
  const n = FPS * DUR;
  for (let k = 0; k < n; k++) {
    await p.evaluate((x) => window.render(x), k / FPS);
    const png = await p.screenshot({ type: 'png' });
    if (!ff.stdin.write(png)) await new Promise((r) => ff.stdin.once('drain', r));
    if (k % 150 === 0) console.log(`frame ${k}/${n}`);
  }
  ff.stdin.end();
  await new Promise((r) => ff.on('close', r));
  await b.close();
  console.log('wrote', out);
})();
