// usage: node svg-anim-check.js <chapter-dir>   For every animated SVG with a water fill that slides (keyframes "mv"), freezes it at 6 moments of its loop
// and checks that water still covers the WHOLE bottom edge of the frame (a path that is too short empties the frame mid-loop). Exits 1 on any failure.
const fs = require('fs'), path = require('path'); const { playwright } = require('./pw.js'); const PNG = require('child_process');
const dir = path.resolve(process.argv[2]); let failures = 0; const fail = m => { failures++; console.log('FAIL ' + m); };
(async () => {
  const files = fs.readdirSync(dir).filter(f => f.endsWith('.svg') && /@keyframes mv\b/.test(fs.readFileSync(path.join(dir, f), 'utf8')) && /class="wb"/.test(fs.readFileSync(path.join(dir, f), 'utf8')));
  const b = await playwright.chromium.launch(); const p = await (await b.newContext({ viewport: { width: 1600, height: 900 } })).newPage(); let n = 0;
  for (const f of files) {
    await p.goto('file://' + path.join(dir, f));
    const T = await p.evaluate(() => Math.max(...document.getAnimations().map(a => a.effect.getComputedTiming().duration)));
    for (const frac of [0, .17, .38, .5, .71, .995]) {
      await p.evaluate(t => document.getAnimations().forEach(a => { a.pause(); a.currentTime = t; }), T * frac);
      const shot = await p.screenshot({ clip: { x: 0, y: 886, width: 1600, height: 8 } }); n++;
      const out = PNG.execFileSync('python3', ['-I', '-c', 'import sys,io\nfrom PIL import Image\nim=Image.open(io.BytesIO(sys.stdin.buffer.read())).convert("RGB")\nw,h=im.size\nbad=[x for x in range(0,w,4) if im.getpixel((x,h//2))[0]>200]\nprint(len(bad), bad[:1][0] if bad else -1)'], { input: shot }).toString().trim().split(' ');
      if (+out[0] > 0) fail(`${f} at ${(frac * 100).toFixed(0)}% of its loop: ${out[0]} columns along the bottom edge are empty sky (first at x=${out[1]})`);
    }
  }
  await b.close(); console.log(failures ? `SVG ANIMATION CHECK FAILED: ${failures} problem(s)` : `SVG ANIMATION CHECK PASSED (${files.length} moving diagrams, ${n} frames)`); process.exit(failures ? 1 : 0);
})();
