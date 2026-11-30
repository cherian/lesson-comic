// Loads Playwright whether or not NODE_PATH is set (global install is the usual case).
const path = require('path'), cp = require('child_process'), fs = require('fs');
function loadPlaywright() {
  const tried = [];
  const roots = [];
  try { roots.push(cp.execSync('npm root -g', { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim()); } catch (e) {}
  roots.push('/usr/local/lib/node_modules', '/opt/homebrew/lib/node_modules', path.join(__dirname, 'node_modules'));
  try { for (const d of fs.readdirSync(path.join(process.env.HOME, '.npm/_npx'))) roots.push(path.join(process.env.HOME, '.npm/_npx', d, 'node_modules')); } catch (e) {}
  try { return require('playwright'); } catch (e) { tried.push('require("playwright")'); }
  for (const r of roots) { const p = path.join(r, 'playwright'); try { if (fs.existsSync(p)) return require(p); } catch (e) {} tried.push(p); }
  console.error('Playwright not found. Tried:\n  ' + tried.join('\n  ') + '\nInstall it: npm i -g playwright && npx playwright install chromium');
  process.exit(2);
}
// Reads <chapter>/data.js (window.LESSON = {...};) and merges work/chNN/maps.pins.json like build-page.py does.
function loadLesson(chapterDir) {
  const code = fs.readFileSync(path.join(chapterDir, 'data.js'), 'utf8');
  const match = /^\s*window\.LESSON\s*=\s*([\s\S]*?)\s*;\s*$/.exec(code);
  if (!match) throw new Error('data.js must contain only window.LESSON = <JSON>;');
  const L = JSON.parse(match[1]);
  if (!L || typeof L !== 'object' || Array.isArray(L)) throw new Error('window.LESSON must be a JSON object');
  const nn = path.basename(chapterDir).slice(0, 4);
  const mp = path.join(path.dirname(chapterDir), 'work', nn, 'maps.pins.json');
  if (fs.existsSync(mp)) L.maps = JSON.parse(fs.readFileSync(mp, 'utf8'));
  return L;
}
module.exports = { playwright: loadPlaywright(), loadLesson };
