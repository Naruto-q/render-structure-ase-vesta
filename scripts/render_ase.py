#!/usr/bin/env python
"""Render structure figures with ASE + POV-Ray in Jmol/CPK style.

Examples
--------
  python render_ase.py POSCAR --out figs
  python render_ase.py ./structures --out figs --views top side
  python render_ase.py POSCAR --out figs --annotate --anchor O --cutoff 2.6
  python render_ase.py POSCAR --out figs --bonds intra --side-axis a

Outputs <stem>_top.png and <stem>_side.png (white background, orthographic).
"""
import argparse
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ase.data import atomic_numbers, covalent_radii
from ase.data.colors import jmol_colors
from ase.io import read
from ase.io.pov import POVRAY
from ase.io.utils import PlottingVariables

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
FONT_REG = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'

# CPK / Jmol colours and a space-filling radius set that keeps the molecule
# connected without drawing any bonds.
RADII = {'H': 0.54, 'C': 0.77, 'N': 0.70, 'O': 0.68, 'S': 0.88,
         'F': 0.60, 'Cl': 0.90, 'Br': 1.00, 'I': 1.10}
ORG = {'H', 'C', 'N', 'O', 'S', 'F', 'Cl', 'Br', 'I'}

TOP = np.eye(3)
# view along a (camera on -a, c up): image axes x=-b? see docs
SIDE_A = np.array([[0.0, 0.0, -1.0],
                   [-1.0, 0.0, 0.0],
                   [0.0, 1.0, 0.0]])
# view along b (camera on -b, c up)
SIDE_B = np.array([[1.0, 0.0, -0.5],
                   [0.0, 0.0, 0.8660254037844386],
                   [0.0, 1.0, 0.0]])


def find_inputs(arg):
    p = Path(arg)
    if p.is_dir():
        files = sorted(f for f in p.iterdir() if f.is_file())
    else:
        files = [p]
    if not files:
        sys.exit(f'no input files in {arg}')
    return files


def read_structure(path):
    last = None
    for fmt in ('vasp', 'cif', 'xyz', 'poscar'):
        try:
            return read(str(path), format=fmt)
        except Exception as exc:  # noqa: BLE001 - try the next format
            last = exc
    raise SystemExit(f'cannot read {path}: {last}')


def radius_of(symbol):
    if symbol in RADII:
        return RADII[symbol]
    z = atomic_numbers.get(symbol)
    if z is None:
        return 0.8
    return 0.75 * float(covalent_radii[z])


def anchor_index(atoms, anchor):
    syms = atoms.get_chemical_symbols()
    if anchor and anchor != 'auto':
        for i, s in enumerate(syms):
            if s == anchor:
                return i
        raise SystemExit(f'anchor element {anchor} not found')
    # the lowest (smallest z) atom that is not a metal / support atom
    cand = [i for i, s in enumerate(syms) if s in ORG]
    if not cand:
        raise SystemExit('no H/C/N/O/S atom found; pass --anchor')
    return min(cand, key=lambda i: atoms.positions[i, 2])


def surface_pairs(atoms, anchor, cutoff):
    syms = atoms.get_chemical_symbols()
    z = atoms.positions[anchor]
    out = []
    for j, s in enumerate(syms):
        if s in ORG:
            continue
        dv = atoms.positions[j] - z
        # minimum image in the surface plane
        try:
            frac = np.linalg.solve(atoms.cell[:2, :2].T, dv[:2])
        except np.linalg.LinAlgError:
            frac = dv[:2]
        frac -= np.round(frac)
        dv = dv.copy()
        dv[:2] = frac @ atoms.cell[:2, :2]
        d = float(np.linalg.norm(dv))
        if d < cutoff:
            out.append((j, d, s))
    out.sort(key=lambda x: x[1])
    return out


def intramolecular_bonds(atoms, cutoff=1.8):
    syms = atoms.get_chemical_symbols()
    out = set()
    for a in range(len(atoms)):
        if syms[a] not in ORG:
            continue
        for b in range(a + 1, len(atoms)):
            if syms[b] not in ORG:
                continue
            if atoms.get_distance(a, b, mic=True) < cutoff:
                out.add((a, b))
    return sorted(out)


def make_scene(atoms, rotation, width, outdir, tag, bonds):
    syms = atoms.get_chemical_symbols()
    radii = np.array([radius_of(s) for s in syms])
    colors = np.array([jmol_colors[min(atomic_numbers[s], 118)]
                       for s in syms])
    pv = PlottingVariables(atoms, rotation=rotation, show_unit_cell=0,
                           scale=1.0, radii=radii, auto_bbox_size=1.18)
    pov = POVRAY.from_PlottingVariables(
        pv, colors=colors, bondatoms=bonds, bondlinewidth=0.075,
        textures=['jmol'] * len(atoms), background='White',
        transparent=False, canvas_width=width,
        camera_type='orthographic', camera_dist=50.0)
    pov.canvas_height = int(round(width * pv.h / pv.w))
    cwd = os.getcwd()
    outdir.mkdir(parents=True, exist_ok=True)
    os.chdir(outdir)
    try:
        inputs = pov.write(tag + '.pov')
        png = Path(inputs.render())
    finally:
        os.chdir(cwd)
    return pov, png


def project(pov):
    W, H = pov.canvas_width, pov.canvas_height
    w, h = pov.image_width, pov.image_height
    p = pov.positions
    return np.column_stack([W * (0.5 + p[:, 0] / w),
                            H * (0.5 - p[:, 1] / h)])


def dashed(d, p1, p2, fill, width, dash, gap):
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    v = p2 - p1
    L = float(np.hypot(*v))
    if L < 1e-9:
        return
    u = v / L
    t = 0.0
    while t < L:
        e = min(t + dash, L)
        d.line([tuple(p1 + u * t), tuple(p1 + u * e)], fill=fill, width=width)
        t = e + gap


def box_penalty(box, disks, boxes, edge, W, H, corridors=()):
    x0, y0, x1, y1 = box
    cost = 0.0
    for cx, cy, r, wgt in disks:
        dx = max(x0 - cx, 0.0, cx - x1)
        dy = max(y0 - cy, 0.0, cy - y1)
        pen = r - np.hypot(dx, dy)
        if pen > 0:
            cost += wgt * (pen / r) ** 2
    for b in boxes:
        ox = min(x1, b[2]) - max(x0, b[0])
        oy = min(y1, b[3]) - max(y0, b[1])
        if ox > 0 and oy > 0:
            cost += 4.0 * ox * oy / 1000.0
    cost += 4.0 * max(0.0, edge - x0) + 4.0 * max(0.0, x1 - (W - edge))
    cost += 4.0 * max(0.0, edge - y0) + 4.0 * max(0.0, y1 - (H - edge))
    for (ax, ay), (bx, by), rad in corridors:
        for t in np.linspace(0, 1, 21):
            sx, sy = ax + (bx - ax) * t, ay + (by - ay) * t
            dx = max(x0 - sx, 0.0, sx - x1)
            dy = max(y0 - sy, 0.0, sy - y1)
            if dx * dx + dy * dy < rad * rad:
                cost += 6.0
                break
    return cost


def place_label(d, text, font, target, disks, boxes, W, H, ss, corridors=()):
    bb = d.textbbox((0, 0), text, font=font)
    pad = 14 * ss
    w, h = (bb[2] - bb[0]) + 2 * pad, (bb[3] - bb[1]) + 2 * pad
    hh = h + 18 * ss
    tx, ty = target
    best = None
    for dd in (0.9, 1.3, 1.8, 2.4, 3.0, 3.6):
        for ang in range(0, 360, 45):
            a = np.radians(ang)
            dx, dy = np.cos(a) * dd * hh, np.sin(a) * dd * hh
            box = np.array([tx + dx - w / 2, ty + dy - h / 2,
                            tx + dx + w / 2, ty + dy + h / 2])
            c = box_penalty(box, disks, boxes, 16 * ss, W, H, corridors)
            c += 0.08 * np.hypot(dx, dy) / hh
            if best is None or c < best[0]:
                best = (c, box)
    box = best[1]
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0, y0, x1, y1], radius=10 * ss, fill=(255, 255, 255, 235),
                        outline=(25, 25, 25, 255), width=2 * ss)
    d.text((x0 + pad - bb[0], y0 + pad - bb[1]), text, font=font,
           fill=(20, 20, 20, 255))
    return box


def annotate(png, pov, atoms, out_png, anchor='auto', cutoff=2.6, ss=2):
    base = Image.open(png).convert('RGB')
    W, H = base.size
    ov = Image.new('RGBA', (W * ss, H * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    font = ImageFont.truetype(FONT, 31 * ss)

    syms = atoms.get_chemical_symbols()
    pos = project(pov)
    scale = pov.canvas_width / pov.image_width
    rpx = np.array([radius_of(s) for s in syms]) * scale
    disks = [(pos[i, 0] * ss, pos[i, 1] * ss, (rpx[i] + 6) * ss, 1.0)
             for i in range(len(atoms))]

    ai = anchor_index(atoms, anchor)
    pairs = surface_pairs(atoms, ai, cutoff)
    if not pairs:
        print(f'  warning: no {syms[ai]}-surface bond within {cutoff} A')
        base.save(out_png)
        return

    important = {ai} | {j for j, _, _ in pairs}
    for k in important:
        x, y, r, _ = disks[k]
        disks[k] = (x, y, r, 6.0)

    ac = pos[ai] * ss
    corridors = [(ac, pos[j] * ss, 42 * ss) for j, _, _ in pairs]

    groups = {}
    for j, dist, s in pairs:
        groups.setdefault(round(dist, 3), []).append((j, dist, s))

    boxes = []
    for key, items in groups.items():
        js = [j for j, _, _ in items]
        for j in js:
            b = pos[j] * ss
            if np.hypot(*(b - ac)) > 20 * ss:
                dashed(d, ac, b, (255, 255, 255, 235), int(6 * ss),
                       dash=14 * ss, gap=10 * ss)
                dashed(d, ac, b, (25, 25, 25, 235), int(3 * ss),
                       dash=14 * ss, gap=10 * ss)
        mids = [(ac + pos[j] * ss) / 2.0 for j in js]
        target = np.mean(mids, axis=0)
        if np.hypot(*(pos[js[0]] * ss - ac)) <= 20 * ss:
            target = ac
        text = f'{key:.3f} \N{ANGSTROM SIGN}'
        if len(js) > 1:
            text += f' \N{MULTIPLICATION SIGN}{len(js)}'
        box = place_label(d, text, font, target, disks, boxes, W * ss, H * ss,
                          ss, corridors)
        boxes.append(box)
        cx = np.clip(target[0], box[0], box[2])
        cy = np.clip(target[1], box[1], box[3])
        v = target - np.array([cx, cy])
        L = np.hypot(*v)
        if L > 12 * ss:
            u = v / L
            stop = target - u * (rpx[ai] * ss + 4 * ss)
            dashed(d, np.array([cx, cy]) - u * 4 * ss, stop,
                   (255, 255, 255, 235), int(4.5 * ss), dash=10 * ss, gap=8 * ss)
            dashed(d, np.array([cx, cy]) - u * 4 * ss, stop,
                   (25, 25, 25, 235), int(2 * ss), dash=10 * ss, gap=8 * ss)

    ov = ov.resize((W, H), Image.LANCZOS)
    out = Image.alpha_composite(base.convert('RGBA'), ov).convert('RGB')
    out.save(out_png, dpi=(300, 300))
    print('  ', out_png)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('inputs', nargs='+', help='files or directories')
    ap.add_argument('--out', default='figs')
    ap.add_argument('--views', nargs='+', default=['top', 'side'],
                    choices=['top', 'side'])
    ap.add_argument('--side-axis', default='a', choices=['a', 'b'])
    ap.add_argument('--bonds', default='none', choices=['none', 'intra'])
    ap.add_argument('--annotate', action='store_true')
    ap.add_argument('--anchor', default='auto')
    ap.add_argument('--cutoff', type=float, default=2.6)
    ap.add_argument('--width', type=int, default=1800)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rot = {'top': TOP, 'side': SIDE_A if args.side_axis == 'a' else SIDE_B}

    files = []
    for arg in args.inputs:
        files.extend(find_inputs(arg))

    for f in files:
        atoms = read_structure(f)
        print(f'{f.name}: {atoms.get_chemical_formula()}')
        bonds = intramolecular_bonds(atoms) if args.bonds == 'intra' else []
        for view in args.views:
            tag = f'{f.stem}_{view}'
            pov, png = make_scene(atoms, rot[view], args.width, out, tag, bonds)
            final = out / f'{tag}.png'
            if args.annotate:
                annotate(png, pov, atoms, final, args.anchor, args.cutoff)
            else:
                Image.open(png).convert('RGB').save(final, dpi=(300, 300))
                print('  ', final)


if __name__ == '__main__':
    main()
