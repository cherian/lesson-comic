#!/usr/bin/env python3
"""svglib.py: small helpers for hand-built science diagrams (16:9, 1600x900). Used by work/chNN/diagrams.py.
Rules this library enforces by construction: every wave is an exact cosine (crests at known x), every label is plain SVG text
(never AI-drawn), the top ~30% of the frame is left calm so speech bubbles never cover the diagram, and animations are CSS-only
(they run inside <img>), loop seamlessly, and stop under prefers-reduced-motion."""
import math

W, H = 1600, 900
INK, RED, GOLD, BLUE, DEEP, SKY1, SKY2, GREEN, MAG = '#1f2f3d', '#d1432f', '#f1b52f', '#4fa8dc', '#2f84b8', '#eef7fc', '#d3eaf7', '#3f9a5b', '#d6247f'
FONT = 'system-ui,-apple-system,"Segoe UI",Roboto,sans-serif'


def f(n): return ('%.1f' % n).rstrip('0').rstrip('.')


def head(extra_css='', bg=True):
    css = (f'.t{{font:700 56px {FONT};fill:{INK};paint-order:stroke;stroke:#fff;stroke-width:12px;stroke-linejoin:round}}'
           f'.tr{{fill:{RED}}}.tm{{font-size:48px;font-weight:600;fill:#2c4256}}.ts{{font-size:46px;font-weight:600;fill:#2c4256}}.tb{{font-size:84px}}'
           f'.mid{{text-anchor:middle}}.end{{text-anchor:end}}'
           f'.dim{{stroke:{RED};stroke-width:7;fill:none;stroke-linecap:round}}.dimh{{fill:{RED}}}'
           f'.guide{{stroke:#5b6f80;stroke-width:4;stroke-dasharray:14 12;fill:none}}'
           f'.wl{{fill:none;stroke:{DEEP};stroke-width:10;stroke-linejoin:round;stroke-linecap:round}}'
           f'.wb{{fill:{BLUE};opacity:.55}}.dot{{fill:{RED};stroke:#fff;stroke-width:6}}'
           '@media (prefers-reduced-motion:reduce){*{animation:none!important}}' + extra_css)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
           f'<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{SKY1}"/><stop offset="1" stop-color="{SKY2}"/></linearGradient></defs>',
           f'<style>{css}</style>']
    if bg: out.append(f'<rect width="{W}" height="{H}" fill="url(#sky)"/>')
    return out


def tail(out): return '\n'.join(out + ['</svg>']) + '\n'


def text(x, y, s, cls='', anchor=None, size=None):
    c = ('t ' + cls).strip() + (f' {anchor}' if anchor else '')
    st = f' style="font-size:{size}px"' if size else ''
    return f'<text x="{f(x)}" y="{f(y)}" class="{c}"{st}>{s}</text>'


def cosy(x, base, A, lam, xc): return base - A * math.cos(2 * math.pi * (x - xc) / lam)


def pts(x0, x1, base, A, lam, xc, step=8):
    p, x = [], x0
    while x <= x1 + 0.01:
        p.append((x, cosy(x, base, A, lam, xc))); x += step
    return p


def d_line(p): return 'M' + 'L'.join(f'{f(x)},{f(y)}' for x, y in p)


def wave(base, A, lam, xc, x0=0, x1=W, fill_to=H, cls_line='wl', fill=True, step=8):
    """Returns SVG for a wave line (and the water under it). Crests at xc + k*lam."""
    p = pts(x0, x1, base, A, lam, xc, step); out = []
    if fill: out.append(f'<path class="wb" d="{d_line(p)}L{f(x1)},{fill_to}L{f(x0)},{fill_to}Z"/>')
    out.append(f'<path class="{cls_line}" d="{d_line(p)}"/>')
    return '\n'.join(out)


def arrow_h(x1, x2, y, both=True, head_len=26, cls='dim'):
    d = 1 if x2 >= x1 else -1
    s = f'<line class="{cls}" x1="{f(x1)}" y1="{f(y)}" x2="{f(x2)}" y2="{f(y)}"/>'
    s += f'<path class="dimh" d="M{f(x2)},{f(y)}l{-d * head_len},-{head_len * .6:.0f}v{head_len * 1.2:.0f}z"/>'
    if both: s += f'<path class="dimh" d="M{f(x1)},{f(y)}l{d * head_len},-{head_len * .6:.0f}v{head_len * 1.2:.0f}z"/>'
    return s


def arrow_v(x, y1, y2, both=True, head_len=26, cls='dim'):
    d = 1 if y2 >= y1 else -1
    s = f'<line class="{cls}" x1="{f(x)}" y1="{f(y1)}" x2="{f(x)}" y2="{f(y2)}"/>'
    s += f'<path class="dimh" d="M{f(x)},{f(y2)}l-{head_len * .6:.0f},{-d * head_len}h{head_len * 1.2:.0f}z"/>'
    if both: s += f'<path class="dimh" d="M{f(x)},{f(y1)}l-{head_len * .6:.0f},{d * head_len}h{head_len * 1.2:.0f}z"/>'
    return s


def dot(x, y, r=14, cls='dot'): return f'<circle class="{cls}" cx="{f(x)}" cy="{f(y)}" r="{r}"/>'


def guide_h(y, x0=0, x1=W): return f'<line class="guide" x1="{f(x0)}" y1="{f(y)}" x2="{f(x1)}" y2="{f(y)}"/>'


def guide_v(x, y0, y1): return f'<line class="guide" x1="{f(x)}" y1="{f(y0)}" x2="{f(x)}" y2="{f(y1)}"/>'


def boat(cx, cy, s=1.0):
    """A small boat (hull + cabin), centered on cx with its bottom at cy."""
    return (f'<g transform="translate({f(cx)},{f(cy)}) scale({s})">'
            f'<path d="M-110,-10 L110,-10 L80,40 L-80,40Z" fill="#fff" stroke="{INK}" stroke-width="6" stroke-linejoin="round" transform="translate(0,-40)"/>'
            f'<rect x="-30" y="-100" width="70" height="50" rx="6" fill="{RED}" stroke="{INK}" stroke-width="6"/>'
            f'<rect x="-14" y="-88" width="38" height="22" rx="3" fill="#cfe8f6"/></g>')


def buoy(cx, cy, r=34):
    return (f'<g transform="translate({f(cx)},{f(cy)})"><circle r="{r}" fill="{RED}" stroke="{INK}" stroke-width="6"/>'
            f'<path d="M-{r - 4},-6 H{r - 4}" stroke="#fff" stroke-width="12"/></g>')


def post(x, y_top=260, y_bot=H - 40, flag=True):
    s = f'<rect x="{f(x - 9)}" y="{y_top}" width="18" height="{y_bot - y_top}" rx="6" fill="{INK}"/>'
    if flag: s += f'<path d="M{f(x + 9)},{y_top + 4}l90,32l-90,32z" fill="{GOLD}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'
    return s


def graph_box(x, y, w, h, A, ncrest, label=None, ticks=True, xc_frac=0.0):
    """A 'wave line' graph in the style of the Reader's figures: white box, tick marks, magenta line. Crest count = ncrest.
    The wave starts mid-line (zero crossing, rising) like the book's figures; returns (svg, geometry)."""
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fff" stroke="{INK}" stroke-width="5" rx="4"/>']
    if ticks:
        for i in range(1, 36):
            tx = x + i * w / 36
            out.append(f'<line x1="{f(tx)}" y1="{y + h}" x2="{f(tx)}" y2="{y + h - (14 if i % 3 else 22)}" stroke="#7a8a96" stroke-width="3"/>')
        for i in range(1, 9):
            ty = y + i * h / 9
            out.append(f'<line x1="{x}" y1="{f(ty)}" x2="{x + (14 if i % 2 else 22)}" y2="{f(ty)}" stroke="#7a8a96" stroke-width="3"/>')
    lam = w * 0.96 / ncrest; mid = y + h / 2
    p = [(x + 8 + i, mid + A * math.sin(2 * math.pi * i / lam)) for i in range(0, int(w * 0.96))]
    out.append(f'<path d="{d_line(p[::4])}" fill="none" stroke="{MAG}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>')
    out.append(f'<path d="M{x + w + 6},{mid}h46l-6,-12m6,12l-6,12" fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>')
    return '\n'.join(out), dict(mid=mid, lam=lam, A=A)


def duck(cx, cy, s=1.0):
    """A rubber duck (a plain floating object). cy is the center of the body; the body bottom is cy + 38*s."""
    return (f'<g transform="translate({f(cx)},{f(cy)}) scale({s})">'
            f'<ellipse cx="0" cy="0" rx="62" ry="38" fill="#f6d24a" stroke="{INK}" stroke-width="6"/>'
            f'<path d="M-56,-4 Q-86,-30 -70,-52 Q-48,-36 -30,-34Z" fill="#f6d24a" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>'
            f'<circle cx="36" cy="-44" r="28" fill="#f6d24a" stroke="{INK}" stroke-width="6"/>'
            f'<path d="M58,-44 L90,-36 L58,-28Z" fill="#f28c28" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'
            f'<circle cx="44" cy="-52" r="5" fill="{INK}"/></g>')
