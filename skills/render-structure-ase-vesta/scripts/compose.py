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

The element legend is a vertical stack in the bottom-right corner: swatch and
symbol on one row per element, bottom-aligned inside the key area.  The key text
is wrapped short enough to leave that column empty, so neither ever collides.

Writes <stem>.png and <stem>.pdf (300 dpi).
"""
import argparse
import json
import os
import re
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


FORMULA = re.compile(r'(?<![A-Za-z0-9])'
                     r'((?:[A-Z][a-z]?\d*)+(?:\([0-9A-Za-z]+\))?)'
                     r'(?![A-Za-z0-9])')


def chem_runs(text):
    """Split text into (segment, is_subscript) runs for chemical formulae.

    A digit that belongs to a formula is a subscript (CH3OH -> CH<sub>3</sub>OH,
    Ti3C2 -> Ti<sub>3</sub>C<sub>2</sub>), but the numbers of a facet index stay
    on the baseline: Ir(100), Pd(111). Digits in ordinary prose ("2.05 A",
    "0.25 ML") are left alone because the token does not start with an element
    symbol.
    """
    runs, pos = [], 0
    for m in FORMULA.finditer(text):
        tok = m.group(1)
        if not any(ch.isdigit() for ch in tok):
            continue
        runs.append((text[pos:m.start()], False))
        buf, depth = '', 0
        for ch in tok:
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
            if ch.isdigit() and depth == 0:
                if buf:
                    runs.append((buf, False))
                    buf = ''
                runs.append((ch, True))
            else:
                buf += ch
        if buf:
            runs.append((buf, False))
        pos = m.end()
    runs.append((text[pos:], False))
    return [(t, s) for t, s in runs if t]


def rich_text(d, x, y, text, font, sub_font, fill, sub_dy):
    """Draw `text` with formula digits as subscripts; returns the end x."""
    for seg, sub in chem_runs(text):
        f = sub_font if sub else font
        d.text((x, y + (sub_dy if sub else 0)), seg, font=f, fill=fill)
        x += d.textlength(seg, font=f)
    return x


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
    sub26 = load_font(18)     # formula subscripts, key text
    sub29 = load_font(20)     # formula subscripts, subtitle / legend
    sub50 = load_font(34)     # formula subscripts, title
    probe = ImageDraw.Draw(Image.new('RGB', (1, 1)))

    # Legend geometry first: it is a vertical stack above the rule, at the right
    # edge, so the band it needs is subtracted from the figure height.
    legend = m.get('legend') or {}
    l_items = list(legend)
    L_SW = 28           # swatch diameter
    L_GAP = 14          # swatch -> symbol
    L_ROW = 42          # one element per row
    if l_items:
        l_text_w = max(probe.textbbox((0, 0), lab, font=fr29)[2] for lab in l_items)
        legend_w = L_SW + L_GAP + l_text_w
        legend_h = len(l_items) * L_ROW
    else:
        legend_w = legend_h = 0

    pairs = [f'({letters[i]}, {letters[n + i]})' for i in range(n)]
    indent = max(probe.textbbox((0, 0), p, font=fb27)[2] for p in pairs) + 14
    key = []
    key_w = W - 2 * margin - indent
    for i, col in enumerate(cols):
        desc = (col.get('label') or '').strip()
        if not desc:
            raise SystemExit(f'{mf.name}: column {i} has no "label"; the bottom '
                             'key needs a description (chemistry, not a file name)')
        text = f'{desc} \u2014 {top_suffix}; {side_suffix}.'
        for k, ln in enumerate(wrap(text, fr26, key_w, probe)):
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

    # Panel letters live inside the pictures and the legend sits above the rule,
    # so the top strip only has to hold a title/subtitle when there is one.
    y1 = 250 if (title or subtitle) else 60
    y2 = y1 + top_row_h + 64
    key_lh = 40
    side_bottom = y2 + side_row_h
    # A band between the bottom row and the rule holds the legend stack, so the
    # swatches never sit inside the letter-key text block.
    rule_y = side_bottom + 26 + (legend_h + 18 if l_items else 0)
    key_top = rule_y + 28
    H = key_top + len(key) * key_lh + 20

    canvas = Image.new('RGB', (W, H), 'white')
    d = ImageDraw.Draw(canvas)

    if title:
        rich_text(d, margin, 42, title, fb50, sub50, (20, 20, 20), 14)
    if subtitle:
        rich_text(d, margin, 112, subtitle, fr29, sub29, (95, 95, 95), 8)

    if l_items:
        # vertical stack, right edge, bottom-aligned to the rule
        lx = W - margin - legend_w
        ly = rule_y - 12 - legend_h
        for j, lab in enumerate(l_items):
            y = ly + j * L_ROW
            d.ellipse([lx, y, lx + L_SW, y + L_SW], fill=tuple(legend[lab]),
                      outline=(70, 70, 70), width=2)
            d.text((lx + L_SW + L_GAP, y + L_SW // 2), lab, font=fr29,
                   fill=(40, 40, 40), anchor='lm')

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
        # white halo: trim_content keeps only ~30 px of padding, and a slab
        # that reaches its own corner puts the letter straight onto an atom
        d.text((tx + 6, ty + 2), f'({letters[i]})',
               font=fb27, fill=(25, 25, 25), anchor='la',
               stroke_width=5, stroke_fill='white')

        sx = cx - side.width // 2
        sy = y2 + side_row_h - side.height
        canvas.paste(side, (sx, sy))
        d.text((sx + 6, sy + 2), f'({letters[n + i]})',
               font=fb27, fill=(25, 25, 25), anchor='la',
               stroke_width=5, stroke_fill='white')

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
        rich_text(d, x, y, ln, fr26, sub26, (60, 60, 60), 7)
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
