// usage: node teacher-smoke.js <unit-dir>   Plays the grown-up quiz page like a parent would. Exits 1 on any failure.
const fs = require('fs'), path = require('path'); const { playwright } = require('./pw.js');
const unit = path.resolve(process.argv[2]); const url = 'file://' + path.join(unit, 'teacher.html');
const html = fs.readFileSync(path.join(unit, 'teacher.html'), 'utf8'); const T = JSON.parse(html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1].replace(/<\\\//g, '</'));
let failures = 0; const fail = m => { failures++; console.log('FAIL ' + m); };
const stored = p => p.evaluate(() => { const k = Object.keys(localStorage).find(k => k.startsWith('teacher:')); return k ? JSON.parse(localStorage.getItem(k)).res : {}; });
(async () => {
  const b = await playwright.chromium.launch();
  for (const [w, scheme] of [[1280, 'light'], [390, 'dark']]) {
    const ctx = await b.newContext({ viewport: { width: w, height: 900 }, colorScheme: scheme }); const p = await ctx.newPage(); const errs = []; p.on('pageerror', e => errs.push(String(e))); p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
    await p.goto(url); await p.evaluate(() => { try { localStorage.clear(); } catch (e) {} }); await p.reload(); const tag = `${scheme} ${w}`;
    if (await p.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)) fail(`${tag}: sideways scroll`);
    const small = await p.$$eval('button', bs => bs.filter(b => b.getClientRects().length && (b.getBoundingClientRect().height < 43.5)).map(b => b.textContent.trim().slice(0, 20)).slice(0, 4)); if (small.length) fail(`${tag}: buttons shorter than 44px: ${small}`);
    const openFilters = async () => { if (!(await p.$eval('#filters', d => d.open))) await p.click('#filters summary'); };
    const counter = async () => (await p.textContent('#counter')).trim();
    if (!(await counter()).endsWith('of ' + T.cards.length)) fail(`${tag}: counter "${await counter()}", expected ${T.cards.length} cards`);
    for (const c of T.cards) { if (!c.q || !c.answer) fail(`card ${c.key} has no question or answer`); if (!c.pg) fail(`card ${c.key} has no page`); if (c.type !== 'official' && !c.evidence) fail(`card ${c.key} has no book sentence`); if (!c.panel && c.type !== 'word') fail(`card ${c.key} has no panel to point at`); }
    const key1 = await p.getAttribute('#card', 'data-key'); if (!(await p.$('#show'))) fail(`${tag}: no "Show answer" button`);
    if (await p.$('#answer')) fail(`${tag}: the answer is visible before it is asked for`);
    await p.click('#show'); if (!(await p.$('#answer'))) fail(`${tag}: the answer did not appear`);
    const c1 = T.cards.find(c => c.key === key1); if (c1 && !(await p.textContent('#answer')).includes(c1.answer.slice(0, 20))) fail(`${tag}: the answer shown is not card ${key1}'s`);
    await p.click('.marks .missed'); if ((await counter()) !== `Card 2 of ${T.cards.length}`) fail(`${tag}: after marking, counter says "${await counter()}"`);
    let saved = await stored(p); if (!saved[key1] || saved[key1].last !== 'missed') fail(`${tag}: the result was not saved`);
    await p.keyboard.press('Space'); if (!(await p.$('#answer'))) fail(`${tag}: space did not show the answer`); await p.keyboard.press('1');
    saved = await stored(p); if (Object.keys(saved).length !== 2) fail(`${tag}: keyboard marking did not save (${Object.keys(saved).length} results)`);
    await p.reload(); await p.click('#tab-prog'); if (!(await p.textContent('#p-prog')).includes('2 of ' + T.cards.length + ' cards tried')) fail(`${tag}: progress was lost on reload`);
    await p.click('#tab-quiz'); await openFilters(); await p.click('#f-missed'); if ((await counter()) !== 'Card 1 of 1') fail(`${tag}: the missed pile should hold 1 card, counter says "${await counter()}"`); else if ((await p.getAttribute('#card', 'data-key')) !== key1) fail(`${tag}: the missed pile holds the wrong card`);
    await p.click('#f-missed');
    if (T.chapters.length > 1) { await p.click('#f-ch button[data-k="1"]'); const n2 = T.cards.filter(c => c.ch !== 1).length; if (!(await counter()).endsWith('of ' + n2)) fail(`${tag}: chapter filter gave "${await counter()}", expected ${n2}`); await p.click('#f-ch button[data-k="1"]'); }
    await p.click('#f-type button[data-k="word"]'); const nw = T.cards.filter(c => c.type !== 'word').length; if (!(await counter()).endsWith('of ' + nw)) fail(`${tag}: type filter gave "${await counter()}", expected ${nw}`); await p.click('#f-type button[data-k="word"]');
    await p.click('#f-choices'); await p.click('#f-choices');
    // section filter: one section narrows the deck to exactly its cards; none picked means everything
    const sk = T.cards.find(c => c.sec).ch + '|' + T.cards.find(c => c.sec).sec; const nsec = T.cards.filter(c => c.ch + '|' + c.sec === sk).length;
    await p.click(`#f-sec button[data-k="${sk}"]`); if (!(await counter()).endsWith('of ' + nsec)) fail(`${tag}: section filter gave "${await counter()}", expected ${nsec}`);
    await p.click(`#f-sec button[data-k="${sk}"]`); if (!(await counter()).endsWith('of ' + T.cards.length)) fail(`${tag}: clearing the section filter gave "${await counter()}", expected all ${T.cards.length}`);
    // a short round: only words + official items, then mark everything missed and use the end screen
    for (const t of ['question', 'factfib', 'trap']) if (await p.$(`#f-type button[data-k="${t}"]`)) await p.click(`#f-type button[data-k="${t}"]`);
    let guard = 0; while (!(await p.$('#again')) && guard++ < 400) { if (await p.$('#show')) await p.click('#show'); await p.keyboard.press('3'); }
    if (!(await p.$('#again'))) fail(`${tag}: the round never finished`); else if (!(await p.$('#redo'))) fail(`${tag}: no "practice the ones she missed" button after missing cards`);
    // progress -> "Practice" a section: the quiz tab opens on exactly that section
    await p.click('#tab-prog'); const pb = await p.$('#p-prog button.prac'); if (!pb) fail(`${tag}: no Practice buttons in Progress`); else { const k = await pb.getAttribute('data-k'); const n = T.cards.filter(c => c.ch + '|' + c.sec === k).length; await pb.click(); if (await p.$eval('#p-quiz', e => e.hidden)) fail(`${tag}: Practice did not open the quiz tab`); if (n && !(await counter()).endsWith('of ' + n)) fail(`${tag}: Practice gave "${await counter()}", expected ${n} cards`); await openFilters(); await p.click(`#f-sec button[data-k="${k}"]`); }
    await p.click('#tab-say'); const np = await p.$$eval('#p-say .probe', e => e.length); if (np !== T.probes.length) fail(`${tag}: ${np} spoken questions, expected ${T.probes.length}`);
    const det = await p.$$('#p-say .probe details'); if (det.length) { await (await det[0].$('summary')).click(); if (!(await det[0].evaluate(d => d.open))) fail(`${tag}: "Listen for" did not open`); }
    // a missed pile must not survive Clear: mark one missed, keep only the missed pile, clear, and the deck must be empty
    await p.click('#tab-quiz'); await openFilters(); await p.click('#f-start'); await p.click('#show'); await p.click('.marks .missed'); await p.click('#f-missed');
    await p.click('#tab-prog'); await p.click('#clear'); await p.click('#clear'); if (!(await p.textContent('#p-prog')).includes('0 of ' + T.cards.length + ' cards tried')) fail(`${tag}: Clear did not clear`);
    await p.click('#tab-quiz'); if (!(await p.textContent('#done')).includes('Nothing in the missed pile') || !(await p.$eval('#card', e => e.hidden))) fail(`${tag}: after Clear the old missed card is still being asked`);
    // contrast of a selected button in dark mode (white on salmon was 2.6:1)
    const ratio = await p.evaluate(() => { const b = document.querySelector('#tab-quiz'), cs = getComputedStyle(b); const rgb = s => s.match(/[\d.]+/g).slice(0, 3).map(Number), lum = c => { const v = c.map(x => { x /= 255; return x <= .03928 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4); }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; }; document.querySelector('#tab-prog').click(); document.querySelector('#tab-quiz').click(); const a = lum(rgb(cs.color)) + .05, bg = lum(rgb(getComputedStyle(b).backgroundColor)) + .05; return Math.max(a, bg) / Math.min(a, bg); });
    if (ratio < 4.5) fail(`${tag}: a selected button has contrast ${ratio.toFixed(2)}:1 (needs 4.5:1)`);
    const c2 = await b.newContext({ viewport: { width: 1280, height: 900 } }); await c2.addInitScript(() => { Object.defineProperty(window, 'localStorage', { get() { throw new Error('blocked'); } }); }); const p2 = await c2.newPage(); const e2 = []; p2.on('pageerror', e => e2.push(String(e))); await p2.goto(url); await p2.click('#show'); await p2.click('.marks .got'); if (e2.length) fail(`${tag}: storage blocked caused errors: ${e2[0]}`); await c2.close();
    if (errs.length) fail(`${tag}: page errors ${errs.slice(0, 2)}`); console.log((failures ? '' : 'ok   ') + tag, JSON.stringify({ cards: T.cards.length, probes: T.probes.length }));
    await ctx.close();
  }
  await b.close(); console.log(failures ? `TEACHER PAGE FAILED: ${failures} problem(s)` : 'TEACHER PAGE PASSED'); process.exit(failures ? 1 : 0);
})();
