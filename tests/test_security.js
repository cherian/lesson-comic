// Run the actual template in Chromium with hostile data, without publishing anything.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const cp = require('node:child_process');
const { playwright, loadLesson } = require('../tools/pw.js');
const template = fs.readFileSync(path.join(__dirname, '../tools/template.html'), 'utf8');
const mode = process.argv[2];
const attack = '<img src=x onerror="window.__injected=true">';
const attribute = '" onfocus="window.__injected=true';
const fixture = () => ({
  meta: { standard: 2, science: true }, sections: { a: 'Section' },
  panels: [{ n: 1, pg: 1, sec: 'a', img: 'panel.svg', alt: 'A panel', caption: 'A caption', bubbles: [], map: 'm' }],
  maps: { m: { title: 'A map', pins: [[1, 50, 50, 'A pin']] } },
  bq: { question: 'Why?', placeholder: 'Your answer', reasons: [['One', 'A reason', 1]] },
});

function testLoader() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'lesson-loader-'));
  try {
    const file = path.join(dir, 'data.js');
    fs.writeFileSync(file, 'window.LESSON = {"panels": []};\n');
    assert.equal(JSON.stringify(loadLesson(dir)), '{"panels":[]}');
    for (const source of [
      'window.LESSON = (() => ({panels: []}))();',
      'window.LESSON = {"panels": []}; window.executed = true;',
      '// comment\nwindow.LESSON = {"panels": []};',
      'window.LESSON = [];',
      'window.LESSON = {}',
    ]) {
      fs.writeFileSync(file, source);
      assert.throws(() => loadLesson(dir), undefined, 'loadLesson must reject executable or non-object data: ' + source);
    }
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
  console.log('PASS strict JavaScript loader');
}

async function testInlineMaps() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'lesson-inline-map-'));
  const unit = path.join(root, 'grade-4', 'reading', 'synthetic'), chapter = path.join(unit, 'ch01-test'), work = path.join(unit, 'work', 'ch01');
  fs.mkdirSync(chapter, { recursive: true }); fs.mkdirSync(work, { recursive: true });
  const title = '<span class="</script><script>window.__injected=true</script>">A map</span>';
  const data = fixture(); delete data.maps;
  fs.writeFileSync(path.join(chapter, 'data.js'), 'window.LESSON = ' + JSON.stringify(data) + ';');
  fs.writeFileSync(path.join(chapter, 'panel.svg'), '<svg xmlns="http://www.w3.org/2000/svg"/>');
  fs.writeFileSync(path.join(unit, 'unit.json'), JSON.stringify({unit:'Synthetic',grade:4,subject:'reading',series:'Synthetic',license:{noticeHtml:'Public domain.'},chapters:[{n:1,slug:'ch01-test',status:'ready',title:'Synthetic'}]}));
  fs.writeFileSync(path.join(work, 'maps.pins.json'), JSON.stringify({m:{title,pins:[[1,50,50,'A pin']]}}));
  let browser;
  try {
    cp.execFileSync('python3', [path.join(__dirname, '../tools/validate-content.py'), chapter]);
    cp.execFileSync('python3', [path.join(__dirname, '../tools/build-page.py'), chapter]);
    browser = await playwright.chromium.launch();
    const page = await browser.newPage();
    await page.goto('file://' + path.join(chapter, 'index.html'));
    assert.equal(await page.evaluate(() => !!window.__injected), false, 'embedded map JSON must not break out of the script element');
    assert.equal(await page.locator('.legend b').textContent(), title);
    console.log('PASS embedded map JSON');
  } finally {
    if (browser) await browser.close();
    fs.rmSync(root, { recursive: true, force: true });
  }
}

async function testTemplate() {
  const browser = await playwright.chromium.launch();
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    const show = async (lesson, expectedErrors = []) => {
      await page.goto('about:blank');
      errors.length = 0;
      const script = '<script>window.__injected=false;window.LESSON=' + JSON.stringify(lesson).replace(/</g, '\\u003c') + ';</script>';
      await page.setContent(template.replace('<script src="data.js"></script>', script));
      if (expectedErrors !== null) assert.deepEqual(errors, expectedErrors, 'template must render without unexpected errors');
    };
    let lesson = fixture(); lesson.maps.m.title = attack; lesson.maps.m.pins[0][3] = attack;
    await show(lesson);
    assert.equal(await page.locator('.legend img').count(), 0, 'map strings must be text, never parsed HTML');
    assert.equal(await page.locator('.legend b').textContent(), attack);
    assert.equal(await page.locator('.legend li').nth(1).textContent(), attack);
    assert.equal(await page.evaluate(() => window.__injected), false);
    console.log('PASS map title and pin text');

    lesson = fixture(); lesson.bq.placeholder = attribute;
    lesson.deep = [{ id: 'd1', level: 'why', q: 'Why?', premises: [], look: [], starter: attribute, talk: 'Discuss.' }];
    await show(lesson);
    for (const selector of ['#bigq textarea', '#deep textarea']) {
      assert.equal(await page.locator(selector).getAttribute('placeholder'), attribute);
      assert.equal(await page.locator(selector).getAttribute('onfocus'), null);
      await page.locator(selector).focus();
    }
    assert.equal(await page.evaluate(() => window.__injected), false);
    console.log('PASS placeholder attributes');
    await page.evaluate(value => { window.LESSON.bq.reasons[0][2] = value; }, attribute);
    await page.locator('#bqbtn').click();
    assert.equal(await page.locator('#bqans a').getAttribute('href'), '#p' + attribute);
    assert.equal(await page.locator('#bqans a').getAttribute('onfocus'), null);
    await page.evaluate(value => document.querySelector('main').appendChild(itemView({id:'sound',q:'Listen',o:[waveLineSVG(2,.5,value)],a:0},0)), attribute);
    assert.equal(await page.locator('.sndopt').getAttribute('aria-label'), attribute);
    assert.equal(await page.locator('.sndopt').getAttribute('onfocus'), null);
    console.log('PASS Big Question links and sound labels');


    lesson = fixture(); lesson.panels[0].img = 'missing" onerror="window.__injected=true';
    lesson.mc = { mode: 'boss', items: [{ id: 'q1', q: 'Choose', o: [{ panel: 1 }], a: 0 }] };
    await show(lesson);
    assert.equal(await page.locator('.pics img').getAttribute('src'), lesson.panels[0].img);
    assert.equal(await page.locator('.pics img').getAttribute('onerror'), null);
    await page.evaluate(() => document.querySelector('main').appendChild(zoomButton(window.LESSON.panels[0])));
    await page.locator('.zoombtn').evaluate(button => button.click());
    assert.equal(await page.locator('.zoom img').getAttribute('src'), lesson.panels[0].img);
    assert.equal(await page.locator('.zoom img').getAttribute('onerror'), null);
    assert.equal(await page.evaluate(() => window.__injected), false);
    console.log('PASS picture and zoom image attributes');

    lesson = fixture(); lesson.fill = { banks: [{ id: 'bank', items: [{ id: attribute, s: 'A <b>___</b> lives here.', a: ['bird'], pg: 1 }] }] };
    await show(lesson);
    assert.equal(await page.locator('.fsent b > button.blank').count(), 1, 'fill-in markup must keep formatting across a blank');
    assert.equal(await page.locator('button.blank').getAttribute('data-id'), attribute);
    assert.equal(await page.locator('button.blank').getAttribute('onfocus'), null);
    await page.locator('button.blank').focus();
    assert.equal(await page.evaluate(() => window.__injected), false);
    console.log('PASS fill-in IDs');

    const hostileClass = '___<img src=x onerror=window.__injected=true>';
    lesson = fixture(); lesson.fill = { banks: [{ id: 'bank', items: [{ id: 'f1', s: '<span class="' + hostileClass + '">A ___.</span>', a: ['one', 'two'], pg: 1 }] }] };
    await show(lesson, null);
    assert.equal(await page.evaluate(() => window.__injected), false, 'underscores in an HTML attribute must never become markup');
    assert.equal(await page.locator('.fsent img').count(), 0);
    assert.deepEqual(errors, ['Fill-in f1: answer count must match blanks in text nodes']);
    lesson.fill.banks[0].items[0].s = '<span class="' + hostileClass + '">A <b>___</b> and ___.</span>';
    await show(lesson);
    assert.equal(await page.locator('.fsent > span').getAttribute('class'), hostileClass);
    assert.equal(await page.locator('.fsent img').count(), 0);
    assert.equal(await page.locator('.fsent button.blank').count(), 2);
    assert.equal(await page.locator('.fsent b > button.blank').count(), 1);
    await page.locator('button.bankw').filter({ hasText: /^one$/ }).click();
    await page.locator('.fsent button.blank').nth(0).click();
    assert.equal(await page.locator('.fsent button.blank').nth(0).textContent(), 'one');
    assert.equal(await page.evaluate(() => window.__injected), false);
    console.log('PASS fill-in text-node replacement');


    lesson = fixture(); lesson.panels[0].sec = attribute; lesson.sections = { [attribute]: 'A section' };
    lesson.tryIt = [{ id: attribute, sec: attribute, title: 'Try', steps: [], look: 'Look', evidence: 'Book', pg: 1 }];
    await show(lesson);
    await page.locator('#here').click();
    assert.equal(await page.locator('.tsec').getAttribute('aria-controls'), 'tp-' + attribute);
    assert.equal(await page.locator('.tsec').getAttribute('onfocus'), null);
    assert.equal(await page.locator('#toc a').filter({ hasText: 'Try' }).getAttribute('href'), '#try-' + attribute);
    console.log('PASS contents attributes');
  } finally { await browser.close(); }
}

(async () => {
  if (mode !== 'template') testLoader();
  if (mode !== 'loader' && mode !== 'inline') await testTemplate();
  if (mode !== 'loader' && mode !== 'template') await testInlineMaps();
})().catch(error => { console.error(error); process.exit(1); });
