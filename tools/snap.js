// usage: node snap.js <chapter-dir> <outdir>   Screenshots the main blocks (for before/after refactor comparisons).
const path = require('path'); const { playwright } = require('./pw.js');
const [, , dir, out, pageName = 'index.html'] = process.argv;   // optional 3rd arg: a page beside index.html (regression builds)
(async () => {
  const b = await playwright.chromium.launch();
  for (const [w, scheme] of [[1280, 'light'], [390, 'dark']]) {
    const ctx = await b.newContext({ viewport: { width: w, height: 900 }, colorScheme: scheme }); const p = await ctx.newPage();
    await p.goto('file://' + path.resolve(dir, pageName));
    await p.addStyleTag({ content: 'nav.here{position:static!important}' });
    await p.evaluate(async () => { for (const i of document.images) i.loading = 'eager'; await Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; }))); });
    const ids = await p.$$eval('section.panel, .box', es => es.map(e => e.id).filter(Boolean));
    for (const id of ids) { const e = await p.$('#' + id); await e.screenshot({ path: `${out}/${id}-${w}-${scheme}.png` }); }
    await ctx.close();
  }
  await b.close();
})();
