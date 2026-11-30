// usage: node study.js <chapter-dir>   Clicks through the study section. Answers come from the BOOK's key (work/chNN/keys.json),
// not from data.js, so a wrong answer in data.js is caught. Exits 1 on any failure.
const fs = require('fs'), path = require('path');
const { playwright, loadLesson } = require('./pw.js');
const chapterDir = path.resolve(process.argv[2]); const L = loadLesson(chapterDir);
const nn = path.basename(chapterDir).slice(0, 4); const keysPath = path.join(path.dirname(chapterDir), 'work', nn, 'keys.json');
let failures = 0; const fail = m => { failures++; console.log('FAIL ' + m); };
const K = fs.existsSync(keysPath) ? JSON.parse(fs.readFileSync(keysPath, 'utf8')) : null;
if (!K && ((L.tf && L.tf.items.length) || (L.mc && L.mc.items.length))) fail('work/' + nn + '/keys.json is missing (copy the official keys from the Teacher Guide)');
const url = 'file://' + path.join(chapterDir, process.env.PAGE || 'index.html');   // PAGE=regress.html tests a rebuild beside the stored page

/* ============ v2 standard: every question and game played right AND wrong; stars, badge, replay, restore ============ */
const asList = a => Array.isArray(a) ? a : [a];
function bank() {                                                       // normalized items with their OFFICIAL answer where the book has one
  const out = [];
  (L.mc && L.mc.mode === 'boss' ? L.mc.items : []).forEach((q, i) => { const id = q.id || 'mc-' + (i + 1); const off = (K && K.answers && K.answers[id] !== undefined) ? K.answers[id] : (K && K.mc && K.mc[String(i)]);
    out.push({ id, scope: '#quiz', multi: Array.isArray(q.a), n: q.o.length, right: asList(off !== undefined ? off : q.a), data: asList(q.a), official: off !== undefined, unit: q.src === 'Unit test' }); });
  (L.tf && L.tf.mode === 'fib' ? L.tf.items : []).forEach((t, i) => { const m = t[3] || {}, id = m.id || 'tf-' + (i + 1); const off = (K && K.answers && K.answers[id] !== undefined) ? K.answers[id] : (K && K.tf && !(K.answers) ? K.tf[i] : undefined);
    out.push({ id, scope: '#tf', multi: false, n: 2, right: [(off !== undefined ? off : t[1]) ? 0 : 1], data: [t[1] ? 0 : 1], official: off !== undefined, unit: false }); });
  (L.traps || []).forEach(tr => out.push({ id: tr.id, scope: '#traps', multi: false, n: tr.o.length, right: [tr.a], data: [tr.a], official: false, unit: false }));   // "Wait, is that true?" cards: core items, graded like quiz questions
  ((L.fill || {}).banks || []).forEach(bk => { const words = [...new Set(bk.items.flatMap(x => x.a).concat(bk.extra || []))];      // word-bank fill-ins: every blank is a core item; "options" are bank words
    bk.items.forEach(x => x.a.forEach((w, k) => { const id = x.a.length > 1 ? x.id + '-' + (k + 1) : x.id; const off = K && K.answers && K.answers[id];
      out.push({ id, scope: '#fill', fill: true, bank: bk.id, item: x.id, words, multi: false, n: words.length, right: [off !== undefined ? off : w], data: [w], official: off !== undefined, unit: false }); })); });
  return out;
}
const vw = (page, it) => it.fill ? page.$(`#fill button.blank[data-id="${it.id}"]`) : page.$(`${it.scope} .gm[data-id="${it.id}"]`);
const DONE = '#quiz .q.done, #tf .q.done, #traps .q.done, #fill button.blank.done';
async function fillAnswer(page, it, w) {                                 // tap the word in this blank's own word bank, then the blank (the way she does it)
  const bk = await page.$(`#fill .fbank[data-bank="${it.bank}"]`); const wb = await bk.$(`button.bankw[data-w="${w}"]`), bl = await bk.$(`button.blank[data-id="${it.id}"]`);
  if (!wb || !bl) return `(missing word "${w}" or blank ${it.id})`;
  await wb.click(); try { await bl.click({ timeout: 3000 }); } catch (e) { return '(blank could not be clicked: locked?)'; }
  return ((await (await page.$(`#fill li.fsent[data-item="${it.item}"] .fb`)).innerText()) || '').trim();
}
const fbOf = async v => ((await (await v.$('.fb')).innerText()) || '').trim();
const clickIdx = async (v, idxs) => { for (const j of idxs) await (await v.$(`button[data-i="${j}"]`)).click(); };
async function answer(page, it, idxs) { if (it.fill) return fillAnswer(page, it, idxs[0]); const v = await vw(page, it); await clickIdx(v, idxs); if (it.multi) { const c = await v.$('button.chk'); if (c && await c.isVisible()) await c.click(); } return fbOf(v); }
const wrongOne = it => it.fill ? it.words.find(w => !it.right.includes(w)) : [...Array(it.n).keys()].find(x => !it.right.includes(x));
const stars = async page => +(await page.getAttribute('#starcount', 'data-stars'));
const earned = async page => (await page.getAttribute('#badge', 'data-earned')) === 'true';
const showRounds = async page => { for (let r = 1; r < 40; r++) { const b = await page.$('#next-' + r); if (!b) break; if (await b.isVisible()) await b.click(); } };
async function runV2(page, fresh) {
  const items = bank(); const N = items.length, coreMax = N * 2; const need = Math.ceil(coreMax * 0.8); const hasBadge = !!L.badge;
  for (const it of items) {
    if (it.official && JSON.stringify([...it.right].sort()) !== JSON.stringify([...it.data].sort())) fail(`${it.id}: data.js answer ${JSON.stringify(it.data)} differs from the official key ${JSON.stringify(it.right)}`);
    if (it.unit && !it.official) fail(`${it.id} is labeled Unit test but keys.json has no official answer for it`);
  }
  // --- pass 1: everything right on the first try
  if (N) {
  await fresh(); await showRounds(page);
  for (const it of items) { const t = await answer(page, it, it.right); if (!/^Correct/.test(t)) fail(`${it.id}: right answer ${JSON.stringify(it.right)} said: ${t.slice(0, 50)}`); if (/undefined/.test(t)) fail(`${it.id}: feedback contains "undefined"`); }
  if (hasBadge) {
    if (await stars(page) !== coreMax) fail(`perfect run: ${await stars(page)} stars, expected ${coreMax}`); if (!(await earned(page))) fail('perfect run did not earn the badge');
    await page.reload(); await showRounds(page);
    if (await stars(page) !== coreMax) fail(`after reload: ${await stars(page)} stars, expected ${coreMax} (progress not restored)`);
    const done = (await page.$$(DONE)).length; if (done !== N) fail(`after reload only ${done} of ${N} items show as answered`);
    await page.click('#reset'); await page.click('#reset');
    if (await stars(page) !== 0) fail('Start over did not clear the stars'); if ((await page.$$(DONE)).length) fail('Start over left answered items');
    await page.reload(); if (await stars(page) !== 0) fail('Start over did not clear stored progress');
  }
  // --- pass 2: wrong first, then right (retry), then replay for the missed
  await fresh(); await showRounds(page);
  for (const it of items) {
    if (!it.multi) { const t = await answer(page, it, [wrongOne(it)]); if (!/^Not quite/.test(t)) fail(`${it.id}: wrong answer said: ${t.slice(0, 50)}`); if ((await (await vw(page, it)).getAttribute('class')).includes('done')) fail(`${it.id}: a wrong answer locked the item`); }
    const t2 = await answer(page, it, it.right); if (!/^Correct/.test(t2)) fail(`${it.id}: retry with the right answer said: ${t2.slice(0, 50)}`);
  }
  if (hasBadge) {
    const multiN = items.filter(x => x.multi).length, missedN = N - multiN;           // choose-all items had no wrong first try in this pass, so they are mastered
    if (await stars(page) !== missedN + multiN * 2) fail(`retry run: ${await stars(page)} stars, expected ${missedN + multiN * 2}`); if (missedN * 1 + multiN * 2 >= need && await earned(page) === false) { /* fine */ } else if (await earned(page) && missedN + multiN * 2 < need) fail('badge earned with mostly retry stars');
    const rp = await page.$('#replay'); if (!rp) fail('no "Try the ones I missed" button after wrong answers');
    else { const label = await rp.innerText(); if (!label.includes('(' + missedN + ')')) fail(`replay button says "${label}", expected ${missedN} missed items`); const before = await stars(page); await rp.click(); await showRounds(page);
      if ((await page.$$(DONE)).length !== multiN) fail(`replay left ${(await page.$$(DONE)).length} items answered, expected only the ${multiN} mastered ones`); if (await stars(page) !== before) fail('replay changed the stars before answering');
      for (const it of items.filter(x => !x.multi)) await answer(page, it, it.right);
      if (await stars(page) !== coreMax) fail(`after replay: ${await stars(page)} stars, expected ${coreMax}`); if (!(await earned(page))) fail('badge not earned after mastering the replay'); }
  }
  // --- pass 3: multi-select partial / extra, and double submit
  for (const it of items.filter(x => x.multi)) {
    await fresh(); await showRounds(page); let t = await answer(page, it, [it.right[0]]); if (!/^Not quite/.test(t)) fail(`${it.id}: a PARTIAL multi-answer said: ${t.slice(0, 50)}`);
    await page.reload(); await showRounds(page); const extra = wrongOne(it); t = await answer(page, it, [...it.right, extra]); if (!/^Not quite/.test(t)) fail(`${it.id}: an answer with an EXTRA wrong option said: ${t.slice(0, 50)}`);
  }
  await fresh(); await showRounds(page); const first = items.find(x => !x.fill); const v0 = await vw(page, first);
  await clickIdx(v0, first.right); if (first.multi) await (await v0.$('button.chk')).click();
  // a second submission must be ignored: call the handlers directly (a disabled button cannot be clicked, but the guard must hold anyway)
  await v0.$eval(`button[data-i="${first.right[0]}"]`, b => b.onclick && b.onclick()); await v0.$eval(`button[data-i="${wrongOne(first)}"]`, b => b.onclick && b.onclick()); if (first.multi) await v0.$eval('button.chk', b => b.onclick && b.onclick());
  if (hasBadge && await stars(page) !== 2) fail(`double submit: ${await stars(page)} stars, expected 2`); if (!/^Correct/.test(await fbOf(v0))) fail('a second submission changed the feedback');
  // --- pass 4: a checkpoint answer syncs to the bank view of the same item
  const mcI = (L.mc && L.mc.mode === 'boss' && L.mc.items) || [], tfI = (L.tf && L.tf.mode === 'fib' && L.tf.items) || [];
  const cpItem = items.find(x => (mcI.find(q => q.id === x.id) || {}).sec || ((tfI.find((t, i) => ((t[3] || {}).id || 'tf-' + (i + 1)) === x.id) || [])[3] || {}).sec);
  if (cpItem) { await fresh(); const cv = await page.$(`.box.cp .gm[data-id="${cpItem.id}"]`); if (!cv) fail(`${cpItem.id} has a section but no checkpoint view`); else { await clickIdx(cv, cpItem.right); if (cpItem.multi) await (await cv.$('button.chk')).click(); await showRounds(page);
    const bv = await vw(page, cpItem); if (!(await bv.getAttribute('class')).includes('done')) fail(`${cpItem.id}: answering the checkpoint did not mark the ${cpItem.scope} view as answered`); } }
  }                                                    // (end of the passes that need a question bank)
  // --- pass 5: games
  await fresh();
  if (L.order && L.order.steps && L.order.steps.length >= 3) {
    const g = await page.$('#games .gm[data-id="order-1"]'); const n = L.order.steps.length;
    for (let i = n - 1; i >= 0; i--) await (await g.$(`button[data-step="${i}"]`)).click();            // reverse order: wrong
    let t = await fbOf(g); if (!/^Not quite/.test(t)) fail(`order game: reversed order said: ${t.slice(0, 50)}`);
    for (let i = 0; i < n; i++) await (await g.$(`button[data-step="${i}"]`)).click(); t = await fbOf(g); if (!/Correct order/.test(t)) fail(`order game: the right order said: ${t.slice(0, 50)}`);
  }
  for (const [gid, cnt] of [['match-words', L.matchWords === true ? (L.cards || []).length : 0], ['match-cause', (L.cause || []).length >= 3 ? L.cause.length : 0]]) {
    if (!cnt) continue; await fresh(); const g = await page.$(`#games .gm[data-id="${gid}"]`);
    await (await g.$('button[data-l="0"]')).click(); await (await g.$('button[data-r="1"]')).click(); let t = await fbOf(g); if (!/Not a match/.test(t)) fail(`${gid}: a wrong pair said: ${t.slice(0, 50)}`);
    for (let i = 0; i < cnt; i++) { await (await g.$(`button[data-l="${i}"]`)).click(); await (await g.$(`button[data-r="${i}"]`)).click(); }
    t = await fbOf(g); if (!/All matched/.test(t)) fail(`${gid}: all correct pairs said: ${t.slice(0, 50)}`);
  }
  const gameItems = [];
  if (L.comicSays) for (const x of L.comicSays.panels) { const [n, k] = Array.isArray(x) ? x : [x, 0]; gameItems.push({ id: `says-${n}-${k + 1}`, scope: '#games', multi: false, n: 2, right: [0] }); }
  (L.bookQuotes || []).forEach(b => gameItems.push({ id: b.id, scope: '#games', multi: false, n: b.options.length, right: [b.options.indexOf(b.who)] }));
  ((L.matchSound || {}).items || []).forEach(m => gameItems.push({ id: m.id, scope: '#games', multi: false, n: m.o.length, right: [m.a] }));
  await fresh(); for (const it of gameItems) { const v = await vw(page, it); if (!v) { fail(`game item ${it.id} not found`); continue; } const nOpt = (await v.$$('button[data-i]')).length; it.n = nOpt;
    let t = await answer(page, it, [wrongOne(it)]); if (!/^Not quite/.test(t)) fail(`${it.id}: wrong answer said: ${t.slice(0, 50)}`); t = await answer(page, it, it.right); if (!/^Correct/.test(t)) fail(`${it.id}: right answer said: ${t.slice(0, 50)}`); }
  // --- pass 6: star math with a mix (half first-try, a quarter retried, rest skipped) plus every game; bonus can help but never exceed the core maximum
  if (N && hasBadge) {
    await fresh(); await showRounds(page); let core = 0;
    for (let i = 0; i < N; i++) { const it = items[i]; if (i % 4 === 0) continue; if (i % 4 === 1 && !it.multi) { await answer(page, it, [wrongOne(it)]); await answer(page, it, it.right); core += 1; } else { await answer(page, it, it.right); core += 2; } }
    if (await stars(page) !== core) fail(`mixed run: ${await stars(page)} stars, expected ${core}`);
    for (const it of gameItems) await answer(page, it, it.right);
    const bonus = gameItems.length * 2; const exp = Math.min(coreMax, core + bonus); if (await stars(page) !== exp) fail(`mixed run + games: ${await stars(page)} stars, expected ${exp}`);
    if ((await earned(page)) !== (exp >= need)) fail(`badge state wrong at ${exp} stars (needs ${need})`);
  }
  // --- pass 7: storage that throws must not break the page
  if (N) {
  const ctx2 = await page.context().browser().newContext({ viewport: { width: 1280, height: 900 } }); await ctx2.addInitScript(() => { Object.defineProperty(window, 'localStorage', { get() { throw new Error('storage blocked'); } }); });
  const p2 = await ctx2.newPage(); const errs = []; p2.on('pageerror', e => errs.push(String(e))); await p2.goto(url); await showRounds(p2);
  const t3 = await answer(p2, items[0], items[0].right); if (!/^Correct/.test(t3)) fail(`with storage blocked, the first answer said: ${t3.slice(0, 50)}`); if (errs.length) fail(`storage blocked caused page errors: ${errs[0]}`); await ctx2.close(); }
  // --- pass 8: deep questions
  if ((L.deep || []).length) {
    await fresh(); const ds = await page.$$('#deep .deep'); if (ds.length !== L.deep.length) fail(`${ds.length} deep questions, expected ${L.deep.length}`);
    for (let i = 0; i < ds.length; i++) { const d = L.deep[i]; await (await ds[i].$('button.strong')).click(); const lis = await ds[i].$$('.strongbox li'); if (lis.length !== d.look.length) fail(`deep ${d.id}: ${lis.length} checklist points shown, expected ${d.look.length}`); if (await (await ds[i].$('.strongbox')).isHidden()) fail(`deep ${d.id}: checklist did not open`);
      await (await ds[i].$('button.starter')).click(); const v = await (await ds[i].$('textarea')).inputValue(); if (v !== (d.starter || '')) fail(`deep ${d.id}: "Use the starter" put "${v.slice(0, 30)}" in the box`); }
    if (hasBadge) { await page.reload(); const v2 = await (await (await page.$$('#deep .deep'))[0].$('textarea')).inputValue(); if (v2 !== L.deep[0].starter) fail('deep answer text was not restored after reload'); }
  }

  // --- pass 9: the badge threshold exactly: one star below does not earn it, the threshold star does
  if (N && hasBadge) {
    await fresh(); await showRounds(page); const t = need - 1; let used = 0; const firstTry = Math.floor(t / 2);
    for (let i = 0; i < firstTry; i++) await answer(page, items[used++], items[i].right);
    const retry = async () => { while (items[used].multi) used++; const it = items[used++]; await answer(page, it, [wrongOne(it)]); await answer(page, it, it.right); };
    if (t % 2) await retry();
    if (await stars(page) !== t) fail(`threshold test: ${await stars(page)} stars, expected ${t}`); if (await earned(page)) fail(`the badge was earned at ${t} stars, one below the threshold ${need}`);
    await retry(); if (await stars(page) !== need) fail(`threshold test: ${await stars(page)} stars, expected ${need}`); if (!(await earned(page))) fail(`the badge was NOT earned at exactly ${need} stars`);
  }
  // --- pass 10: a question answered wrong and left is offered for replay; later rounds and half-finished games survive a reload
  if (N && hasBadge) {
    await fresh(); await showRounds(page); const it0 = items.find(x => !x.multi); await answer(page, it0, [wrongOne(it0)]);
    const rp0 = await page.$('#replay'); if (!rp0 || !(await rp0.innerText()).includes('(1)')) fail('a question answered wrong and left was not offered in "Try the ones I missed"');
    const late = items.findIndex((x, i) => i >= 5 && !x.multi);
    if (late > 0) { await answer(page, items[late], [wrongOne(items[late])]); await page.reload(); const rnd = await page.$('#round-' + (Math.floor(late / 5) + 1)); if (!rnd || !(await rnd.isVisible())) fail(`after a reload, round ${Math.floor(late / 5) + 1} (where a question was answered) is hidden again`); }
    if (late > 0) { await fresh(); await showRounds(page); await answer(page, items[late], [wrongOne(items[late])]); await page.click('#replay'); await page.reload(); const rn = await page.$('#round-' + (Math.floor(late / 5) + 1));
      if (!rn || !(await rn.isVisible())) fail('after "Try the ones I missed" and a reload, the round with the reopened question is hidden'); const rp2 = await page.$('#replay'); if (!rp2 || !(await rp2.innerText()).includes('(1)')) fail('after "Try the ones I missed" and a reload, the unanswered reopened question is no longer offered for replay'); }
    if (L.matchWords === true && (L.cards || []).length >= 3) { await fresh(); let g = await page.$('#games .gm[data-id="match-words"]'); await (await g.$('button[data-l="0"]')).click(); await (await g.$('button[data-r="0"]')).click(); await page.reload(); g = await page.$('#games .gm[data-id="match-words"]'); if (!(await (await g.$('button[data-l="0"]')).getAttribute('class')).includes('ok')) fail('a matched pair was lost on reload'); }
    if (L.order && L.order.steps.length >= 3) { await fresh(); let g = await page.$('#games .gm[data-id="order-1"]'); await (await g.$('button[data-step="0"]')).click(); await (await g.$('button[data-step="1"]')).click(); await page.reload(); g = await page.$('#games .gm[data-id="order-1"]'); if ((await g.$$('ol.slots li')).length !== 2) fail('half-finished order game progress was lost on reload'); }
  }
  // --- pass 11: the real bonus games (order, word match, cause and effect) add stars, and the total never passes the core maximum
  if (N && hasBadge) {
    const games = []; if (L.order && L.order.steps.length >= 3) games.push('order'); if (L.matchWords === true && (L.cards || []).length >= 3) games.push('words'); if (L.cause && L.cause.length >= 3) games.push('cause');
    if (games.length) {
      await fresh(); await showRounds(page); const half = Math.floor(N / 2); let core = 0; for (let i = 0; i < half; i++) { await answer(page, items[i], items[i].right); core += 2; }
      for (const gm of games) { if (gm === 'order') { const g = await page.$('#games .gm[data-id="order-1"]'); for (let i = 0; i < L.order.steps.length; i++) await (await g.$(`button[data-step="${i}"]`)).click(); }
        else { const id = gm === 'words' ? 'match-words' : 'match-cause', cnt = gm === 'words' ? L.cards.length : L.cause.length; const g = await page.$(`#games .gm[data-id="${id}"]`); for (let i = 0; i < cnt; i++) { await (await g.$(`button[data-l="${i}"]`)).click(); await (await g.$(`button[data-r="${i}"]`)).click(); } } }
      const exp = Math.min(coreMax, core + 2 * games.length); if (await stars(page) !== exp) fail(`bonus games: ${games.length} games after ${half} core answers gave ${await stars(page)} stars, expected ${exp}`);
      for (let i = half; i < N; i++) await answer(page, items[i], items[i].right); if (await stars(page) !== coreMax) fail(`bonus games: with every question and every game done the total is ${await stars(page)}, expected the core maximum ${coreMax}`);
    }
  }
  console.log(`v2 study checks: ${N} questions (${items.filter(x => x.multi).length} choose-all), ${gameItems.length} game questions, ${(L.deep || []).length} deep, badge ${hasBadge ? 'tested' : 'n/a'}`);
}


/* ============ science extras: try-it notes, the lab (numbers, not just "something moved"), the quick path ============ */
async function runScience(page, fresh) {
  await fresh();
  for (const t of (L.tryIt || [])) {
    const box = await page.$('#try-' + t.id); if (!box) { fail(`try-it ${t.id} not found`); continue; }
    const look = await box.$('.tlook'); if (!(await look.isHidden())) fail(`${t.id}: the answer is shown before the child asks`);
    await (await box.$('button.tcheck')).click(); if (await look.isHidden()) fail(`${t.id}: "Check with the book" did not open`);
    const txt = await look.innerText(); if (!txt.includes('p. ' + t.pg)) fail(`${t.id}: the book quote does not cite p. ${t.pg}`);
    await (await box.$('textarea')).fill('my notes ' + t.id);
  }
  if ((L.tryIt || []).length && L.badge) {
    await page.reload(); for (const t of L.tryIt) { const v = await (await page.$('#try-' + t.id + ' textarea')).inputValue(); if (v !== 'my notes ' + t.id) fail(`${t.id}: the child's notes were not restored after a reload`); }
    await page.click('#reset'); await page.click('#reset');
    for (const t of L.tryIt) { const v = await (await page.$('#try-' + t.id + ' textarea')).inputValue(); if (v !== '') fail(`${t.id}: Start over left the notes in place`); }
  }
  if (L.lab && (L.lab.type || 'water') === 'water') {
    await fresh(); const labErr = []; page.on('pageerror', e => labErr.push(String(e)));
    const g = a => page.$eval('#lab svg.labsvg', (s, a) => +s.getAttribute(a), a), says = () => page.$eval('#lab-say', e => e.getAttribute('data-says') || '');
    const slide = (id, v) => page.$eval('#' + id, (el, v) => { el.value = v; el.dispatchEvent(new Event('input')); }, v);
    // the drawn path itself must have the height and the number of crests the lab says (not just self-reported attributes)
    const geo = () => page.$eval('#lab svg.labsvg path.wline', p => { const ys = p.getAttribute('d').match(/[ML]([-\d.]+),([-\d.]+)/g).map(s => +s.slice(1).split(',')[1]); const xs = p.getAttribute('d').match(/[ML]([-\d.]+),([-\d.]+)/g).map(s => +s.slice(1).split(',')[0]); const cx = []; for (let i = 1; i < ys.length - 1; i++) if (ys[i] < ys[i - 1] && ys[i] <= ys[i + 1]) cx.push(xs[i]); const gaps = cx.slice(1).map((v, i) => v - cx[i]); return { pp: Math.max(...ys) - Math.min(...ys), crests: cx.length, gap: gaps.length ? gaps.reduce((a, b) => a + b, 0) / gaps.length : null }; });
    for (const [h, wl] of [[20, 15], [90, 90], [55, 40]]) { await slide('lab-h', h); await slide('lab-wl', wl); const gm = await geo(), lh = await g('data-height'), lw = await g('data-wavelength'), xc = Math.floor((800 - 110) / lw) + Math.floor(110 / lw) + 1;
      if (Math.abs(gm.pp - lh) > 3) fail(`lab: the drawn wave is ${gm.pp.toFixed(1)} tall but the lab says ${lh} (height ${h}, wavelength ${wl})`); if (Math.abs(gm.crests - xc) > 1) fail(`lab: the drawn wave has ${gm.crests} crests, expected about ${xc} for a ${lw} px wavelength`);
      if (gm.gap !== null && Math.abs(gm.gap - lw) > lw * 0.05) fail(`lab: the drawn crests are ${gm.gap.toFixed(0)} px apart but the lab says the wavelength is ${lw} px (wavelength ${wl})`); }
    await slide('lab-h', 20); const hLow = await g('data-height'); await slide('lab-h', 90); const hHigh = await g('data-height');
    if (!(hHigh > hLow * 1.5)) fail(`lab: the height slider barely changes the wave (${hLow} -> ${hHigh})`);
    await slide('lab-wl', 15); const lShort = await g('data-wavelength'), cShort = await g('data-crests'); await slide('lab-wl', 90); const lLong = await g('data-wavelength'), cLong = await g('data-crests');
    if (!(lLong > lShort * 2)) fail(`lab: the wavelength slider barely changes the wave (${lShort} -> ${lLong})`); if (!(cShort > cLong)) fail(`lab: a shorter wavelength should show more crests (${cShort} vs ${cLong})`);
    await slide('lab-h', 90); await slide('lab-wl', 15); let sy = await says(); if (!sy.includes('tall-short')) fail(`lab: tall + short wavelength said "${sy}", expected tall-short`);
    await slide('lab-h', 15); await slide('lab-wl', 50); sy = await says(); if (!sy.includes('height-low')) fail(`lab: a low wave said "${sy}", expected height-low`);
    await slide('lab-h', 90); await slide('lab-wl', 90); sy = await says(); if (!sy.includes('height-high') || !sy.includes('wl-long')) fail(`lab: a tall long wave said "${sy}"`);
    const isVisible = sel => page.$eval(sel, e => e.getClientRects().length > 0);
    if (await isVisible('#lab-v-row') || await isVisible('#lab-counter')) fail('lab: the speed slider and crest counter are visible in "Look at the parts" (they belong to "Watch it move")');
    // the speed rule: only valid when the wavelength is held fixed, so the control must be locked while counting
    await page.click('#lab button[data-mode="move"]'); if (!(await isVisible('#lab-v-row')) || !(await isVisible('#lab-counter'))) fail('lab: the speed slider or crest counter is NOT visible in "Watch it move"'); if (!(await page.$eval('#lab-wl', e => e.disabled))) fail('lab: the wavelength slider is not locked in "Watch it move"');
    await page.evaluate(() => LAB.set({ wl: 0 })); const speedFor = px => (px - 30) / 210 * 100;
    const run = async px => { await page.evaluate(v => LAB.set({ v }), speedFor(px)); return page.evaluate(() => LAB.simulate(10)); };
    const lamPx = await g('data-wavelength'), c1 = await run(100), c2 = await run(200), c3 = await run(60);
    // whole crests are counted, so each count is within one crest of speed x 10 s / wavelength (a fixed wavelength is what makes crests-per-time mean speed)
    for (const [px, c] of [[100, c1], [200, c2], [60, c3]]) if (Math.abs(c - px * 10 / lamPx) >= 1) fail(`lab: at ${px} px/s with a ${lamPx} px wavelength the post should count about ${(px * 10 / lamPx).toFixed(1)} crests in 10 s, not ${c}`);
    if (!(c2 > c1 * 1.6)) fail(`lab: doubling the speed should about double the crests counted (${c1} then ${c2})`);
    if (!(c3 < c1)) fail(`lab: a slower wave should count fewer crests (${c3} at 60 vs ${c1} at 100)`);
    const shownCount = await page.$eval('#lab-count', e => +e.textContent); if (shownCount !== c3) fail(`lab: the counter shows ${shownCount}, the simulation counted ${c3}`);
    // the real frame loop: press Start and the wave must move and the clock must run (a stubbed-out frame() would pass every number above)
    await page.evaluate(() => LAB.set({ v: 60 })); await page.click('#lab-start'); const d1 = await page.$eval('#lab svg.labsvg path.wline', p => p.getAttribute('d')); await page.waitForTimeout(1400);
    const d2 = await page.$eval('#lab svg.labsvg path.wline', p => p.getAttribute('d')), tl = await page.$eval('#lab-time', e => e.textContent);
    if (d1 === d2) fail('lab: after pressing Start the wave did not move (the animation loop is not running)'); const left = +(tl.match(/^(\d+) s left$/) || [])[1]; if (!(left >= 7 && left <= 9)) fail(`lab: 1.4 s after Start the clock says "${tl}", expected about 9 s left`);
    // crests that pass AFTER the ten seconds are over must not be counted, even when one frame straddles the cutoff
    const edge = await page.evaluate(() => { LAB.set({ wl: 0, v: 100, u: 0.94 }); const st = LAB.state; st.counting = true; st.left = 0.01; st.count = 0; st.fin = false; const c = LAB.advance(0.1); return { c, count: st.count, fin: st.fin, counting: st.counting }; });
    if (edge.c !== 0 || edge.count !== 0 || !edge.fin || edge.counting) fail(`lab: a frame that straddles the end of the ten seconds counted ${edge.c} crest(s) after the cutoff (${JSON.stringify(edge)})`);
    // a count of zero is a real result and must still say it is done
    await page.evaluate(() => { LAB.set({ wl: 100, v: 0, u: 0.1 }); LAB.simulate(10); }); const z = await page.$eval('#lab-time', e => e.textContent); if (!/^Done: 0 crests in 10 seconds$/.test(z)) fail(`lab: a count of zero crests said "${z}", expected "Done: 0 crests in 10 seconds"`);
    await page.evaluate(() => { LAB.set({ wl: 0, v: 90 }); LAB.simulate(7.3); });   // the crest markers must stay on the screen however long the wave has been running
    const dots = await page.$$eval('#lab svg.labsvg circle', cs => cs.map(c => +c.getAttribute('cx'))); const lamShow = await g('data-wavelength'), want = Math.floor(800 / lamShow); if (dots.length < want) fail(`lab: after the wave has run a while only ${dots.length} crest markers are drawn, expected about ${want}`);
    sy = await says(); if (!sy.includes('speed-fast')) fail(`lab: a fast wave said "${sy}"`);
    await page.evaluate(() => LAB.set({ v: 5 })); sy = await says(); if (!sy.includes('speed-slow')) fail(`lab: a slow wave said "${sy}"`);
    await page.click('#lab button[data-mode="look"]'); if (await isVisible('#lab-v-row') || await isVisible('#lab-counter')) fail('lab: the speed slider or counter stayed visible after leaving "Watch it move"'); if (await page.$eval('#lab-wl', e => e.disabled)) fail('lab: the wavelength slider stayed locked after leaving "Watch it move"');
    if (!(await page.$eval('#lab svg.labsvg', s => s.textContent.includes('crest') && s.textContent.includes('trough') && s.textContent.includes('wavelength') && s.textContent.includes('wave height')))) fail('lab: the labeled view is missing a label (crest, trough, wavelength, wave height)');
    if (labErr.length) fail('lab: page errors ' + labErr[0]);
  }
  if (L.lab && L.lab.type === 'sound') {       // the sound lab: nothing plays before a tap; what plays is exactly what is drawn; capped, single voice, stops by itself
    await page.addInitScript(() => { const A = window.AudioContext || window.webkitAudioContext; if (!A || window.__snd) return; window.__snd = { ctx: 0 };
      const W = function (...a) { window.__snd.ctx++; return new A(...a); }; W.prototype = A.prototype; window.AudioContext = W; window.webkitAudioContext = W;
      window.__snd.osc = 0; const OP = window.OscillatorNode && OscillatorNode.prototype; if (OP) { const c0 = OP.connect, d0 = OP.disconnect, s0 = OP.stop;
        OP.connect = function (...a) { if (!this.__on) { this.__on = true; window.__snd.osc++; } return c0.apply(this, a); };
        const off = n => { if (n.__on) { n.__on = false; window.__snd.osc--; } }; OP.disconnect = function (...a) { off(this); return d0.apply(this, a); };
        OP.stop = function (...a) { if (!a.length || !a[0] || a[0] <= this.context.currentTime) off(this); else { const n = this, t = (a[0] - this.context.currentTime) * 1000; setTimeout(() => off(n), t); } return s0.apply(this, a); }; } });
    await fresh(); const sErr = []; page.on('pageerror', e => sErr.push(String(e)));
    const sl = (id, v) => page.$eval('#' + id, (el, v) => { el.value = v; el.dispatchEvent(new Event('input')); }, v);
    const info = () => page.evaluate(() => SND.info()), sAttr = a => page.$eval('#lab svg.labsvg', (s, a) => +s.getAttribute(a), a), says = () => page.$eval('#lab-say', e => e.getAttribute('data-says') || '');
    const geo = () => page.$eval('#lab svg.labsvg path.sndline', p => { const pts = p.getAttribute('d').match(/[ML]([-\d.]+),([-\d.]+)/g).map(s => s.slice(1).split(',').map(Number)); const ys = pts.map(q => q[1]); let c = 0; for (let i = 1; i < ys.length - 1; i++) if (ys[i] < ys[i - 1] && ys[i] <= ys[i + 1]) c++; return { crests: c, pp: Math.max(...ys) - Math.min(...ys) }; });
    await sl('snd-vol', 80); await sl('snd-pitch', 80);
    if ((await page.evaluate(() => window.__snd ? window.__snd.ctx : -1)) !== 0) fail('sound lab: an AudioContext was created before any tap');
    if ((await info()).playing) fail('sound lab: sound is playing before any tap');
    for (const [v, p] of [[10, 0], [90, 100], [50, 50], [100, 20]]) { await sl('snd-vol', v); await sl('snd-pitch', p); const g = await geo(), n = await sAttr('data-crests'), h = await sAttr('data-height'), f = await sAttr('data-freq');
      if (g.crests !== n) fail(`sound lab: the drawn wave line has ${g.crests} crests but the lab says ${n} (pitch ${p})`); if (Math.abs(g.pp - h) > 3) fail(`sound lab: the drawn wave line is ${g.pp.toFixed(1)} tall but the lab says ${h} (volume ${v})`); if (f !== n * 100) fail(`sound lab: ${n} crests should play ${n * 100} Hz, not ${f}`); }
    await sl('snd-pitch', 0); const nLo = await sAttr('data-crests'); await sl('snd-pitch', 100); const nHi = await sAttr('data-crests'); if (!(nHi > nLo + 3)) fail(`sound lab: the pitch slider barely changes the crests (${nLo} -> ${nHi})`);
    await sl('snd-vol', 0); const hLo = await sAttr('data-height'); await sl('snd-vol', 100); const hHi = await sAttr('data-height'); if (!(hHi > hLo * 3)) fail(`sound lab: the loudness slider barely changes the height (${hLo} -> ${hHi})`);
    await sl('snd-vol', 90); await sl('snd-pitch', 50); let sy = await says(); if (!sy.includes('loud')) fail(`sound lab: a loud setting said "${sy}"`);
    await sl('snd-vol', 10); sy = await says(); if (!sy.includes('quiet')) fail(`sound lab: a quiet setting said "${sy}"`);
    await sl('snd-pitch', 100); sy = await says(); if (!sy.includes('pitch-high')) fail(`sound lab: a high pitch said "${sy}"`);
    await sl('snd-pitch', 0); sy = await says(); if (!sy.includes('pitch-low')) fail(`sound lab: a low pitch said "${sy}"`);
    await fresh(); const g0 = await sAttr('data-gain'); if (!(g0 <= 0.06)) fail(`sound lab: it should start quiet, but the starting gain is ${g0}`);
    await page.click('#snd-play'); let i1 = await info();
    if (!i1.playing) fail('sound lab: Play did not start a sound'); if ((await page.evaluate(() => window.__snd.ctx)) !== 1) fail('sound lab: Play should create exactly one AudioContext');
    if (i1.freq !== await sAttr('data-freq') || Math.abs(i1.gain - await sAttr('data-gain')) > 1e-6) fail(`sound lab: it plays ${i1.freq} Hz at gain ${i1.gain}, but the wave line shows ${await sAttr('data-freq')} Hz at ${await sAttr('data-gain')}`);
    await sl('snd-pitch', 100); await sl('snd-vol', 100); i1 = await info();
    if (i1.freq !== 800 || Math.abs(i1.gain - 0.15) > 1e-6) fail(`sound lab: while playing, moving the sliders should change the sound to 800 Hz at the 0.15 cap (got ${i1.freq} Hz, ${i1.gain})`);
    if (i1.gain > (await page.evaluate(() => SND.MAXG))) fail('sound lab: the gain is above the cap');
    await page.click('#snd-play'); await page.click('#snd-play'); if ((await info()).made !== 1) fail(`sound lab: repeated taps made ${(await info()).made} voices; they must not stack`);
    await page.click('#snd-stop'); if ((await info()).playing) fail('sound lab: Stop did not stop the sound');
    await page.click('#snd-play'); await page.click('#snd-stop'); await page.click('#snd-play'); const liveOsc = await page.evaluate(() => window.__snd.osc); if (liveOsc !== 1) fail(`sound lab: after Play, Stop, Play there are ${liveOsc} oscillators still sounding; there must be exactly one`); await page.click('#snd-stop');
    await page.click('#snd-play'); await page.waitForTimeout(3000); if ((await info()).playing) fail('sound lab: the sound did not stop by itself after a few seconds');
    await page.click('#snd-play'); await page.evaluate(() => { Object.defineProperty(document, 'hidden', { value: true, configurable: true }); document.dispatchEvent(new Event('visibilitychange')); });
    if ((await info()).playing) fail('sound lab: the sound kept playing after the page was hidden');
    if (sErr.length) fail('sound lab: page errors ' + sErr[0]);
  }
  if (L.lab && L.lab.type === 'light') {       // the light lab: material sets how much light passes and how dark/sharp the shadow is; brightness sets the wave's height
    await fresh(); const lErr = []; page.on('pageerror', e => lErr.push(String(e)));
    const A = a => page.$eval('#lab svg.labsvg', (s, a) => s.getAttribute(a), a), says = () => page.$eval('#lab-say', e => e.getAttribute('data-says') || '');
    const vis = async () => page.$eval('#lab svg.labsvg', s => { const op = e => { if (!e || !e.getClientRects().length) return 0; const cs = getComputedStyle(e); if (cs.fill === 'none' || cs.visibility === 'hidden' || cs.display === 'none') return 0; return (+cs.fillOpacity) * (+cs.opacity); };
      const beams = [...s.querySelectorAll('path.ltbeam')]; const sh = s.querySelector('rect.ltshadow'); return { beams: beams.length, before: op(beams[0]), after: op(beams[1]), shadow: op(sh), blur: !!(sh && sh.getAttribute('filter') && +s.querySelector('feGaussianBlur').getAttribute('stdDeviation') > 0) }; });
    const r = {};
    for (const m of ['transparent', 'translucent', 'opaque']) { await page.click(`#lab .modes button[data-m="${m}"]`); r[m] = { pass: +(await A('data-pass')), shade: +(await A('data-shadow')), v: await vis(), says: await says(), pressed: await page.getAttribute(`#lab .modes button[data-m="${m}"]`, 'aria-pressed') };
      if (!r[m].says.split(',').includes(m)) fail(`light lab: choosing ${m} said "${r[m].says}"`); if (r[m].pressed !== 'true') fail(`light lab: the ${m} button does not show it is chosen`); }
    if (!(r.transparent.pass === 1 && r.translucent.pass > 0 && r.translucent.pass < 1 && r.opaque.pass === 0)) fail(`light lab: light passing should be all / some / none, got ${r.transparent.pass} / ${r.translucent.pass} / ${r.opaque.pass}`);
    if (!(r.transparent.shade === 0 && r.translucent.shade > 0 && r.opaque.shade > r.translucent.shade)) fail(`light lab: shadows should be none < slight < sharper, got ${r.transparent.shade} / ${r.translucent.shade} / ${r.opaque.shade}`);
    if (r.opaque.v.after !== 0 || Math.abs(r.transparent.v.after - r.transparent.v.before) > 1e-6 || !(r.translucent.v.after > 0 && r.translucent.v.after < r.translucent.v.before)) fail(`light lab: the DRAWN light after the material should be all / some / none of the light before it (${JSON.stringify([r.transparent.v, r.translucent.v, r.opaque.v])})`);
    if (r.transparent.v.shadow !== 0 || !(r.translucent.v.shadow > 0) || !(r.opaque.v.shadow > r.translucent.v.shadow)) fail(`light lab: the DRAWN shadow should be none < slight < darker (${r.transparent.v.shadow} / ${r.translucent.v.shadow} / ${r.opaque.v.shadow})`);
    if (!r.translucent.v.blur || r.opaque.v.blur) fail('light lab: the translucent shadow should be soft and the opaque shadow sharp');
    const geo = () => page.$eval('#lab svg.labsvg path.ltwave', p => { const ys = p.getAttribute('d').match(/[ML]([-\d.]+),([-\d.]+)/g).map(s => +s.slice(1).split(',')[1]); return (Math.max(...ys) - Math.min(...ys)) / 2; });
    const slide = v => page.$eval('#lt-bright', (el, v) => { el.value = v; el.dispatchEvent(new Event('input')); }, v);
    await page.click('#lab .modes button[data-m="transparent"]'); await slide(10); const aLo = await geo(), bLo = (await vis()).before; let sy = await says(); if (!sy.includes('dim')) fail(`light lab: low brightness said "${sy}"`);
    await slide(95); const aHi = await geo(), bHi = (await vis()).before; sy = await says(); if (!sy.includes('bright')) fail(`light lab: high brightness said "${sy}"`);
    if (!(aHi > aLo * 2)) fail(`light lab: brighter light should have a taller wave (amplitude ${aLo.toFixed(1)} -> ${aHi.toFixed(1)})`); if (!(bHi > bLo)) fail('light lab: brighter light should make a brighter beam');
    if (Math.abs(aHi - +(await A('data-amp'))) > 2) fail(`light lab: the drawn wave is ${aHi.toFixed(1)} tall but the lab says ${await A('data-amp')}`);
    if (lErr.length) fail('light lab: page errors ' + lErr[0]);
  }
  if (L.matchSound && (L.matchSound.items || []).length) {      // each mystery button plays its OWN sound; the right answer is the wave line of that sound
    await fresh(); const ms = L.matchSound.items; const btns = await page.$$('#games .sndq .sndplay'); if (btns.length !== ms.length) fail(`match the sound: ${btns.length} play buttons for ${ms.length} items`);
    for (let i = 0; i < Math.min(btns.length, ms.length); i++) { await btns[i].click(); const r = await page.evaluate(() => SND.info()), m = ms[i], want = 0.01 + m.sound.vol / 100 * (0.15 - 0.01);
      if (r.freq !== m.sound.n * 100 || Math.abs(r.gain - want) > 1e-6) fail(`match the sound ${m.id}: plays ${r.freq} Hz at ${r.gain}, expected ${m.sound.n * 100} Hz at ${want.toFixed(4)}`);
      const svgs = await page.$$eval(`#games .gm[data-id="${m.id}"] button[data-i] svg path.sndline`, ps => ps.length); if (svgs !== m.o.length) fail(`match the sound ${m.id}: ${svgs} wave lines drawn for ${m.o.length} options`); }
    if (btns.length && await page.$('#snd-vol')) { await btns[0].click(); const before = await page.evaluate(() => SND.info()); await page.$eval('#snd-pitch', el => { el.value = 0; el.dispatchEvent(new Event('input')); }); const after = await page.evaluate(() => SND.info());
      if (after.freq !== before.freq || after.gain !== before.gain) fail(`match the sound: moving the lab slider changed the mystery tone (${before.freq} Hz -> ${after.freq} Hz)`); }
    await page.evaluate(() => SND.stop());
  }
  const NC = L.panels.filter(p => p.core).length;
  if (NC) {
    await fresh(); const vis = async () => (await page.$$eval('section.panel', es => es.filter(e => e.getClientRects().length).length));
    const all = L.panels.length + (L.bq ? 1 : 0); if (await vis() !== all) fail(`quick path: ${await vis()} panels shown by default, expected all ${all}`);
    await page.click('#quickbtn'); const q = NC + (L.bq ? 1 : 0); if (await vis() !== q) fail(`quick path: ${await vis()} panels shown, expected ${q}`);
    if ((await page.getAttribute('#quickbtn', 'aria-pressed')) !== 'true') fail('quick path: the button does not say it is on');
    await page.reload(); if (await vis() !== q) fail('quick path: the choice was not restored after a reload');
    const hidden = L.panels.filter(p => !p.core).slice(0, 2).map(p => p.n);          // a link to a panel the quick path hides (Big Question board, grown-up page) must land on it
    await page.evaluate(n => { location.hash = '#p' + n; }, hidden[0]); await page.waitForTimeout(150); if (!(await page.$eval('#p' + hidden[0], e => e.getClientRects().length > 0))) fail(`quick path: clicking a link to hidden panel ${hidden[0]} left it hidden`);
    await page.goto(url + '#p' + hidden[1]); await page.waitForTimeout(250); if (!(await page.$eval('#p' + hidden[1], e => e.getClientRects().length > 0))) fail(`quick path: opening the page at #p${hidden[1]} left that panel hidden`);
    await page.goto(url); await page.click('#quickbtn'); await page.click('#quickbtn'); await page.evaluate(n => { location.hash = '#p' + n; }, hidden[0]); await page.waitForTimeout(150);   // peeked once, then switch the quick path off and on again: the exception must be gone
    await page.click('#quickbtn'); await page.click('#quickbtn'); if (await vis() !== q) fail(`quick path: after turning it off and on again ${await vis()} panels show, expected ${q} (a temporary reveal outlived the mode)`); await page.click('#quickbtn'); if (await vis() !== all) fail('quick path: turning it off did not show every panel again');
    if (await page.$('#study') === null && L.badge) fail('quick path: the study section disappeared');
  }
  console.log(`science extras: ${(L.tryIt || []).length} try-its, lab ${L.lab ? 'tested' : 'n/a'}, quick path ${NC ? NC + ' core panels' : 'n/a'}`);
}

/* ============ the "you are here" line and the Contents sheet (every chapter, old and new standard) ============ */
/* ============ reading extras: word-bank fill-ins (both tap orders, keyboard, reload, Start over) and Q&A paragraphs (save, reveal, ticks, grown-up view) ============ */
async function runReading(page, fresh) {
  const banks = (L.fill || {}).banks || [], QA = (L.qa || {}).items || [];
  if ((L.asides || []).length) { await fresh(); for (const x of L.asides) { const pos = await page.evaluate(id => { const b = document.getElementById('aside-' + id); const prev = b && b.previousElementSibling; return b ? { vis: b.getClientRects().length > 0, after: prev && prev.id } : null; }, x.id);
      if (!pos) fail(`aside ${x.id} is not on the page`); else { if (!pos.vis) fail(`aside ${x.id} is hidden`); if (pos.after !== 'p' + x.after) fail(`aside ${x.id} comes after ${pos.after}, expected panel ${x.after}`); } }
    console.log(`asides: ${L.asides.length} placed after their panels`); }
  if (banks.length) {
    const it = bank().filter(x => x.fill); const a = it[0], b2 = it[1] || it[0];
    await fresh(); const nWords = await page.$$eval('#fill .fbank', bs => bs.map(b => b.querySelectorAll('button.bankw').length));
    const want = banks.map(bk => new Set(bk.items.flatMap(x => x.a).concat(bk.extra || [])).size); if (JSON.stringify(nWords) !== JSON.stringify(want)) fail(`fill: word banks show ${JSON.stringify(nWords)} words, expected ${JSON.stringify(want)}`);
    const nBlanks = await page.$$eval('#fill button.blank', bs => bs.length); if (nBlanks !== it.length) fail(`fill: ${nBlanks} blanks on the page, expected ${it.length}`);
    // blank first, then the word
    const bk = await page.$(`#fill .fbank[data-bank="${b2.bank}"]`); await (await bk.$(`button.blank[data-id="${b2.id}"]`)).click();
    if (!(await (await bk.$(`button.blank[data-id="${b2.id}"]`)).getAttribute('class')).includes('sel')) fail('fill: tapping a blank first does not select it');
    await (await bk.$(`button.bankw[data-w="${b2.right[0]}"]`)).click(); if (!(await (await bk.$(`button.blank[data-id="${b2.id}"]`)).getAttribute('class')).includes('done')) fail('fill: blank first, then the right word, did not fill the blank');
    if (!(await (await bk.$(`button.bankw[data-w="${b2.right[0]}"]`)).getAttribute('class')).includes('used')) fail('fill: a word placed correctly is not marked as used in the bank');
    // keyboard only: Tab to the word, Enter; Tab to the blank, Enter
    await fresh(); const kb = await page.$(`#fill .fbank[data-bank="${a.bank}"]`);
    const FOC = 'a[href],button:not([disabled]),input:not([disabled]),textarea,select,summary,[tabindex]:not([tabindex="-1"])';
    const tabTo = async (sel, what) => { const got = await page.evaluate(([sel, FOC]) => { const t = document.querySelector(sel); const all = [...document.querySelectorAll(FOC)].filter(e => e.tabIndex >= 0 && e.getClientRects().length); const i = all.indexOf(t); if (i < 1) return false; all[i - 1].focus(); return true; }, [sel, FOC]);
      if (!got) { fail(`fill: the ${what} is not in the Tab order`); return; } await page.keyboard.press('Tab'); if (!(await page.evaluate(sel => document.activeElement === document.querySelector(sel), sel))) fail(`fill: Tab does not reach the ${what}`); };
    const wSel = `#fill .fbank[data-bank="${a.bank}"] button.bankw[data-w="${a.right[0]}"]`, bSel = `#fill .fbank[data-bank="${a.bank}"] button.blank[data-id="${a.id}"]`;
    await tabTo(wSel, 'bank word'); await page.keyboard.press('Enter');
    let hops = 0; while (hops < 80 && !(await page.evaluate(sel => document.activeElement === document.querySelector(sel), bSel))) { await page.keyboard.press('Tab'); hops++; }
    if (hops >= 80) fail('fill: pressing Tab from the word bank never reaches the blank'); await page.keyboard.press('Enter');
    await page.keyboard.press('Tab'); if (await page.evaluate(sel => document.activeElement === document.querySelector(sel), bSel)) fail('fill: Tab does not leave the filled blank (keyboard trap)');
    if (!(await (await kb.$(`button.blank[data-id="${a.id}"]`)).getAttribute('class')).includes('done')) fail('fill: the keyboard (Enter on a word, then Enter on a blank) did not fill the blank');
    if (L.badge) { await page.reload(); if (!(await (await page.$(`#fill button.blank[data-id="${a.id}"]`)).getAttribute('class')).includes('done')) fail('fill: a filled blank was lost on reload');
      if ((await (await page.$(`#fill button.blank[data-id="${a.id}"]`)).innerText()).trim() !== a.right[0]) fail('fill: after reload the blank does not show its word');
      const other = it.find(x => x.bank === a.bank && x.id !== a.id && x.right[0] !== a.right[0]); if (other) await page.click(`#fill button.blank[data-id="${other.id}"]`);
      await page.click('#reset'); await page.click('#reset'); if ((await page.$$('#fill button.blank.done')).length) fail('fill: Start over left filled blanks');
      if (await page.$eval(`#fill button.blank[data-id="${a.id}"]`, b => { const f = b.closest('li.fsent').querySelector('.fb'); return !f.hidden && f.textContent.trim() !== ''; })) fail('fill: after Start over the empty sentence still shows its old feedback');
      if (other) { await page.click(`#fill .fbank[data-bank="${a.bank}"] button.bankw[data-w="${other.right[0]}"]`); if ((await page.$$(`#fill button.blank.done[data-id="${other.id}"]`)).length) fail('fill: a blank picked before Start over was still picked after it (one tap on a word filled it)'); } }
    // a word tapped twice is un-picked, and a wrong word leaves the blank open
    await fresh(); const ub = await page.$(`#fill .fbank[data-bank="${a.bank}"]`); const w0 = await ub.$(`button.bankw[data-w="${a.right[0]}"]`); await w0.click(); await w0.click();
    if ((await w0.getAttribute('aria-pressed')) !== 'false') fail('fill: tapping a picked word again does not un-pick it');
    await (await ub.$(`button.blank[data-id="${a.id}"]`)).click(); if (!(await (await ub.$(`button.blank[data-id="${a.id}"]`)).getAttribute('class')).includes('sel')) fail('fill: after un-picking, tapping the blank does not select it');
    await (await ub.$(`button.bankw[data-w="${wrongOne(a)}"]`)).click(); const bl = await ub.$(`button.blank[data-id="${a.id}"]`);
    if ((await bl.getAttribute('class')).includes('done') || (await bl.isDisabled())) fail('fill: a wrong word filled or locked the blank');
    console.log(`fill: ${banks.length} bank(s), ${it.length} blanks; both tap orders, keyboard by Tab, reload, Start over (blanks, feedback, selection) checked`);
  }
  if (QA.length) {
    await fresh(); const core = QA.filter(q => q.core), more = QA.filter(q => !q.core);
    const outside = await page.$$eval('#qa > .qa', cs => cs.map(c => c.dataset.id)), inside = await page.$$eval('#qa details.qmore .qa', cs => cs.map(c => c.dataset.id));
    if (JSON.stringify(outside) !== JSON.stringify(core.map(q => q.id))) fail(`qa: the questions shown first are ${JSON.stringify(outside)}, expected the core ${JSON.stringify(core.map(q => q.id))}`);
    if (JSON.stringify(inside) !== JSON.stringify(more.map(q => q.id))) fail(`qa: "More questions" holds ${JSON.stringify(inside)}, expected ${JSON.stringify(more.map(q => q.id))}`);
    const q0 = QA.find(q => q.core) || QA[0]; const c0 = () => page.$(`#qa .qa[data-id="${q0.id}"]`);
    await (await (await c0()).$('button.qcheck')).click();
    if (await (await (await c0()).$('.qmsg')).isHidden()) fail('qa: "Check my answer" with an empty box does not ask her to write first');
    if (!(await (await (await c0()).$('.qmodel')).isHidden())) fail('qa: the model answer opened before she wrote anything');
    await (await (await c0()).$('textarea')).fill('Two words'); await (await (await c0()).$('button.qcheck')).click();
    if (!(await (await (await c0()).$('.qmodel')).isHidden())) fail('qa: the model answer opened for an answer of two words');
    const mine = 'He feels like a king of all this green country.'; await (await (await c0()).$('textarea')).fill(mine); await (await (await c0()).$('button.qcheck')).click();
    if (await (await (await c0()).$('.qmodel')).isHidden()) fail('qa: a written answer did not open the model answer');
    const labels = await page.$$eval('#qa ul.qlook label', ls => ls.map(l => l.textContent.trim())); if (labels.some(t => /^undefined\b|^\(p\./.test(t) || t.length < 8)) fail(`qa: a "Did you mention" point has no text: ${JSON.stringify(labels.find(t => /^undefined\b|^\(p\./.test(t) || t.length < 8))}`);
    const nLook = (await (await c0()).$$('ul.qlook input')).length; if (nLook !== q0.look.length) fail(`qa ${q0.id}: ${nLook} checklist boxes, expected ${q0.look.length}`);
    await (await (await c0()).$('ul.qlook input')).check(); if (!/ticked 1 of/.test(await (await (await c0()).$('.qscore')).innerText())) fail('qa: ticking a point does not update "You ticked"');
    if (L.badge) {
      await page.reload(); if ((await (await (await c0()).$('textarea')).inputValue()) !== mine) fail('qa: the written answer was lost on reload');
      if (await (await (await c0()).$('.qmodel')).isHidden()) fail('qa: after reload the checked answer is closed again'); if (!(await (await (await c0()).$('ul.qlook input')).isChecked())) fail('qa: a ticked point was lost on reload');
      const d0 = (L.deep || [])[0], deepTa = () => page.$(`#deep .deep[data-id="${d0.id}"] textarea`), deepTxt = 'Because he saved the seed and planted it again.';
      if (d0) await (await deepTa()).fill(deepTxt);
      await page.click('#reset'); await page.click('#reset'); await page.reload(); if ((await (await (await c0()).$('textarea')).inputValue()) !== mine) fail('qa: Start over deleted a written answer (it should clear stars only)');
      if (d0 && (await (await deepTa()).inputValue()) !== deepTxt) fail('deep: Start over deleted a Think deep answer (the page promises it clears stars, not written answers)');
      // the grown-up view shows her words beside the model, and can clear them (two clicks)
      await page.click('#gubtn'); const gv = await page.$eval('#guview', e => e.innerText); if (!gv.includes(mine)) fail('grown-up view: her answer is not shown'); if (d0 && !gv.includes(deepTxt)) fail('grown-up view: her Think deep answer is not shown'); if (!gv.includes(q0.model.replace(/<[^>]+>/g, '').slice(0, 30))) fail('grown-up view: the model answer is not shown');
      if (!/Not answered yet: \d+ of/.test(gv) && QA.length > 1) fail('grown-up view: it does not say how many questions are still unanswered');
      await page.click('#guclear'); if ((await (await (await c0()).$('textarea')).inputValue()) !== mine) fail('grown-up view: one click on Clear already deleted the answers'); await page.click('#guclear');
      if ((await (await (await c0()).$('textarea')).inputValue()) !== '') fail('grown-up view: Clear (twice) did not delete the answer'); await page.reload(); if ((await (await (await c0()).$('textarea')).inputValue()) !== '') fail('grown-up view: a cleared answer came back after reload');
      if (d0 && (await (await deepTa()).inputValue()) !== '') fail('grown-up view: Clear left the Think deep answer in place');
      // storage that throws: typing must show the warning, not break the page
      const ctx2 = await page.context().browser().newContext({ viewport: { width: 1280, height: 900 } }); await ctx2.addInitScript(() => { Object.defineProperty(window, 'localStorage', { get() { throw new Error('storage blocked'); } }); });
      const p2 = await ctx2.newPage(); const errs = []; p2.on('pageerror', e => errs.push(String(e))); await p2.goto(url); const t2 = await p2.$(`#qa .qa[data-id="${q0.id}"] textarea`); await t2.fill('This answer cannot be saved here.');
      if (await (await p2.$('#qa .savewarn')).isHidden()) fail('qa: when the computer cannot save, no warning is shown');
      if (d0) { await (await p2.$(`#deep .deep[data-id="${d0.id}"] textarea`)).fill('A deep answer that cannot be saved.'); const dsw = await p2.$('#deep .savewarn'); if (!dsw || await dsw.isHidden()) fail('deep: when the computer cannot save a Think deep answer, no warning is shown');
        await p2.click('#gubtn'); if (!(await p2.$eval('#guview', e => e.innerText)).includes('A deep answer that cannot be saved.')) fail('grown-up view: with storage blocked it does not show what is written on the page'); } if (errs.length) fail(`qa: blocked storage caused page errors: ${errs[0]}`); await ctx2.close();
    }
    console.log(`qa: ${core.length} core + ${more.length} more; empty/short answers, reveal, ticks, checklist text, reload, Start over (Q&A and Think deep kept), grown-up view and Clear, blocked storage checked`);
  }
  if (banks.length || QA.length) { await fresh(); await page.click('#here'); await page.waitForSelector('dialog#toc[open]'); const rows = await page.$$eval('#toc a', as => as.map(a => a.getAttribute('href')));
    for (const id of [...(banks.length ? ['#fill'] : []), ...(QA.length ? ['#qa', '#grownup'] : [])]) if (!rows.includes(id)) fail(`Contents has no row for ${id}`);
    await page.keyboard.press('Escape'); }
}
async function runNav(page, fresh) {
  const prep = async () => { await fresh(); await page.addStyleTag({ content: 'html{scroll-behavior:auto!important}' }); };
  const settle = () => page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(r)))));   // the line updates one frame after a scroll
  const at = async sel => { await page.evaluate(s => document.querySelector(s).scrollIntoView(), sel); await settle(); };
  const seenList = () => page.evaluate(() => { const k = Object.keys(localStorage).find(k => k.endsWith(':seen')); try { return k ? JSON.parse(localStorage[k]) : []; } catch (e) { return []; } });
  const line = () => page.evaluate(() => ({ sec: document.querySelector('#hsec').textContent, num: (document.querySelector('#hnum .long') || {}).textContent || '', label: document.querySelector('#here').getAttribute('aria-label') }));
  const MCs = (L.mc && L.mc.items) || [], TFs = (L.tf && L.tf.items) || [], TR = L.traps || [];
  const games = (L.order && L.order.steps && L.order.steps.length >= 3 ? 1 : 0) + (L.matchWords === true && (L.cards || []).length >= 3 ? 1 : 0) + (L.cause && L.cause.length >= 3 ? 1 : 0) + (L.comicSays ? 1 : 0) + ((L.bookQuotes || []).length ? 1 : 0) + (((L.matchSound || {}).items || []).length ? 1 : 0);
  const hasStudy = !!(L.bq || TFs.length || TR.length || MCs.length || games || (L.cards || []).length || (L.timeline || []).length || L.think || (L.deep || []).length);
  const secs = [...new Set(L.panels.map(p => p.sec || ''))], nAll = L.panels.length + (L.bq ? 1 : 0);
  const hasItems = s => MCs.some(x => x.sec === s) || TFs.some(t => (t[3] || {}).sec === s);
  const want = (coreOnly, peeked = []) => {                                         // every link the Contents must hold, worked out from data.js alone
    const h = [];
    for (const s of secs) {
      const ps = L.panels.filter(p => (p.sec || '') === s && (!coreOnly || p.core || peeked.includes(p.n)));
      const ex = []; if (L.lab && L.lab.sec === s) ex.push('#lab'); (L.tryIt || []).filter(t => t.sec === s).forEach(t => ex.push('#try-' + t.id)); if (hasItems(s)) ex.push('#cp-' + s);
      if (!ps.length && !ex.length) continue;
      ps.forEach(p => h.push('#p' + p.n)); ex.forEach(x => h.push(x));
    }
    if (L.bq) h.push('#p' + nAll);
    if (L.lab) h.push('#lab'); if (hasStudy) h.push('#study'); if (TR.length) h.push('#traps'); if (MCs.length) h.push('#quiz'); if ((L.cards || []).length) h.push('#vocab'); if (games) h.push('#games'); if (((L.fill || {}).banks || []).length) h.push('#fill'); if (((L.qa || {}).items || []).length) h.push('#qa'); if ((L.deep || []).length) h.push('#deep'); if (((L.qa || {}).items || []).length) h.push('#grownup'); h.push('#credits');
    return h.sort();
  };
  const openToc = async () => { const [x, y] = await page.$eval('#here', e => { const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }); await page.mouse.click(x, y); await page.waitForSelector('dialog#toc[open]'); };   // a real click: page.click() would scroll the sticky line to the middle of the screen first
  const expandAll = async () => { for (const b of await page.$$('#toc .tsec[aria-expanded="false"]')) await b.click(); };
  const hrefs = () => page.$$eval('#toc a[href^="#"]', as => as.filter(a => a.getClientRects().length).map(a => a.getAttribute('href')).sort());     // a row that is in the DOM but not on screen does not count
  const closeToc = async () => { await page.keyboard.press('Escape'); await page.waitForFunction(() => !document.querySelector('dialog#toc[open]')); };
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const minus = (a, b) => { const r = [...a]; b.forEach(x => { const i = r.indexOf(x); if (i >= 0) r.splice(i, 1); }); return r; };
  const diff = (got, exp) => ({ missing: minus(exp, got), extra: minus(got, exp) });

  await prep();
  // --- the line exists, says where she is, and no strip of numbers is left
  const old = await page.$$eval('nav.here a', as => as.length); if (old) fail(`nav: ${old} link(s) left in the top bar (the number strip should be gone)`);
  let ln = await line(); if (!/\S/.test(ln.sec)) fail('nav: the line is empty at the top of the page'); if (!/Contents/.test(ln.label || '')) fail(`nav: the line's accessible name does not say it opens the Contents (${ln.label})`);
  if (L.badge) { const inNav = await page.$('nav.here #starcount'), b = await page.$('nav.here #badge'); if (!inNav || !b) fail('nav: the star count and badge are not in the line'); }
  // --- Contents: exactly the right rows, big enough to tap, with the right accessibility
  await openToc(); if ((await page.getAttribute('#here', 'aria-expanded')) !== 'true') fail('nav: aria-expanded is not true while Contents is open');
  if (!(await page.$eval('#toc', d => !!document.getElementById(d.getAttribute('aria-labelledby'))))) fail('nav: the Contents dialog has no accessible name');
  if ((await page.evaluate(() => document.body.style.overflow)) !== 'hidden') fail('nav: the page behind Contents can still scroll');
  await expandAll(); let got = await hrefs(), exp = want(false);
  if (!same(got, exp)) { const d = diff(got, exp); fail(`nav: Contents rows differ from data.js. Missing: ${d.missing.join(' ') || 'none'}. Extra: ${d.extra.join(' ') || 'none'}`); }
  const small = await page.$$eval('#toc a, #toc button', es => es.filter(e => e.getClientRects().length && e.getBoundingClientRect().height < 43.5).map(e => (e.textContent || '').trim().slice(0, 24) + ':' + Math.round(e.getBoundingClientRect().height))); if (small.length) fail(`nav: Contents rows shorter than 44px: ${small.slice(0, 4).join(', ')}`);
  if (await page.$eval('#toc', d => d.scrollWidth > d.clientWidth + 1)) fail('nav: the Contents sheet scrolls sideways');
  await page.keyboard.press('Tab'); if (!(await page.evaluate(() => document.querySelector('#toc').contains(document.activeElement)))) fail('nav: keyboard focus left the Contents sheet');
  await closeToc(); if ((await page.evaluate(() => document.activeElement && document.activeElement.id)) !== 'here') fail('nav: closing Contents with Escape did not return focus to the line');
  if (!(await page.waitForFunction(() => document.body.style.overflow !== 'hidden', null, { timeout: 1500 }).then(() => true, () => false))) fail('nav: the page stayed locked after Contents closed');
  await openToc(); await page.click('#toc-close'); await page.waitForFunction(() => !document.querySelector('dialog#toc[open]')); if ((await page.evaluate(() => document.activeElement && document.activeElement.id)) !== 'here') fail('nav: closing Contents with the Close button did not return focus to the line');
  await page.focus('#here'); await page.keyboard.press('Enter'); if (!(await page.$('dialog#toc[open]'))) fail('nav: Enter on the line did not open Contents'); await page.mouse.click(10, 300); if (!(await page.waitForFunction(() => !document.querySelector('dialog#toc[open]'), null, { timeout: 1500 }).then(() => true, () => false))) fail('nav: clicking the dimmed page did not close Contents');
  // --- the line follows her down the page
  const names = await page.evaluate(S => { const d = document.createElement('div'); const o = {}; for (const k in S) { d.innerHTML = S[k]; o[k] = d.textContent.replace(/\s+/g, ' ').trim(); } return o; }, L.sections || {});
  const probe = [...new Set([L.panels[0], L.panels[Math.floor(L.panels.length / 2)], L.panels[L.panels.length - 1]])];
  for (const p of probe) {
    await at('#p' + p.n); ln = await line(); const wantNum = `Panel ${p.n} of ${nAll}`;
    if (ln.num !== wantNum) fail(`nav: at panel ${p.n} the line says "${ln.num}", expected "${wantNum}"`);
    if (p.sec && !ln.sec.includes(names[p.sec])) fail(`nav: at panel ${p.n} the line says "${ln.sec}", expected the section "${names[p.sec]}"`);
    const y0 = await page.evaluate(() => scrollY); await openToc(); const y1 = await page.evaluate(() => scrollY); if (Math.abs(y1 - y0) > 1) fail(`nav: opening Contents at panel ${p.n} moved the page behind it (${y0} to ${y1})`);
    const cur = await page.$$eval('#toc a[aria-current]', as => as.map(a => a.getAttribute('href'))); if (!same(cur, ['#p' + p.n])) fail(`nav: at panel ${p.n} Contents marks ${JSON.stringify(cur)} as the current row`);
    if (p.sec && (await page.$$eval('#toc .tsec[aria-current]', b => b.length)) !== 1) fail(`nav: at panel ${p.n} Contents does not mark exactly one current section`);
    if (p.sec && (await page.$$eval('#toc .tsec[aria-expanded="true"]', b => b.length)) < 1) fail(`nav: at panel ${p.n} the current section is not open in Contents`);
    await closeToc();
  }
  if (L.bq) { await at('#p' + nAll); ln = await line(); if (ln.num !== `Panel ${nAll} of ${nAll}`) fail(`nav: at the Big Question board the line says "${ln.num}"`); }
  for (const s of secs.filter(hasItems).slice(0, 1)) { await at('#cp-' + s); ln = await line(); if (!/Quick check/.test(ln.sec)) fail(`nav: at the checkpoint of section ${s} the line says "${ln.sec}"`); }
  if (hasStudy) { await at('#study'); ln = await line(); if (!/Study and practice/.test(ln.sec)) fail(`nav: at the study section the line says "${ln.sec}"`); }
  await at('#credits'); ln = await line(); if (!/Credits/.test(ln.sec)) fail(`nav: at the credits the line says "${ln.sec}"`);
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight)); await settle(); const rule = await page.$eval('#hrule', e => parseFloat(e.style.width)); if (!(rule > 95)) fail(`nav: the progress rule is at ${rule}% at the bottom of the page`);
  await page.evaluate(() => window.scrollTo(0, 0)); await settle(); if (await page.$eval('#hrule', e => parseFloat(e.style.width)) > 1) fail('nav: the progress rule is not empty at the top of the page');
  // --- ticks: a section is ticked only after she has been through every panel in it; the ticks survive a reload and clear again
  await prep(); await openToc(); if ((await page.$$eval('#toc .tsec .tk', e => e.filter(x => x.textContent.trim()).length)) !== 0) fail('nav: a section is ticked before any panel was read'); await closeToc();
  const first = secs[0], firstPs = L.panels.filter(p => (p.sec || '') === first);
  if (firstPs.length > 1) { await at('#p' + firstPs[0].n); await openToc(); if ((await page.$$eval('#toc .tsec .tk', e => e.filter(x => x.textContent.trim()).length)) !== 0) fail(`nav: section ${first} is ticked after only its first panel was read`); await closeToc(); }
  for (const p of firstPs) await at('#p' + p.n);
  await openToc(); let ticks = await page.$$eval('#toc .tsec', bs => bs.map(b => /✓/.test(b.querySelector('.tk').textContent))); await closeToc();
  if (!ticks[0] || ticks.slice(1).some(Boolean)) fail(`nav: after reading section ${first} the ticks are ${JSON.stringify(ticks)}, expected only the first`);
  await page.reload(); await openToc(); ticks = await page.$$eval('#toc .tsec', bs => bs.map(b => /✓/.test(b.querySelector('.tk').textContent))); if (!ticks[0]) fail('nav: the reading ticks were lost on reload');
  if (!(await page.$$eval('#toc .tsec .tk .vh', e => e.length))) fail('nav: a tick has no text for a screen reader'); await closeToc();
  if (L.badge) { await page.click('#reset'); await page.click('#reset'); } else { await openToc(); await page.click('#toc-clear'); await closeToc(); }
  await openToc(); ticks = await page.$$eval('#toc .tsec', bs => bs.map(b => /✓/.test(b.querySelector('.tk').textContent))); if (ticks.some(Boolean)) fail(`nav: the ticks were not cleared (${L.badge ? 'Start over' : 'Clear reading marks'})`); await closeToc();
  if (!L.badge) { await openToc(); if (!(await page.$('#toc-clear'))) fail('nav: no "Clear reading marks" button on a page without Start over'); await closeToc(); }
  // --- choosing a row: the sheet closes, the page scrolls there, and focus lands on it
  await prep(); const mid = L.panels[Math.floor(L.panels.length / 2)]; await openToc(); await expandAll(); await page.click(`#toc a[href="#p${mid.n}"]`); await page.waitForFunction(n => document.activeElement.id === 'p' + n, mid.n, { timeout: 2000 }).catch(() => {}); await settle();
  const landed = await page.evaluate(n => { const e = document.getElementById('p' + n), r = e.getBoundingClientRect(), nb = document.querySelector('nav.here').getBoundingClientRect().bottom; return { open: !!document.querySelector('dialog#toc[open]'), focus: document.activeElement.id, top: r.top, nb, over: document.body.style.overflow }; }, mid.n);
  if (landed.open) fail('nav: Contents stayed open after choosing a row'); if (landed.focus !== 'p' + mid.n) fail(`nav: after choosing panel ${mid.n} focus is on "${landed.focus}"`); if (landed.top < landed.nb - 2 || landed.top > landed.nb + 60) fail(`nav: panel ${mid.n} landed at y=${Math.round(landed.top)} (line ends at ${Math.round(landed.nb)})`); if (landed.over === 'hidden') fail('nav: the page stayed locked after choosing a row');
  // --- reading marks: a tall panel is not "read" because a sliver crossed the screen, but scrolling through it counts
  await page.setViewportSize({ width: 390, height: 760 }); await prep();
  await page.evaluate(n => { const e = document.getElementById('p' + n), r = e.getBoundingClientRect(); window.scrollTo(0, scrollY + r.top - (innerHeight - 0.2 * r.height)); }, mid.n); await settle();
  if ((await seenList()).includes(mid.n)) fail(`nav: panel ${mid.n} was marked read with only a fifth of it on screen`);
  await at('#p' + mid.n); const ph = await page.$eval('#p' + mid.n, e => e.getBoundingClientRect().height); for (let y = 0; y < ph; y += 250) { await page.evaluate(() => window.scrollBy(0, 250)); await settle(); }
  if (!(await seenList()).includes(mid.n)) fail(`nav: scrolling all the way through panel ${mid.n} did not mark it read`);
  await page.setViewportSize({ width: 1280, height: 900 });
  // --- clearing the marks must stick: the panel behind the sheet may not re-tick until she scrolls again
  if (!L.badge) {
    await prep(); await at('#p' + mid.n); if (!(await seenList()).includes(mid.n)) fail(`nav: panel ${mid.n} was not marked read at 1280px`);
    await openToc(); await page.click('#toc-clear'); await settle(); if ((await seenList()).length) fail('nav: cleared reading marks came back while the sheet was still open'); await closeToc(); await settle();
    if ((await seenList()).length) fail('nav: cleared reading marks came back as soon as the sheet closed, without a scroll');
  }
  // --- reduced motion: links jump instead of gliding
  await fresh(); await page.emulateMedia({ reducedMotion: 'reduce' }); const rmv = await page.evaluate(() => getComputedStyle(document.documentElement).scrollBehavior); if (rmv !== 'auto') fail(`nav: with reduced motion scroll-behavior is "${rmv}"`);
  await page.emulateMedia({ reducedMotion: 'no-preference' }); const nmv = await page.evaluate(() => getComputedStyle(document.documentElement).scrollBehavior); if (nmv !== 'smooth') fail(`nav: without reduced motion scroll-behavior is "${nmv}", expected smooth`);
  // --- stars live in the line and match the score
  if (L.badge) { const sc = await page.evaluate(() => ({ n: document.querySelector('#starcount').dataset.stars, t: document.querySelector('#starcount .long').textContent })); if (!new RegExp(`^Stars: ${sc.n} of \\d+$`).test(sc.t)) fail(`nav: the line says "${sc.t}" but the score is ${sc.n}`); }
  // --- quick path: Contents lists the panels that are showing, and the line counts them
  const NC = L.panels.filter(p => p.core).length;
  if (NC) {
    await prep(); await page.click('#quickbtn'); await openToc(); await expandAll(); const q = NC + (L.bq ? 1 : 0); got = await hrefs(); exp = want(true);
    if (!same(got, exp)) { const d = diff(got, exp); fail(`nav: quick-path Contents rows differ from data.js. Missing: ${d.missing.join(' ') || 'none'}. Extra: ${d.extra.join(' ') || 'none'}`); }
    const hasEx = s => (L.lab && L.lab.sec === s) || (L.tryIt || []).some(t => t.sec === s) || hasItems(s), nCore = s => L.panels.filter(p => (p.sec || '') === s && p.core).length;
    const wantRanges = secs.filter(s => nCore(s) || hasEx(s)).map(s => nCore(s) ? `${nCore(s)} key panel${nCore(s) === 1 ? '' : 's'}` : ''), gotRanges = await page.$$eval('#toc .tsec .tr', rs => rs.map(r => r.textContent.trim()));
    if (!same(gotRanges, wantRanges)) fail(`nav: quick-path section ranges are ${JSON.stringify(gotRanges)}, expected ${JSON.stringify(wantRanges)}`);
    await closeToc(); const last = L.panels.filter(p => p.core).pop(); await at('#p' + last.n); ln = await line(); if (ln.num !== `Key panel ${NC} of ${q}`) fail(`nav: at the last key panel the line says "${ln.num}", expected "Key panel ${NC} of ${q}"`);
    const hid = L.panels.find(p => !p.core).n; await page.evaluate(n => { location.hash = '#p' + n; }, hid); await page.waitForFunction(n => document.getElementById('p' + n).getClientRects().length > 0, hid, { timeout: 2000 }).catch(() => {}); await settle();
    await openToc(); await expandAll(); got = await hrefs(); exp = want(true, [hid]);
    if (!same(got, exp)) fail(`nav: with panel ${hid} revealed by a link, Contents does not list it (${got.length} rows, expected ${exp.length})`); await closeToc();
    await at('#p' + hid); ln = await line(); const ord = L.panels.filter(p => p.core || p.n === hid).filter(p => p.n <= hid).length; if (ln.num !== `Key panel ${ord} of ${q + 1}`) fail(`nav: with panel ${hid} revealed the line says "${ln.num}", expected "Key panel ${ord} of ${q + 1}"`);
    // finishing the Quick path earns the section tick (the panels it hides do not have to be read)
    await prep(); await page.click('#quickbtn'); const fs = secs.find(s => nCore(s)); for (const p of L.panels.filter(p => (p.sec || '') === fs && p.core)) await at('#p' + p.n);
    await openToc(); const tk = await page.$$eval('#toc .tsec', (bs, s) => bs.filter(b => b.querySelector('.tsl').textContent === s).map(b => /\u2713/.test(b.querySelector('.tk').textContent)), fs); if (!same(tk, [true])) fail(`nav: after reading section ${fs}'s key panels it is not ticked (${JSON.stringify(tk)})`); await closeToc();
    // a section whose panels are all hidden keeps its checks, try-its and lab
    const es = secs.find(s => nCore(s) && hasEx(s)); await page.evaluate(ids => ids.forEach(id => { document.getElementById(id).style.display = 'none'; }), L.panels.filter(p => (p.sec || '') === es).map(p => 'p' + p.n));
    await openToc(); await expandAll(); got = await hrefs(); const must = [...(L.lab && L.lab.sec === es ? ['#lab'] : []), ...(L.tryIt || []).filter(t => t.sec === es).map(t => '#try-' + t.id), ...(hasItems(es) ? ['#cp-' + es] : [])];
    if (must.some(m => !got.includes(m))) fail(`nav: section ${es} lost its study stops once its panels were hidden (${must.filter(m => !got.includes(m)).join(' ')})`); await closeToc();
  }
  // --- a phone, and a phone at 200% text (320 px wide, the usual stand-in): nothing sideways, the line fits, the sheet fits
  for (const w of [390, 320]) {
    await page.setViewportSize({ width: w, height: 800 }); await prep(); await at('#p' + mid.n);
    const m = await page.evaluate(() => { const b = document.querySelector('#here').getBoundingClientRect(); return { hs: document.documentElement.scrollWidth > document.documentElement.clientWidth, over: [...document.querySelectorAll('#here *')].filter(e => e.getClientRects().length && e.getBoundingClientRect().right > innerWidth + 1).map(e => e.className), h: Math.round(document.querySelector('nav.here').getBoundingClientRect().height) }; });
    if (m.hs) fail(`nav: sideways scroll at ${w}px`); if (m.over.length) fail(`nav: the line spills off the screen at ${w}px (${m.over.join(', ')})`); if (w === 390 && m.h > 64) fail(`nav: the line is ${m.h}px tall at ${w}px (should be one row)`);
    await openToc(); await expandAll(); if (await page.$eval('#toc', d => d.scrollWidth > d.clientWidth + 1)) fail(`nav: Contents scrolls sideways at ${w}px`); await closeToc();
  }
  // text at double size (200% zoom on a phone, as CSS zoom in Chromium): the line may take two rows, and the page itself must reflow
  await page.setViewportSize({ width: 390, height: 800 }); await prep(); await page.evaluate(() => { document.documentElement.style.zoom = '2'; }); await settle();
  const zm = await page.evaluate(() => ({ off: [...document.querySelectorAll('nav.here *')].filter(e => e.getClientRects().length && e.getBoundingClientRect().right > document.documentElement.clientWidth + 1).map(e => e.className), clip: document.querySelector('#here').scrollWidth > document.querySelector('#here').clientWidth + 1 }));
  // the whole page reflows at this size: nothing sideways, nothing past either edge, no card text cut off; first as it loads, then with everything opened and every card flipped
  await page.evaluate(async () => { for (const i of document.images) i.loading = 'eager'; await Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; }))); });
  const reflow = () => page.evaluate(() => {
    const W = document.documentElement.clientWidth, bad = [];
    const clipped = e => { for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) { const s = getComputedStyle(a); if (s.overflowX !== 'visible' || s.position === 'fixed') return true; } return false; };   // inside a scroller (the enlarged diagram) or a fixed layer it is not the page that overflows
    for (const e of document.querySelectorAll('header *, main *, footer *')) { if (!e.getClientRects().length || clipped(e)) continue; const r = e.getBoundingClientRect(); if (r.width && (r.right > W + 1 || r.left < -1)) bad.push(((e.closest('[id]') || {}).id || '') + ' ' + e.tagName.toLowerCase() + (e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\s+/).join('.') : '') + ' ' + Math.round(r.left) + '..' + Math.round(r.right)); }
    const walk = document.createTreeWalker(document.querySelector('main').parentElement, NodeFilter.SHOW_TEXT);   // squeezed text: any words in a column narrower than 2em (about four letters) are unreadable even if nothing overflows
    for (let n = walk.nextNode(); n; n = walk.nextNode()) { if (n.textContent.trim().length < 2) continue; const e = n.parentElement; if (!e || !e.closest('header, main, footer') || !e.getClientRects().length || clipped(e)) continue;
      if (!/\s/.test(n.textContent.trim())) { const rg = document.createRange(); rg.selectNodeContents(n); if (new Set([...rg.getClientRects()].map(r => Math.round(r.top))).size <= 1) continue; }   // one short word on one line in a shrink-to-fit box (a bank word, "sow" on a card) is not squeezed
      let blk = e; while (blk && getComputedStyle(blk).display.startsWith('inline')) blk = blk.parentElement; if (!blk) continue;
      const s = getComputedStyle(blk), w = blk.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight), fs = parseFloat(getComputedStyle(e).fontSize);
      if (w > 0 && w < 2 * fs) bad.push('squeezed ' + ((blk.closest('[id]') || {}).id || '') + ' ' + blk.tagName.toLowerCase() + ' "' + n.textContent.trim().slice(0, 20) + '" ' + Math.round(w) + 'px'); }
    const cards = [...document.querySelectorAll('#vocab .card')].filter(c => ['.f', '.b'].some(f => { const e = c.querySelector(f); if (!e) return false; const r = e.getBoundingClientRect(), k = c.getBoundingClientRect(); return e.scrollHeight > e.clientHeight + 1 || e.scrollWidth > e.clientWidth + 1 || r.bottom > k.bottom + 1 || r.right > k.right + 1; })).map(c => c.querySelector('.f').textContent.trim());   // text cut off inside a face, or a face spilling out of its card
    return { side: document.documentElement.scrollWidth > W + 1, bad: [...new Set(bad)].slice(0, 6), cards };
  });
  let rf = await reflow();
  if (rf.side || rf.bad.length) fail(`page: at 200% zoom on a phone the page spills sideways: ${rf.bad.join(', ') || 'scrollWidth > clientWidth'}`);
  if (rf.cards.length) fail(`page: at 200% zoom these vocabulary cards cut off their text: ${rf.cards.join(', ')}`);
  await page.evaluate(() => { document.querySelectorAll('main button').forEach(b => { if (/^(Show|Use the starter)/.test(b.textContent.trim()) && b.getClientRects().length) b.click(); });   // the answers and clues are written when these are pressed
    document.querySelectorAll('main .q').forEach(q => { const b = q.querySelector('.opts button, button[data-i]'); if (b) b.click(); });                                     // one answer per question writes its feedback
    document.querySelectorAll('#fill .fbank').forEach(bk => { const ws = [...bk.querySelectorAll('button.bankw')].map(b => b.textContent).sort((x, y) => y.length - x.length); bk.querySelectorAll('button.blank').forEach(b => { b.textContent = ws[0]; }); });   // the widest word in every blank
    document.querySelectorAll('#qa .qa').forEach(c => { c.querySelector('textarea').value = 'An answer of more than four words.'; c.querySelector('button.qcheck').click(); }); const gb = document.querySelector('#gubtn'); if (gb) gb.click();
    document.querySelectorAll('main [hidden]').forEach(e => e.removeAttribute('hidden')); document.querySelectorAll('main details').forEach(d => { d.open = true; }); document.querySelectorAll('#vocab .card').forEach(c => c.classList.add('flip')); });
  await page.waitForTimeout(700); await settle(); rf = await reflow();   // the card flip takes .5s
  if (rf.side || rf.bad.length) fail(`page: at 200% zoom with everything opened and the cards flipped, the page spills sideways: ${rf.bad.join(', ') || 'scrollWidth > clientWidth'}`);
  if (rf.cards.length) fail(`page: at 200% zoom the backs of these vocabulary cards cut off their text: ${rf.cards.join(', ')}`);
  await prep(); await page.evaluate(() => { document.documentElement.style.zoom = '2'; }); await settle();
  if (zm.off.length) fail(`nav: the line spills off the screen at 200% zoom (${zm.off.join(', ')})`); if (zm.clip) fail('nav: the line is clipped at 200% zoom');
  await page.focus('#here'); await page.keyboard.press('Enter'); await page.waitForSelector('dialog#toc[open]'); await page.evaluate(() => document.querySelectorAll('#toc .tsec[aria-expanded="false"]').forEach(b => b.click())); if (await page.$eval('#toc', d => d.scrollWidth > d.clientWidth + 1)) fail('nav: Contents scrolls sideways at 200% zoom'); await closeToc();   // in-page clicks: Playwright cannot aim a mouse under CSS zoom
  await page.setViewportSize({ width: 1280, height: 900 });
  console.log(`nav: line + Contents checked (${secs.length} section(s), ${nAll} panels${NC ? ', quick path' : ''})`);
}

/* ============ wayfinding: one path, each word once (My School > Subject > Unit > Chapter N > section > panel) ============ */
async function runPath(page, fresh) {
  const unitDir = path.dirname(chapterDir), U = JSON.parse(fs.readFileSync(path.join(unitDir, 'unit.json'), 'utf8')), school = path.dirname(path.dirname(path.dirname(unitDir)));
  const n = +nn.slice(2), word = U.sectionWord || 'Chapter', subj = U.subject.toLowerCase(), Subj = U.subject.toLowerCase().replace(/(^|[^a-z])([a-z])/g, (m, a, b) => a + b.toUpperCase());   // the same as Python's str.title() in build-page.py
  const nAll = L.panels.length + (L.bq ? 1 : 0), home = path.join(school, 'index.html');
  const file = href => path.resolve(chapterDir, decodeURIComponent(href.split('#')[0]));
  const settle = () => page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(r)))));
  await fresh(); await page.addStyleTag({ content: 'html{scroll-behavior:auto!important}' }); await settle();
  // --- the header says the path once: My School > Subject > Unit, every step a real link
  const hp = await page.$$eval('header .hdrlinks a', as => as.map(a => [a.textContent.trim(), a.getAttribute('href')]));
  const wantText = ['My School', Subj, U.unit];
  if (!same(hp.map(x => x[0]), wantText)) fail(`path: the header path reads ${JSON.stringify(hp.map(x => x[0]))}, expected ${JSON.stringify(wantText)}`);
  else {
    if (file(hp[0][1]) !== home || !fs.existsSync(home)) fail(`path: "My School" links to ${hp[0][1]}, not the school home page`);
    if (file(hp[1][1]) !== home || hp[1][1].split('#')[1] !== subj) fail(`path: "${Subj}" links to ${hp[1][1]}, expected the home page at #${subj}`);
    else if (!new RegExp(`id="${subj}"`).test(fs.readFileSync(home, 'utf8'))) fail(`path: the home page has no id="${subj}" for the subject link to land on (run build-index.py)`);
    if (file(hp[2][1]) !== path.join(unitDir, 'index.html') || !fs.existsSync(path.join(unitDir, 'index.html'))) fail(`path: "${U.unit}" links to ${hp[2][1]}, not the unit page`);
  }
  for (const w of [1280, 390, 320]) {                                                    // a path that wraps on a narrow phone must not stack its 44px tap areas on top of each other
    await page.setViewportSize({ width: w, height: 800 }); await settle();
    const ov = await page.$$eval('header .hdrlinks a', as => { const r = as.map(a => a.getBoundingClientRect()), o = []; for (let i = 0; i < r.length; i++) for (let j = i + 1; j < r.length; j++) if (r[i].left < r[j].right - 0.5 && r[j].left < r[i].right - 0.5 && r[i].top < r[j].bottom - 0.5 && r[j].top < r[i].bottom - 0.5) o.push(as[i].textContent + '/' + as[j].textContent); return o.concat(as.filter(a => a.getBoundingClientRect().right > innerWidth + 1).map(a => a.textContent + ' off screen')); });
    if (ov.length) fail(`path: header path links collide at ${w}px: ${ov.join(', ')}`);
  }
  await page.setViewportSize({ width: 1280, height: 900 }); await settle();
  const eb = await page.$eval('header .hdrlinks [aria-current="page"]', e => e.textContent.trim());
  if (eb.toLowerCase() !== `${word} ${n}`.toLowerCase()) fail(`path: the last step of the path says "${eb}", expected only "${word} ${n}" (the unit is already in the path)`);
  // --- at the top of the page the line already says where she starts, never the title again
  const h1 = await page.$eval('h1', e => e.textContent.trim());
  const ln = await page.evaluate(() => ({ sec: document.querySelector('#hsec').textContent.trim(), num: (document.querySelector('#hnum .long') || {}).textContent || '' }));
  const s0 = L.panels[0].sec, n0 = s0 ? await page.evaluate(h => { const d = document.createElement('div'); d.innerHTML = h; return d.textContent.replace(/\s+/g, ' ').trim(); }, (L.sections || {})[s0] || '') : '';
  if (ln.sec === h1 || ln.num !== `Panel 1 of ${nAll}` || (s0 && !(ln.sec.startsWith(s0) && ln.sec.includes(n0)))) fail(`path: at the top of the page the line says "${ln.sec} | ${ln.num}", expected section ${s0} "${n0}" and "Panel 1 of ${nAll}"`);
  // --- Contents carries the same path, pinned at its top, big enough to tap, wherever it is opened from
  for (const [w, where] of [[1280, null], [1280, '#credits'], [390, null], [390, '#credits']]) {
    await page.setViewportSize({ width: w, height: 800 }); if (where) await page.evaluate(s => document.querySelector(s).scrollIntoView(), where); else await page.evaluate(() => scrollTo(0, 0)); await settle();
    await page.focus('#here'); await page.keyboard.press('Enter'); await page.waitForSelector('dialog#toc[open]');
    const tp = await page.evaluate(() => { const d = document.querySelector('#toc'), as = [...d.querySelectorAll('.top .tpath a')], dr = d.getBoundingClientRect();
      return { links: as.map(a => [a.textContent.trim(), a.getAttribute('href')]), small: as.filter(a => a.getBoundingClientRect().height < 43.5 || a.getBoundingClientRect().width < 43.5).map(a => a.textContent.trim()),
        shown: as.length > 0 && as.every(a => { const r = a.getBoundingClientRect(); return a.getClientRects().length && r.top >= dr.top - 1 && r.bottom <= dr.bottom + 1 && r.right <= dr.right + 1; }) }; });
    const tag = `${w}px${where ? ' at ' + where : ''}`;
    if (!same(tp.links, hp)) fail(`path: Contents (${tag}) has the path ${JSON.stringify(tp.links)}, expected the header's ${JSON.stringify(hp)}`);
    if (!tp.shown) fail(`path: the path in Contents is not on screen when opened ${tag}`);
    if (tp.small.length) fail(`path: path links in Contents smaller than 44px (${tag}): ${tp.small.join(', ')}`);
    await page.keyboard.press('Escape'); await page.waitForFunction(() => !document.querySelector('dialog#toc[open]'));
  }
  await page.setViewportSize({ width: 1280, height: 900 });
  // --- the chapter ends by saying where to go next: the next ready chapter, or back to the subject
  const nx = await page.$$eval('#next a', as => as.map(a => [a.textContent.trim(), a.getAttribute('href')]));
  const nxt = [...U.chapters].sort((a, b) => a.n - b.n).find(c => c.n > n && c.status === 'ready');
  const wantNx = nxt ? [`Next: ${word} ${nxt.n} · ${nxt.title}`, path.join(unitDir, nxt.slug, 'index.html')] : [`Back to ${Subj}`, home];
  if (nx.length !== 1) fail(`path: the chapter end has ${nx.length} next/back links, expected 1`);
  else {
    if (nx[0][0] !== wantNx[0]) fail(`path: the chapter end says "${nx[0][0]}", expected "${wantNx[0]}"`);
    if (file(nx[0][1]) !== wantNx[1] || !fs.existsSync(wantNx[1])) fail(`path: the chapter end links to ${nx[0][1]}, expected ${path.relative(chapterDir, wantNx[1])}`);
    if (!nxt && nx[0][1].split('#')[1] !== subj) fail(`path: "Back to ${Subj}" does not open the subject (#${subj})`);
  }
  console.log(`path: header, line at the top, Contents path and chapter end checked (${nxt ? 'next: ' + word + ' ' + nxt.n : 'back to ' + Subj})`);
}
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

(async () => {
  const browser = await playwright.chromium.launch(); const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const fresh = async () => { await page.goto(url); await page.evaluate(() => { try { localStorage.clear(); } catch (e) {} }); await page.reload(); };   // empty storage every time: saved answers must never leak between passes
  const isV2 = !!((L.mc && L.mc.mode === 'boss') || (L.traps || []).length || (L.tf && L.tf.mode === 'fib') || L.order || L.cause || L.comicSays || (L.bookQuotes || []).length || (L.deep || []).length || L.matchWords === true || L.badge);
  if (isV2) await runV2(page, fresh);
  if ((L.tryIt || []).length || L.lab || L.panels.some(p => p.core)) await runScience(page, fresh);
  if (L.fill || L.qa || L.asides) await runReading(page, fresh);
  await runNav(page, fresh);
  await runPath(page, fresh);
  if (L.tf && L.tf.mode !== 'fib' && L.tf.items.length) {
    const dataKey = L.tf.items.map(i => i[1]);
    if (K && K.tf) { if (JSON.stringify(dataKey) !== JSON.stringify(K.tf)) fail(`true/false answers in data.js ${JSON.stringify(dataKey)} differ from the official key ${JSON.stringify(K.tf)}`); }
    else if (K) fail('data.js has true/false items but keys.json has no "tf"');
    const key = (K && K.tf) || dataKey;
    for (const wrongPass of [false, true]) {
      await fresh(); const rows = await page.$$('#tf .tf'); if (rows.length !== key.length) fail(`${rows.length} true/false rows, expected ${key.length}`);
      for (let i = 0; i < rows.length; i++) { const bs = await rows[i].$$('button'); await bs[(key[i] ? 0 : 1) ^ (wrongPass ? 1 : 0)].click(); const t = await (await rows[i].$('.fb')).innerText(); if (!(wrongPass ? /^Not quite/ : /^Correct/).test(t)) fail(`true/false ${i + 1} (${wrongPass ? 'wrong' : 'right'} click) said: ${t.slice(0, 40)}`); }
    }
    await fresh(); for (const r of await page.$$('#tf .tf')) { const bs = await r.$$('button'); await bs[0].click(); }
    console.log('true/false:', key.length, 'items checked both ways');
  }
  if (L.mc && L.mc.mode !== 'boss' && L.mc.items.length) {
    const asList = a => Array.isArray(a) ? a : [a];                       // an answer is an index, or a list of indexes ("choose all that apply")
    const sameSet = (x, y) => JSON.stringify([...asList(x)].sort()) === JSON.stringify([...asList(y)].sort());
    const answer = async (q, idxs) => {                                   // click the given options (and "Check my answers" for multi-select)
      const bs = await q.$$('.opts button'); for (const i of idxs) await bs[i].click();
      if (idxs.length !== 1 || (await q.$('button.chk'))) { const chk = await q.$('button.chk'); if (chk) await chk.click(); }
      return (await (await q.$('.fb')).innerText());
    };
    for (const wrongPass of [false, true]) {
      await fresh(); const qs = await page.$$('#quiz .q'); if (qs.length !== L.mc.items.length) fail(`${qs.length} quiz questions, expected ${L.mc.items.length}`);
      for (let i = 0; i < qs.length; i++) {
        const it = L.mc.items[i]; const official = K && K.mc && K.mc[String(i)];
        if (!wrongPass) {
          if (official !== undefined && !sameSet(official, it.a)) fail(`quiz ${i + 1}: data.js answer ${JSON.stringify(it.a)} differs from official ${JSON.stringify(official)}`);
          if (it.src === 'Unit test' && official === undefined) fail(`quiz ${i + 1} is labeled Unit test but keys.json has no official answer for it`);
        }
        const right = asList(official !== undefined ? official : it.a); const n = it.o.length;
        const wrong = wrongPass ? [[...Array(n).keys()].find(x => !right.includes(x))] : right;      // a single option that is NOT correct
        const t = await answer(qs[i], wrong);
        if (!(wrongPass ? /^Not quite/ : /^Correct/).test(t)) fail(`quiz ${i + 1} (${wrongPass ? 'wrong' : 'right'} answer ${JSON.stringify(wrong)}) said: ${t.slice(0, 40)}`);
        if (/undefined/.test(t)) fail(`quiz ${i + 1} feedback contains "undefined": ${t.slice(0, 60)}`);
      }
    }
    console.log('quiz:', L.mc.items.length, 'questions checked both ways' + (L.mc.items.some(q => Array.isArray(q.a)) ? ' (including choose-all-that-apply)' : ''));
  }
  await fresh();
  if (L.bq) {
    await page.click('#bqbtn'); const n = (await page.$$('#bqans li')).length;
    if (n !== L.bq.reasons.length) fail(`Big Question shows ${n} reasons, data has ${L.bq.reasons.length}`);
    if (K && K.bqPoints !== undefined && n !== K.bqPoints) fail(`Big Question shows ${n} reasons, the Teacher Guide lists ${K.bqPoints}`);
  }
  if (L.cards) { const cards = await page.$$('.card'); if (cards.length !== L.cards.length) fail(`${cards.length} vocabulary cards, expected ${L.cards.length}`); if (cards.length) { await cards[0].click(); if (!(await cards[0].evaluate(c => c.classList.contains('flip')))) fail('vocabulary card did not flip'); } }
  if (L.think) { await page.click('#thbtn'); if (await page.$eval('#thans', e => e.hidden)) fail('"clues" button did not reveal'); }
  await browser.close(); console.log(failures ? `STUDY CHECK FAILED: ${failures} problem(s)` : 'STUDY CHECK PASSED'); process.exit(failures ? 1 : 0);
})();
