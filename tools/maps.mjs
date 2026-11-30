// usage: node maps.mjs <chapter-dir>
// Reads <unit>/work/chNN/maps.json (array of map configs) + assets/<medallion>.b64, writes <chapter>/<name>.svg
// and <unit>/work/chNN/maps.pins.json. Real coastlines/borders come from Natural Earth (world-atlas, public domain).
// Shaded regions ("outline") are approximate and must follow the BOOK's wording, never memory.
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
import * as topo from 'topojson-client';
import { geoConicConformal, geoPath } from 'd3-geo';

const here = path.dirname(fileURLToPath(import.meta.url));
const chapterDir = path.resolve(process.argv[2]); const unitDir = path.dirname(chapterDir);
const nn = path.basename(chapterDir).slice(0, 4); const work = path.join(unitDir, 'work', nn);
const cfgs = JSON.parse(fs.readFileSync(path.join(work, 'maps.json'), 'utf8'));
const world = JSON.parse(fs.readFileSync(path.join(here, 'node_modules/world-atlas/countries-50m.json'), 'utf8'));
const land = topo.merge(world, world.objects.countries.geometries);
const borders = topo.mesh(world, world.objects.countries, (a, b) => a !== b);

const W = 1600, H = 900, TOP = 200;          // top 200 px = open sea reserved for speech bubbles
const SEA = '#a9bcc2', LAND = '#ecdcb4', INK = '#3a2c1a';
const cw = r => { let a = 0; for (let i = 0; i < r.length - 1; i++) a += (r[i + 1][0] - r[i][0]) * (r[i + 1][1] + r[i][1]); return a > 0 ? r : r.slice().reverse(); };
const closed = r => (r[0][0] === r.at(-1)[0] && r[0][1] === r.at(-1)[1]) ? r : [...r, r[0]];
const pinsOut = {};
const xml = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

for (const c of cfgs) {
  const [w, s, e, n] = c.bbox;
  const proj = geoConicConformal().parallels(c.parallels).rotate(c.rotate)
    .fitExtent([[10, TOP + 10], [W - 10, H - 10]], { type: 'Polygon', coordinates: [cw([[w, s], [e, s], [e, n], [w, n], [w, s]])] })
    .clipExtent([[0, TOP], [W, H]]);
  const path_ = geoPath(proj);
  const outline = { type: 'Polygon', coordinates: [cw(closed(c.outline))] };
  const labels = (c.labels || []).map(l => `<text x="${l.x}" y="${l.y}" class="${xml(l.cls)}" ${l.rot ? `transform="rotate(${Number(l.rot)} ${Number(l.x)} ${Number(l.y)})"` : ''}>${xml(l.t)}</text>`).join('\n');
  const rivers = (c.rivers || []).map(r => `<path d="${path_({ type: 'LineString', coordinates: r })}" fill="none" stroke="#2f6f94" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>`).join('\n');
  const [mx, my, mr] = c.medPos;
  const med = fs.readFileSync(path.join(work, 'assets', c.medallion + '.b64'), 'utf8').trim();
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">
<defs>
  <clipPath id="landclip"><path d="${path_(land)}"/></clipPath>
  <clipPath id="med"><circle cx="${mx}" cy="${my}" r="${mr}"/></clipPath>
  <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c9d6d9"/><stop offset="1" stop-color="${SEA}"/></linearGradient>
  <style>
    text{font-family:Georgia,"Iowan Old Style",serif;text-anchor:middle}
    .sea{font-style:italic;font-size:40px;fill:#3d6273;letter-spacing:3px}
    .sea.sm{font-size:30px;letter-spacing:2px}
    .riv{font-style:italic;font-size:30px;fill:#1f5578}
    .cty.sm{font-size:30px;letter-spacing:5px}
    .cty.xs{font-size:25px;letter-spacing:3px}
    .cty{font-weight:700;font-size:38px;fill:#5a4528;letter-spacing:8px;opacity:.85}
  </style>
</defs>
<rect width="${W}" height="${H}" fill="url(#sky)"/>
<rect y="${TOP}" width="${W}" height="${H - TOP}" fill="${SEA}"/>
<path d="${path_(land)}" fill="${LAND}" stroke="${INK}" stroke-width="2.2" stroke-linejoin="round"/>
<path d="${path_(borders)}" fill="none" stroke="#8a6d3b" stroke-width="1.4" stroke-dasharray="6 4" opacity=".75"/>
<g clip-path="url(#landclip)"><path d="${path_(outline)}" fill="rgba(140,47,31,.30)" stroke="#8c2f1f" stroke-width="4" stroke-dasharray="14 8"/></g>
${rivers}
${labels}
<rect y="${TOP}" width="${W}" height="${H - TOP}" fill="none" stroke="${INK}" stroke-width="5"/>
<line x1="0" y1="${TOP}" x2="${W}" y2="${TOP}" stroke="${INK}" stroke-width="5"/>
<circle cx="${mx}" cy="${my}" r="${mr + 7}" fill="#f4e7c3" stroke="${INK}" stroke-width="5"/>
<image href="data:image/png;base64,${med}" x="${mx - mr}" y="${my - mr}" width="${mr * 2}" height="${mr * 2}" clip-path="url(#med)" preserveAspectRatio="xMidYMid slice"/>
</svg>`;
  fs.writeFileSync(path.join(chapterDir, c.name + '.svg'), svg);
  // pins in the 160x90 units the page overlays use
  pinsOut[c.key] = { title: c.title, pins: c.pins.map(p => { const [x, y] = proj([p.lon, p.lat]); return [p.n, Math.round(x / 10 * 10) / 10, Math.round(y / 10 * 10) / 10, p.text, !!p.cap]; }) };
  console.log('wrote', c.name + '.svg');
}
fs.writeFileSync(path.join(work, 'maps.pins.json'), JSON.stringify(pinsOut, null, 1));
console.log('wrote maps.pins.json');
