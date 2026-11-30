// usage: node render-svgs.js <dir-with-svgs> <outdir> [t_seconds]   Screenshots every .svg at 1600x900 scaled to 800x450 (animations frozen at t) and builds 2x2 contact sheets sheet-800-N.png
const fs = require('fs'), path = require('path'), cp = require('child_process'); const { playwright } = require('./pw.js');
const [, , dir, out, tArg] = process.argv; const t = +(tArg || 0);
(async () => {
  fs.mkdirSync(out, { recursive: true }); for (const f of fs.readdirSync(out)) if (/^(c\d+|sheet)-800/.test(f)) fs.unlinkSync(path.join(out, f));
  const b = await playwright.chromium.launch(); const p = await (await b.newContext({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 0.5 })).newPage();
  const files = fs.readdirSync(dir).filter(f => f.endsWith('.svg')).sort(); let i = 0;
  for (const f of files) { await p.goto('file://' + path.resolve(dir, f)); await p.evaluate(s => { document.getAnimations().forEach(a => { a.pause(); a.currentTime = s * 1000; }); }, t);
    await p.screenshot({ path: path.join(out, `c${String(++i).padStart(2, '0')}-800.png`) }); console.log(String(i).padStart(2, '0'), f); }
  await b.close(); cp.execFileSync('python3', [path.join(__dirname, 'sheets.py'), out, '800'], { stdio: 'inherit' });
})();
