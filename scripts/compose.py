#!/usr/bin/env python
"""Assemble top/side panels into a two-row figure with English captions.

Usage:
    python compose.py manifest.json [--out summary.png]

The manifest is JSON:

{
  "title": "Adsorption structures of CH3OH and NH2 on Ir",
  "subtitle": "Top row: view along c. Bottom row: view along a.",
  "caption": "Cell edges are VESTA defaults.",
  "top_suffix": "top view (along c)",
  "side_suffix": "side view (along a)",
  "columns": [
    {"label": "Ir100-CH3OH-O-1-1",
     "top": "figs/Ir100-CH3OH-O-1-1_top.png",
     "side": "figs/Ir100-CH3OH-O-1-1_left.png"}
  ],
  "legend": {"Ir": [201, 206, 114], "O": [255, 0, 0]},
  "layout": {"cell_width": 960, "gap": 36, "margin": 70,
             "top_height": 560, "side_height": 760}
}

Writes <stem>.png and <stem>.pdf (300 dpi).
"""
import argparse
import json
import string
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FB = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
FR = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'


def load_font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('manifest')
    ap.add_argument('--out', default=None)
    args = ap.parse_args()

    mf = Path(args.manifest).resolve()
    m = json.loads(mf.read_text())
    base = mf.parent
    cols = m['columns']
    lay = m.get('layout', {})
    cell_w = lay.get('cell_width', 960)
    gap = lay.get('gap', 36)
    margin = lay.get('margin', 70)
    top_h = lay.get('top_height', 560)
    side_h = lay.get('side_height', 760)
    n = len(cols)

    title = m.get('title', '')
    subtitle = m.get('subtitle', '')
    caption = m.get('caption', '')
    top_suffix = m.get('top_suffix', 'top view')
    side_suffix = m.get('side_suffix', 'side view')
    letters = m.get('letters', string.ascii_lowercase)

    W = 2 * margin + n * cell_w + (n - 1) * gap
    y1 = 250 if title or subtitle else 120
    y2 = y1 + top_h + 110
    H = y2 + side_h + (80 if caption else 40)

    canvas = Image.new('RGB', (W, H), 'white')
    d = ImageDraw.Draw(canvas)
    fb50 = load_font(FB, 50)
    fb27 = load_font(FB, 27)
    fr29 = load_font(FR, 29)
    fr26 = load_font(FR, 26)

    if title:
        d.text((margin, 42), title, font=fb50, fill=(20, 20, 20))
    if subtitle:
        d.text((margin, 112), subtitle, font=fr29, fill=(95, 95, 95))

    legend = m.get('legend') or {}
    if legend:
        items = list(legend)
        widths = []
        for lab in items:
            bb = d.textbbox((0, 0), lab, font=fr29)
            widths.append(44 + (bb[2] - bb[0]))
        x = W - margin - sum(widths) - 20 * (len(items) - 1)
        y = 96
        for lab, wi in zip(items, widths):
            r = 14
            c = tuple(legend[lab])
            d.ellipse([x, y, x + 2 * r, y + 2 * r], fill=c,
                      outline=(70, 70, 70), width=2)
            d.text((x + 2 * r + 12, y - 5), lab, font=fr29, fill=(40, 40, 40))
            x += wi + 20

    for i, col in enumerate(cols):
        x0 = margin + i * (cell_w + gap)
        cx = x0 + cell_w // 2
        label = col.get('label', '')

        top = Image.open(base / col['top']).convert('RGB')
        tw = int(round(top.width * top_h / top.height))
        top = top.resize((tw, top_h), Image.LANCZOS)
        canvas.paste(top, (cx - tw // 2, y1))
        d.text((cx, y1 - 28), f'({letters[i]}) {label}, {top_suffix}',
               font=fb27, fill=(25, 25, 25), anchor='ms')

        side = Image.open(base / col['side']).convert('RGB')
        sw = int(round(side.width * side_h / side.height))
        side = side.resize((sw, side_h), Image.LANCZOS)
        canvas.paste(side, (cx - sw // 2, y2))
        d.text((cx, y2 - 28), f'({letters[n + i]}) {label}, {side_suffix}',
               font=fb27, fill=(25, 25, 25), anchor='ms')

    if caption:
        d.text((margin, H - 52), caption, font=fr26, fill=(95, 95, 95))

    stem = Path(args.out) if args.out else (base / (mf.stem + '_summary.png'))
    png = stem.with_suffix('.png')
    pdf = stem.with_suffix('.pdf')
    canvas.save(png, dpi=(300, 300))
    canvas.save(pdf, 'PDF', resolution=300.0)
    print('wrote', png, canvas.size)
    print('wrote', pdf)


if __name__ == '__main__':
    main()
