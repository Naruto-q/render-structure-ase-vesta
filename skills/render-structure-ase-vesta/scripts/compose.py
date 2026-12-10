#!/usr/bin/env python
"""Assemble top/side panels into a two-row figure with English captions.

Panels are labelled (a), (b), ... only.  What each letter means is printed in a
key at the bottom, one entry per column carrying both of its panel letters.
`label` is the chemistry (substrate, facet, adsorbate, site), never the input
file name.

Usage:
    python compose.py manifest.json [--out summary.png]

The manifest is JSON:

{
  "title": "Adsorption structures of CH3OH and NH2 on Ir",
  "subtitle": "Top row: view along c. Bottom row: view along a.",
  "top_suffix": "top view (along c)",
  "side_suffix": "side view (along a)",
  "columns": [
    {"label": "CH3OH on Ir(100), O-top site",
     "top": "figs/Ir100-CH3OH-O-1-1_top.png",
     "side": "figs/Ir100-CH3OH-O-1-1_side.png"}
  ],
  "legend": {"Ir": [201, 206, 114], "O": [255, 0, 0]},
  "layout": {"cell_width": 960, "gap": 36, "margin": 70,
             "top_height": 560, "side_height": 760}
}

Writes <stem>.png and <stem>.pdf (300 dpi).
"""
import argparse
import json
import os
import string
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

FONT_DIRS = [
    '/usr/share/fonts/truetype/dejavu', '/usr/share/fonts/dejavu',
    '/usr/local/share/fonts', os.path.expanduser('~/.local/share/fonts'),
    os.path.expanduser('~/Library/Fonts'), '/Library/Fonts',
    '/System/Library/Fonts/Supplemental',
    os.path.join(os.environ.get('WINDIR', 'C:/Windows'), 'Fonts'),
]
FONT_FILES = {True: ('DejaVuSans-Bold.ttf', 'arialbd.ttf', 'Arial Bold.ttf', 'arial.ttf'),
              False: ('DejaVuSans.ttf', 'arial.ttf', 'Arial.ttf')}


def load_font(size, bold=False):
    for d in FONT_DIRS:
        for name in FONT_FILES[bold]:
            p = os.path.join(d, name)
            if os.path.exists(p):
                try:
                    return ImageFont.truetype(p, size)
                except OSError:
                    pass
    try:
        return ImageFont.load_default(size)   # Pillow >= 10.1 keeps the size
    except TypeError:
        return ImageFont.load_default()


def trim_content(img, pad=10, pad_left=None, pad_top=None):
    """Crop the white frame a render leaves around the structure.

    Renders carry auto-bbox padding (1.18, or 1.5 when annotated) so distance
    labels have room; in a composite that reads as a panel floating in white and
    the (letter) marker ends up far from the structure.  Cropping to the ink
    keeps the panels tight; the extra left/top border is the home of the letter.

    The crop is NOT forced symmetric: the substrate (not the label box) sets the
    wide side of the silhouette, so re-centring on the ink shifts the substrate
    by only a few pixels, while a symmetric crop would waste the label margin on
    both sides and shrink the structure in the fixed-height cell.
    """
    diff = ImageChops.difference(img, Image.new('RGB', img.size, 'white'))
    box = diff.convert('L').point(lambda v: 255 if v > 6 else 0).getbbox()
    if not box:
        return img
    x0, y0, x1, y1 = box
    out = img.crop((max(0, x0 - pad), max(0, y0 - pad),
                    min(img.width, x1 + pad), min(img.height, y1 + pad)))
    pl = pad if pad_left is None else pad_left
    pt = pad if pad_top is None else pad_top
    canvas = Image.new('RGB', (out.width + pl + pad, out.height + pt + pad), 'white')
    canvas.paste(out, (pl, pt))
    return canvas


def wrap(text, font, max_w, probe):
    """Greedy word wrap that also breaks a single over-long token."""
    def w(s):
        return probe.textbbox((0, 0), s, font=font)[2]

    out, cur = [], ''
    for word in text.split():
        cand = f'{cur} {word}'.strip()
        if w(cand) <= max_w:
            cur = cand
            continue
        if cur:
            out.append(cur)
        if w(word) <= max_w:
            cur = word
        else:
            chunk = ''
            for ch in word:
                if chunk and w(chunk + ch) > max_w:
                    out.append(chunk)
                    chunk = ch
                else:
                    chunk += ch
            cur = chunk
    if cur:
        out.append(cur)
    return out or ['']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('manifest')
    ap.add_argument('--out', default=None)
    args = ap.parse_args()

    mf = Path(args.manifest).resolve()
    if not mf.exists():
        raise SystemExit(f'manifest not found: {mf}')
    m = json.loads(mf.read_text(encoding='utf-8'))
    base = mf.parent
    cols = m.get('columns') or []
    if not cols:
        raise SystemExit(f'{mf.name}: "columns" is missing or empty')
    for i, col in enumerate(cols):
        for k in ('top', 'side'):
            if k not in col:
                raise SystemExit(f'{mf.name}: column {i} has no "{k}" entry')
            if not (base / col[k]).exists():
                raise SystemExit(f'{mf.name}: column {i} {k} image not found: '
                                 f'{base / col[k]}')
    lay = m.get('layout', {})
    cell_w = lay.get('cell_width', 960)
    gap = lay.get('gap', 36)
    margin = lay.get('margin', 70)
    top_h = lay.get('top_height', 560)
    side_h = lay.get('side_height', 760)
    n = len(cols)

    title = m.get('title', '')
    subtitle = m.get('subtitle', '')
    top_suffix = m.get('top_suffix', 'top view')
    side_suffix = m.get('side_suffix', 'side view')
    letters = m.get('letters', string.ascii_lowercase)

    W = 2 * margin + n * cell_w + (n - 1) * gap

    fb50 = load_font(50, bold=True)
    fb27 = load_font(27, bold=True)
    fr29 = load_font(29)
    fr26 = load_font(26)
    probe = ImageDraw.Draw(Image.new('RGB', (1, 1)))

    # The panels carry only a letter.  What each letter stands for is spelled
    # out in the key at the bottom, one entry per column tagged with both of its
    # panel letters.  `label` must be the chemistry (substrate facet, adsorbate,
    # adsorption site), never the input file name.
    pairs = [f'({letters[i]}, {letters[n + i]})' for i in range(n)]
    indent = max(probe.textbbox((0, 0), p, font=fb27)[2] for p in pairs) + 14
    key = []
    for i, col in enumerate(cols):
        desc = (col.get('label') or '').strip()
        if not desc:
            raise SystemExit(f'{mf.name}: column {i} has no "label"; the bottom '
                             'key needs a description (chemistry, not a file name)')
        text = f'{desc} \u2014 {top_suffix}; {side_suffix}.'
        for k, ln in enumerate(wrap(text, fr26, W - 2 * margin - indent, probe)):
            key.append((pairs[i] if k == 0 else '', ln))

    imgs = [(trim_content(Image.open(base / col['top']).convert('RGB'),
                          pad_top=30, pad_left=38),
             trim_content(Image.open(base / col['side']).convert('RGB'),
                          pad_top=30, pad_left=38))
            for col in cols]

    # ONE scale for the whole figure.  Normalising every panel to the row height
    # on its own would give each structure a different px/A, so the atoms in one
    # column would come out larger than in the next and the panels would no
    # longer be comparable.  Render everything with the same --px-per-A and this
    # single factor preserves it.
    k = min([top_h / t.height for t, _ in imgs]
            + [side_h / s.height for _, s in imgs]
            + [cell_w / t.width for t, _ in imgs]
            + [cell_w / s.width for _, s in imgs])
    resized = []
    for i, (t, s) in enumerate(imgs):
        t = t.resize((max(1, round(t.width * k)), max(1, round(t.height * k))),
                     Image.LANCZOS)
        s = s.resize((max(1, round(s.width * k)), max(1, round(s.height * k))),
                     Image.LANCZOS)
        if i == 0:
            print(f'  common scale {k:.3f} from {imgs[0][0].size} '
                  f'(all panels keep the same A-to-pixel scale)')
        resized.append((t, s))
    top_row_h = max(t.height for t, _ in resized)
    side_row_h = max(s.height for _, s in resized)

    legend = m.get('legend') or {}
    # Panel letters live inside the pictures, so only the title row needs height.
    y1 = 250 if (title or subtitle) else 120
    y2 = y1 + top_row_h + 64
    key_lh = 40
    key_top = y2 + side_row_h + 26
    H = key_top + len(key) * key_lh + 26

    canvas = Image.new('RGB', (W, H), 'white')
    d = ImageDraw.Draw(canvas)

    if title:
        d.text((margin, 42), title, font=fb50, fill=(20, 20, 20))
    if subtitle:
        d.text((margin, 112), subtitle, font=fr29, fill=(95, 95, 95))

    if legend:
        items = list(legend)
        widths = []
        for lab in items:
            bb = d.textbbox((0, 0), lab, font=fr29)
            widths.append(44 + (bb[2] - bb[0]))
        x = W - margin - sum(widths) - 20 * (len(items) - 1)
        # With a title/subtitle the legend sits on the subtitle line.  Without
        # one it moves up into the empty strip above the first row.
        y = 96 if (title or subtitle) else 30
        text_right = 0
        if title:
            text_right = max(text_right,
                             margin + d.textbbox((0, 0), title, font=fb50)[2] + 40)
        if subtitle:
            text_right = max(text_right,
                             margin + d.textbbox((0, 0), subtitle, font=fr29)[2] + 40)
        if text_right > x:
            y = y1 - 100 if y1 > 200 else y + 54
        for lab, wi in zip(items, widths):
            r = 14
            c = tuple(legend[lab])
            d.ellipse([x, y, x + 2 * r, y + 2 * r], fill=c,
                      outline=(70, 70, 70), width=2)
            d.text((x + 2 * r + 12, y - 5), lab, font=fr29, fill=(40, 40, 40))
            x += wi + 20

    for i, (top, side) in enumerate(resized):
        x0 = margin + i * (cell_w + gap)
        cx = x0 + cell_w // 2

        # The letter sits in the top-left corner OF THE PICTURE (not centred
        # above the column): that is where the eye enters a panel, and it stays
        # put when the image is narrower than the cell.  Draw after the paste so
        # it lands on top of the whitespace the render already carries.
        tx = cx - top.width // 2
        ty = y1 + top_row_h - top.height
        # bottom-aligned inside the row: the substrate then sits at the same
        # height in every panel even when an adsorbate makes one crop taller
        canvas.paste(top, (tx, ty))
        d.text((tx + 6, ty + 2), f'({letters[i]})',
               font=fb27, fill=(25, 25, 25), anchor='la')

        sx = cx - side.width // 2
        sy = y2 + side_row_h - side.height
        canvas.paste(side, (sx, sy))
        d.text((sx + 6, sy + 2), f'({letters[n + i]})',
               font=fb27, fill=(25, 25, 25), anchor='la')

    # bottom key
    d.line([(margin, key_top - 18), (W - margin, key_top - 18)],
           fill=(215, 215, 215), width=2)
    y = key_top
    for pair, ln in key:
        x = margin
        if pair:
            d.text((x, y), pair, font=fb27, fill=(25, 25, 25))
            x += indent
        else:
            x += indent      # continuation lines align with the description
        d.text((x, y), ln, font=fr26, fill=(60, 60, 60))
        y += key_lh

    stem = Path(args.out) if args.out else (base / (mf.stem + '_summary.png'))
    png = stem.with_suffix('.png')
    pdf = stem.with_suffix('.pdf')
    canvas.save(png, dpi=(300, 300))
    canvas.save(pdf, 'PDF', resolution=300.0)
    print('wrote', png, canvas.size)
    print('wrote', pdf)


if __name__ == '__main__':
    main()
