#!/usr/bin/env python3
"""sheets.py <dir> <width>: builds sheet-<width>-N.png (2x2 contact sheets) from cNN-<width>.png files."""
import glob, os, sys
from PIL import Image
d, w = sys.argv[1], sys.argv[2]; fs = sorted(glob.glob(os.path.join(d, f'c*-{w}.png'))); W = 760
for gi in range(0, len(fs), 4):
    ims = [Image.open(f).convert('RGB') for f in fs[gi:gi + 4]]; ims = [i.resize((W, int(i.height * W / i.width))) for i in ims]; H = max(i.height for i in ims)
    sh = Image.new('RGB', (W * 2 + 6, H * ((len(ims) + 1) // 2) + 6), 'white')
    for i, im in enumerate(ims): sh.paste(im, ((i % 2) * (W + 6), (i // 2) * (H + 6)))
    sh.save(os.path.join(d, f'sheet-{w}-{gi // 4 + 1}.png'))
print('wrote', (len(fs) + 3) // 4, 'contact sheet(s) in', d)
