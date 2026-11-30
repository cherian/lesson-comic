// usage: node comp.js <chapter-dir> <outdir> <width> <light|dark>   One screenshot per finished panel (picture + bubbles) and 2x2 contact sheets.
const path = require('path'), cp = require('child_process'); const { playwright } = require('./pw.js');
const [, , dir, out, w, scheme] = process.argv;
(async () => {
  const b = await playwright.chromium.launch(); const ctx = await b.newContext({ viewport: { width: +w, height: 900 }, colorScheme: scheme || 'light' }); const p = await ctx.newPage();
  await p.goto('file://' + path.resolve(dir, 'index.html')); await p.addStyleTag({ content: 'nav.dots{display:none!important}' });
  await p.evaluate(async () => { for (const i of document.images) i.loading = 'eager'; await Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; }))); });
  const figs = await p.$$('section.panel figure.art');
  for (const f of figs) { const id = await f.evaluate(e => e.closest('section').id); await f.screenshot({ path: `${out}/c${id.slice(1).padStart(2, '0')}-${w}.png` }); }
  await b.close(); cp.execFileSync('python3', [path.join(__dirname, 'sheets.py'), out, w], { stdio: 'inherit' });
})();
