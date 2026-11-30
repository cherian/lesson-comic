// usage: node qa.js <chapter-dir>      Layout/render QA. Expectations come from data.js. Exits 1 on any failure.
const fs = require('fs'), path = require('path');
const { playwright, loadLesson } = require('./pw.js');
const chapterDir = path.resolve(process.argv[2]); const L = loadLesson(chapterDir);
let failures = 0; const fail = m => { failures++; console.log('FAIL ' + m); };
// --- static: every image exists, and nothing unreferenced is lying in the chapter folder ---
const refs = new Set(L.panels.map(p => p.img));
for (const r of refs) if (!fs.existsSync(path.join(chapterDir, r))) fail('missing image ' + r);
for (const f of fs.readdirSync(chapterDir)) if (/\.(png|jpe?g|svg|webp|gif)$/i.test(f) && !refs.has(f)) fail('stray image not used by data.js: ' + f);
const nPanels = L.panels.length + (L.bq ? 1 : 0);
const MC = (L.mc && L.mc.items) || [], TF = (L.tf && L.tf.items) || [];
const BOSS = L.mc && L.mc.mode === 'boss', FIB = L.tf && L.tf.mode === 'fib';
const secCount = {}; MC.forEach(x => { if (x.sec) secCount[x.sec] = (secCount[x.sec] || 0) + 1; }); TF.forEach(t => { const s = (t[3] || {}).sec; if (s) secCount[s] = (secCount[s] || 0) + 1; });
const expCP = Object.keys(secCount).length;
const expGames = (L.order && L.order.steps && L.order.steps.length >= 3 ? 1 : 0) + (L.matchWords === true && (L.cards || []).length >= 3 ? 1 : 0) + (L.cause && L.cause.length >= 3 ? 1 : 0) + (L.comicSays ? 1 : 0) + ((L.bookQuotes || []).length ? 1 : 0) + (((L.matchSound || {}).items || []).length ? 1 : 0);
if (MC.some(x => x.sec) && !BOSS) fail('quiz items have "sec" (checkpoints) but mc.mode is not "boss": set the mode so every item has one stable view');
if (TF.some(t => (t[3] || {}).sec) && !FIB) fail('true/false items have "sec" (checkpoints) but tf.mode is not "fib": set the mode so every item has one stable view');
const picImgs = ((L.mc && L.mc.items) || []).reduce((n, x) => n + (x.o.filter(o => o && typeof o === 'object' && o.panel).length) * (1 + (x.sec ? 1 : 0)), 0);   // picture options are shown in the quiz (and again in a checkpoint)
const SCI = !!(L.meta && L.meta.science), NSVG = L.panels.filter(p => /\.svg$/.test(p.img)).length;
const TR = L.traps || [], TRY = L.tryIt || [], NCORE = L.panels.filter(p => p.core).length;
const expImgs = L.panels.length + (L.bq ? L.bq.reasons.length : 0) + picImgs;
const expBubbles = L.panels.reduce((a, p) => a + p.bubbles.length, 0);
const expScripts = L.panels.filter(p => p.bubbles.length).length;
(async () => {
  const browser = await playwright.chromium.launch();
  for (const scheme of ['light', 'dark']) for (const w of [1280, 740, 660, 390]) {
    const ctx = await browser.newContext({ viewport: { width: w, height: 900 }, colorScheme: scheme }); const p = await ctx.newPage();
    const errs = []; p.on('pageerror', e => errs.push(String(e))); p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
    await p.goto('file://' + path.join(chapterDir, process.env.PAGE || 'index.html'));
    await p.evaluate(async () => { for (const i of document.images) i.loading = 'eager'; await Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; }))); });
    const r = await p.evaluate(() => {
      const o = { imgs: document.images.length, broken: [...document.images].filter(i => !i.naturalWidth).map(i => i.getAttribute('src')), hscroll: document.documentElement.scrollWidth > document.documentElement.clientWidth,
        panels: document.querySelectorAll('section.panel').length, outside: [], overlap: [], shown: 0, scripts: 0 };
      document.querySelectorAll('figure.art').forEach(f => {
        const fb = f.getBoundingClientRect(), id = f.closest('section').id; const bs = [...f.querySelectorAll('.bub')].filter(b => getComputedStyle(b).display !== 'none'); o.shown += bs.length;
        bs.forEach(b => { const q = b.getBoundingClientRect(); if (q.left < fb.left - 1 || q.right > fb.right + 1 || q.top < fb.top - 1 || q.bottom > fb.bottom + 1) o.outside.push(id); });
        for (let i = 0; i < bs.length; i++) for (let j = i + 1; j < bs.length; j++) { const a = bs[i].getBoundingClientRect(), c = bs[j].getBoundingClientRect(); if (a.left < c.right && c.left < a.right && a.top < c.bottom && c.top < a.bottom) o.overlap.push(id); }
      });
      o.mapBad = []; for (const sec of document.querySelectorAll('section.panel')) { const svg = sec.querySelector('svg.mapov'), leg = sec.querySelector('ol.legend'); if (svg || leg) o.mapBad.push([sec.id, svg ? svg.querySelectorAll('g.pin').length : -1, leg ? leg.querySelectorAll('li').length - 1 : -1]); }
      o.cp = [...document.querySelectorAll('.box.cp')].map(e => e.id + ':' + e.querySelectorAll('.q').length); o.bossQ = document.querySelectorAll('#quiz .q.gm').length; o.rounds = document.querySelectorAll('#quiz .round').length; o.fibQ = document.querySelectorAll('#tf .q.gm').length;
      const r1 = document.querySelector('#round-1'); o.round1 = !!r1 && r1.getClientRects().length > 0; o.laterRounds = [...document.querySelectorAll('#quiz .round')].slice(1).filter(r => r.getClientRects().length).length;
      o.gamesSecs = document.querySelectorAll('#games .gm-sec').length; o.deep = document.querySelectorAll('#deep .deep').length; o.bar = !!document.querySelector('nav.here #starcount') && document.querySelector('nav.here #starcount').getClientRects().length > 0; o.here = !!document.querySelector('nav.here #here') && !document.querySelector('nav.here a'); o.navH = Math.round(document.querySelector('nav.here').getBoundingClientRect().height); o.shortpath = !!document.querySelector('.shortpath'); o.ptools = !!document.querySelector('#ptools #reset');
      o.small = [...document.querySelectorAll('.tap, #here, header .hdrlinks a, #next a')].filter(b => b.getClientRects().length && (b.getBoundingClientRect().height < 43.5 || b.getBoundingClientRect().width < 43.5)).map(b => (b.id || b.className || b.tagName) + ':' + Math.round(b.getBoundingClientRect().width) + 'x' + Math.round(b.getBoundingClientRect().height)).slice(0, 5);
      o.traps = document.querySelectorAll('#traps .q.gm').length; o.tryit = document.querySelectorAll('.box.tryit').length; o.lab = !!document.querySelector('#lab svg.labsvg path.wline, #lab svg.labsvg path.sndline, #lab svg.labsvg path.ltwave'); o.labSliders = [...document.querySelectorAll('#lab input[type=range]')].filter(i => i.getClientRects().length && i.getBoundingClientRect().height < 43.5).length;
      o.smallAll = [...document.querySelectorAll('button, input[type=range]')].filter(b => b.getClientRects().length && b.getBoundingClientRect().height < 43.5).map(b => (b.id || b.className || b.textContent.trim().slice(0, 18))).slice(0, 5); o.zoomVisible = [...document.querySelectorAll('button.zoombtn')].filter(b => b.getClientRects().length).length; o.zoomAll = document.querySelectorAll('button.zoombtn').length;
      o.quickBtn = !!document.querySelector('#quickbtn'); o.ncoreDom = document.querySelectorAll('section.panel.core').length; o.labW = document.querySelector('#lab') ? document.querySelector('#lab').scrollWidth > document.querySelector('#lab').clientWidth + 1 : false;
      o.scripts = [...document.querySelectorAll('.script')].filter(s => getComputedStyle(s).display !== 'none').length; return o; });
    const tag = `${scheme} ${w}`; const wide = w >= 720;
    if (r.imgs !== expImgs) fail(`${tag}: ${r.imgs} images, expected ${expImgs}`);
    if (r.broken.length) fail(`${tag}: broken images ${r.broken}`);
    if (r.hscroll) fail(`${tag}: horizontal scroll`);
    if (r.panels !== nPanels) fail(`${tag}: ${r.panels} panels, expected ${nPanels}`);
    if (r.outside.length) fail(`${tag}: bubbles outside picture in ${r.outside}`);
    if (r.overlap.length) fail(`${tag}: overlapping bubbles in ${r.overlap}`);
    if (wide && r.shown !== expBubbles) fail(`${tag}: ${r.shown} bubbles shown, expected ${expBubbles}`);
    if (!wide && (r.shown !== 0 || r.scripts !== expScripts)) fail(`${tag}: narrow layout shows ${r.shown} bubbles and ${r.scripts} scripts (expected 0 and ${expScripts})`);
    const expMaps = L.panels.filter(p => p.map); if (r.mapBad.length !== expMaps.length) fail(`${tag}: ${r.mapBad.length} map overlays rendered, expected ${expMaps.length}`);
    for (const [id, pinsN, legN] of r.mapBad) { const want = (L.maps && L.maps[(L.panels.find(p => 'p' + p.n === id) || {}).map] || { pins: [] }).pins.length; if (!want || pinsN !== want || legN !== want) fail(`${tag}: ${id} map has ${pinsN} pins and ${legN} legend rows, expected ${want}`); }
    if (r.cp.length !== expCP) fail(`${tag}: ${r.cp.length} checkpoint boxes, expected ${expCP}`);
    for (const c of r.cp) { const [s, n] = [c.slice(3), +c.split(':')[1]]; if (n !== secCount[c.split(':')[0].slice(3)]) fail(`${tag}: ${c.split(':')[0]} shows ${n} questions, expected ${secCount[c.split(':')[0].slice(3)]}`); }
    if (BOSS && (r.bossQ !== MC.length || r.rounds !== Math.ceil(MC.length / 5))) fail(`${tag}: boss quiz shows ${r.bossQ} questions in ${r.rounds} rounds, expected ${MC.length} in ${Math.ceil(MC.length / 5)}`);
    if (BOSS && !r.round1) fail(`${tag}: boss quiz round 1 is not visible`);
    if (BOSS && r.laterRounds) fail(`${tag}: ${r.laterRounds} later boss rounds are already open (they should unlock one at a time)`);
    if (FIB && r.fibQ !== TF.length) fail(`${tag}: fact-or-fib shows ${r.fibQ} items, expected ${TF.length}`);
    if (r.gamesSecs !== expGames) fail(`${tag}: ${r.gamesSecs} game sections, expected ${expGames}`);
    if (r.deep !== (L.deep || []).length) fail(`${tag}: ${r.deep} deep questions, expected ${(L.deep || []).length}`);
    if (r.bar !== !!L.badge) fail(`${tag}: star bar visible=${r.bar}, expected ${!!L.badge}`);
    if (!!L.badge !== r.shortpath) fail(`${tag}: short-path guide present=${r.shortpath}, expected ${!!L.badge}`);
    if (!!L.badge && !r.ptools) fail(`${tag}: the Start over / replay row is missing`);
    if (!r.here) fail(`${tag}: the top bar is not the single "you are here" button (or a strip of links is still there)`); if (w >= 390 && r.navH > 64) fail(`${tag}: the top bar is ${r.navH}px tall (should be one row)`);
    if (r.small.length) fail(`${tag}: tap targets smaller than 44px: ${r.small.join(', ')}`);
    if (SCI) { if (r.smallAll.length) fail(`${tag}: controls shorter than 44px: ${r.smallAll.join(', ')}`); if (r.zoomAll !== NSVG) fail(`${tag}: ${r.zoomAll} enlarge buttons, expected ${NSVG} (one per diagram)`); if ((wide ? 0 : NSVG) !== r.zoomVisible) fail(`${tag}: ${r.zoomVisible} enlarge buttons visible, expected ${wide ? 0 : NSVG}`); }
    if (r.traps !== TR.length) fail(`${tag}: ${r.traps} trap cards, expected ${TR.length}`);
    if (r.tryit !== TRY.length) fail(`${tag}: ${r.tryit} try-it boxes, expected ${TRY.length}`);
    if (!!L.lab !== r.lab) fail(`${tag}: lab rendered=${r.lab}, expected ${!!L.lab}`);
    if (r.labSliders) fail(`${tag}: ${r.labSliders} lab slider(s) shorter than 44px`); if (r.labW) fail(`${tag}: the lab is wider than its box (sideways scroll)`);
    if (!!NCORE !== r.quickBtn) fail(`${tag}: quick-path button present=${r.quickBtn}, expected ${!!NCORE}`);
    if (NCORE && r.ncoreDom !== NCORE + (L.bq ? 1 : 0)) fail(`${tag}: ${r.ncoreDom} core panels in the page, expected ${NCORE + (L.bq ? 1 : 0)}`);
    if (errs.length) fail(`${tag}: page errors ${errs.slice(0, 2)}`);
    if (SCI && !wide && NSVG && w === 390) { const zb = await p.$('button.zoombtn'); await zb.scrollIntoViewIfNeeded(); await zb.click(); const ok = await p.evaluate(async () => { const d = document.querySelector('dialog.zoom[open]'); if (!d) return 'dialog did not open'; if (document.body.style.overflow !== 'hidden') return 'the page behind can still scroll'; const sc = d.querySelector('.zoomscroll'); if (sc.getAttribute('tabindex') !== '0') return 'the scroller cannot be reached by keyboard'; const im = d.querySelector('img'); await new Promise(r => im.complete ? r() : (im.onload = im.onerror = r)); return im.naturalWidth && im.getBoundingClientRect().width >= 800 ? 'ok' : 'enlarged image is only ' + Math.round(im.getBoundingClientRect().width) + 'px wide'; }); if (ok !== 'ok') fail(`${tag}: enlarge view: ${ok}`); await p.keyboard.press('Escape'); if (await p.$('dialog.zoom[open]')) fail(`${tag}: Escape did not close the enlarge view`); if (!(await p.waitForFunction(() => document.body.style.overflow !== 'hidden', null, { timeout: 1500 }).then(() => true, () => false))) fail(`${tag}: the page stayed locked after closing the enlarge view`); /* the dialog's own 'close' event unlocks it a moment after Escape */ }
    console.log((failures ? '' : 'ok   ') + tag, JSON.stringify({ imgs: r.imgs, panels: r.panels, bubbles: r.shown, scripts: r.scripts }));
    await ctx.close();
  }
  await browser.close(); console.log(failures ? `QA FAILED: ${failures} problem(s)` : 'QA PASSED'); process.exit(failures ? 1 : 0);
})();
