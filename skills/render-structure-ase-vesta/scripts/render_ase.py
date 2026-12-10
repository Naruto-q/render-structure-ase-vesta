#!/usr/bin/env python
"""Render structure figures with ASE + POV-Ray in Jmol/CPK style.

Examples
--------
  python render_ase.py POSCAR --out figs
  python render_ase.py ./structures --out figs --views top side
  python render_ase.py POSCAR --out figs --annotate --anchor O --cutoff 2.6
  python render_ase.py POSCAR --out figs --bonds intra --side-axis a

Outputs <stem>_top.png and <stem>_side.png (white background, orthographic).
--annotate writes one box per contact: "<adsorbate>-<surface> <d> A", e.g.
"O-Ir 1.950 A" (en dash and Å in the render).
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

# Font lookup is portable: DejaVu first (metric-compatible everywhere we tested),
# then Arial on Windows/macOS, then Pillow's bundled scalable font. A hard-coded
# Linux path made `--annotate` crash with OSError on other systems.
FONT_DIRS = [
    '/usr/share/fonts/truetype/dejavu', '/usr/share/fonts/dejavu',
    '/usr/local/share/fonts', os.path.expanduser('~/.local/share/fonts'),
    os.path.expanduser('~/Library/Fonts'), '/Library/Fonts',
    '/System/Library/Fonts/Supplemental',
    os.path.join(os.environ.get('WINDIR', 'C:/Windows'), 'Fonts'),
]
FONT_FILES = {True: ('DejaVuSans-Bold.ttf', 'arialbd.ttf', 'Arial Bold.ttf', 'arial.ttf'),
              False: ('DejaVuSans.ttf', 'arial.ttf', 'Arial.ttf')}


def load_font(size, bold=True):
    for d in FONT_DIRS:
        for name in FONT_FILES[bold]:
            p = os.path.join(d, name)
            if os.path.exists(p):
                try:
                    return ImageFont.truetype(p, size)
                except OSError:
                    pass
    try:
        return ImageFont.load_default(size)   # Pillow >= 10.1, scalable
    except TypeError:
        return ImageFont.load_default()

# CPK / Jmol colours and a space-filling radius set that keeps the molecule
# connected without drawing any bonds.
#
# Provenance, so the numbers can be checked instead of trusted: the heavy atoms
# are 0.45 x Bondi van der Waals radii (C 0.45x1.70 = 0.77, N 0.45x1.55 = 0.70,
# O 0.45x1.52 = 0.68, S 0.88, P 0.45x1.80 = 0.81), i.e. slightly smaller than
# vdW so neighbouring spheres touch along a typical bond instead of swallowing
# each other.  The halogens are nudged up from 0.45 x vdW (F 0.60, Cl 0.90,
# Br 1.00, I 1.10) because their vdW radius is small next to a C-X bond.
#
# H was 0.54 (= 0.45 x 1.20) and that was wrong: vdW H describes an unbonded
# atom, and 0.54 + 0.77 = 1.31 A against a 1.09 A C-H bond buries the hydrogen
# 0.2 A inside carbon (same for N-H 1.01, O-H 0.96).  It read as a ball almost
# as large as N (0.54/0.70 = 0.77) — users notice.  0.36 is the value that makes
# X-H contacts just touch: C-H 1.13, N-H 1.06, O-H 1.04 (small, even overlap),
# S-H 1.24 A (a hair of a gap).
#
# P and Ge are network formers, not molecules: at 0.45 x vdW (P 0.81) the
# phosphorene and GeP3 layers render as separated balls, because a P-P bond is
# 2.24 A and 2 x 0.81 = 1.62 A.  They take their covalent radius so the sheet
# reads as a connected solid (P-P 2.14 vs 2.24, Ge-P 2.27 vs 2.30).
RADII = {'H': 0.36, 'C': 0.77, 'N': 0.70, 'O': 0.68, 'S': 0.88,
         'F': 0.60, 'Cl': 0.90, 'Br': 1.00, 'I': 1.10,
         'P': 1.07, 'Ge': 1.20,
         # Zn in an oxide binds O (1.98 A), not another Zn: 0.75 x covalent
         # gives 0.92 and leaves a 0.3 A gap to O 0.68, so a ZnO slab reads as
         # floating balls.  1.28 + 0.68 = 1.96 A restores tangency.
         'Zn': 1.28}

TOP = np.eye(3)
# Rotation matrices are read by COLUMN: column 0 is the screen x axis,
# column 1 the screen y axis, column 2 the viewing (depth) axis.  They must be
# orthonormal, otherwise the depth ordering (and, for a sheared matrix, the
# scale of one axis) is wrong.
# View along a (camera on -a, c up): x = -b, y = c, depth = -a.
SIDE_A = np.array([[0.0, 0.0, -1.0],
                   [-1.0, 0.0, 0.0],
                   [0.0, 1.0, 0.0]])
# View along b (camera on -b, c up): x = a, y = c, depth = -b.
# Earlier this was [[1, 0, -.5], [0, 0, .866], [0, 1, 0]] — a shear, not a
# rotation (det 0.866): atoms separated along a landed at different depths, so
# the renderer drew far atoms in front of near ones.
SIDE_B = np.array([[1.0, 0.0, 0.0],
                   [0.0, 0.0, -1.0],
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
    for fmt in ('vasp', 'cif', 'xyz'):
        try:
            return read(str(path), format=fmt)
        except Exception as exc:  # noqa: BLE001 - try the next format
            last = exc
    raise SystemExit(f'cannot read {path}: {last}')


def radius_of(symbol, scale=1.0):
    """Drawing radius in A.  Unknown elements fall back to 0.75 x covalent,
    which lands close to the tabulated 0.45 x vdW values (P 0.80 vs 0.81,
    Ge 0.90 vs 0.95) and keeps metals bulky (Ir 1.06), as a slab should look.

    `scale` multiplies every radius; it exists for stacked slabs whose layer
    spacing is smaller than the tangent diameter (MXene: Ti 1.20 A r, three Ti
    layers 2.32 A apart), where full space-filling merges the layers into one
    mass.  Scale is uniform, so relative sizes stay correct.
    """
    base = RADII.get(symbol)
    if base is None:
        z = atomic_numbers.get(symbol)
        base = 0.8 if z is None else 0.75 * float(covalent_radii[z])
    return base * scale


def min_image_dist(atoms, i, j):
    """i-j distance with the periodic image chosen in the surface plane."""
    dv = atoms.positions[j] - atoms.positions[i]
    try:
        frac = np.linalg.solve(atoms.cell[:2, :2].T, dv[:2])
    except np.linalg.LinAlgError:
        return float(np.linalg.norm(dv))
    frac -= np.round(frac)
    dv = dv.copy()
    dv[:2] = frac @ atoms.cell[:2, :2]
    return float(np.linalg.norm(dv))


def classify(atoms):
    """Split into (adsorbate, framework) index arrays.

    Element classes alone cannot do this: H/C/N/O/S as "adsorbate" breaks the
    moment the substrate contains them.  Ti3C2 MXene carries 18 lattice
    carbons, ZnO(100) carries 64 lattice oxygens, and `--anchor auto` happily
    anchored on one of those.  Abundance is the discriminator that survives
    both cases: a species contributing at least a quarter of the atoms is
    framework, everything else belongs to the molecule.

    Abundance alone is not enough either: CO on ZnO shares O with the lattice,
    so the molecule's oxygen is counted as framework and its C-O bond vanishes.
    Second pass: a framework-species atom that carries fewer than two framework
    neighbours but does touch the adsorbate is part of the molecule (lattice O
    has four Zn, carbonyl O has none).
    """
    syms = atoms.get_chemical_symbols()
    uniq, counts = np.unique(syms, return_counts=True)
    frame_species = {s for s, c in zip(uniq, counts) if c >= 0.25 * len(syms)}
    is_ads = ~np.isin(syms, sorted(frame_species))
    # second pass, framework-species atoms only (lattice O, lattice C)
    for i in np.where(~is_ads)[0]:
        zi = atomic_numbers[syms[i]]
        n_frame = n_ads = 0
        for j in range(len(atoms)):
            if j == i:
                continue
            cut = 1.15 * (covalent_radii[zi]
                          + covalent_radii[atomic_numbers[syms[j]]])
            if min_image_dist(atoms, i, j) < cut:
                if is_ads[j]:
                    n_ads += 1
                else:
                    n_frame += 1
        if n_ads and n_frame < 2:
            is_ads[i] = True
    return np.where(is_ads)[0], np.where(~is_ads)[0]


def anchor_index(atoms, anchor, ads, frame):
    syms = atoms.get_chemical_symbols()
    if anchor and anchor != 'auto':
        for i in ads:
            if syms[i] == anchor:
                return i
        raise SystemExit(f'anchor element {anchor} not found in the adsorbate')
    if not len(frame):
        raise SystemExit('no framework atoms; pass --anchor')
    if not len(ads):
        raise SystemExit('no adsorbate atoms (every species is framework); '
                         'pass --anchor')
    # Binding atom = the adsorbate atom CLOSEST TO THE SURFACE, not the lowest
    # one.  In CH3OH-on-Ir one methyl H can sit lower than the O that actually
    # bonds, and "lowest atom" then labels H-Ir instead of O-Ir.  Hydrogen is
    # only considered when the adsorbate has no heavier atom.
    heavy = [i for i in ads if syms[i] != 'H']
    cand = heavy or list(ads)
    return min(cand, key=lambda i: (min(min_image_dist(atoms, i, j) for j in frame),
                                    atoms.positions[i, 2]))


def surface_pairs(atoms, anchor, cutoff, frame):
    syms = atoms.get_chemical_symbols()
    out = []
    for j in frame:
        d = min_image_dist(atoms, anchor, j)
        if d < cutoff:
            out.append((j, d, syms[j]))
    out.sort(key=lambda x: x[1])
    return out


def bond_cutoff(sa, sb):
    """Pair-specific bonding threshold: 1.25 x the covalent radii sum.

    A flat 1.8 A threshold bonds any two atoms of a small molecule.  In NH3 the
    H...H contact is 1.64 A, so all three hydrogens were joined by sticks --
    and because the two front H sit on opposite sides, one stick ran straight
    across the nitrogen sphere and ammonia read as a triangle.  Scaling by the
    radii keeps the real bonds (N-H 1.02 vs cut 1.28, C-H 1.09 vs 1.34, O-H
    0.96 vs 1.21, C-C 1.54 vs 1.90, N-O 1.21 vs 1.71) while rejecting H...H
    (1.64 vs 0.78).  H2 itself (0.74 A) still bonds.
    """
    za = atomic_numbers.get(sa)
    zb = atomic_numbers.get(sb)
    if za is None or zb is None:
        return 1.8
    return 1.25 * float(covalent_radii[za] + covalent_radii[zb])


def intramolecular_bonds(atoms, ads, cutoff=None):
    """Sticks inside the adsorbate.  `cutoff` is an explicit override in A;
    left as None every pair uses its own covalent-radii threshold."""
    syms = atoms.get_chemical_symbols()
    out = set()
    for a in ads:
        for b in ads:
            if b <= a:
                continue
            cut = cutoff if cutoff is not None else bond_cutoff(syms[a], syms[b])
            if atoms.get_distance(a, b, mic=True) < cut:
                out.add((a, b))
    return sorted(out)


def make_scene(atoms, rotation, width, outdir, tag, bonds, px_per_A=None,
               bbox_pad=1.18, radii_scale=1.0):
    syms = atoms.get_chemical_symbols()
    radii = np.array([radius_of(s, radii_scale) for s in syms])
    colors = np.array([jmol_colors[min(atomic_numbers[s], 118)]
                       for s in syms])
    pv = PlottingVariables(atoms, rotation=rotation, show_unit_cell=0,
                           scale=1.0, radii=radii, auto_bbox_size=bbox_pad)
    # --width fits the content into a fixed canvas, so px/A depends on how big
    # the structure is: two structures rendered at the same --width can differ
    # by >10 % in apparent atom size.  --px-per-A pins the scale instead.
    if px_per_A:
        cw = max(2, int(round(px_per_A * pv.w)))
        ch = max(2, int(round(px_per_A * pv.h)))
    else:
        cw = width
        ch = int(round(width * pv.h / pv.w))
    pov = POVRAY.from_PlottingVariables(
        pv, colors=colors, bondatoms=bonds, bondlinewidth=0.075,
        textures=['jmol'] * len(atoms), background='White',
        transparent=False, canvas_width=cw,
        camera_type='orthographic', camera_dist=50.0)
    pov.canvas_height = ch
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


def box_penalty(box, disks, boxes, edge, W, H):
    x0, y0, x1, y1 = box
    cost = 0.0
    for cx, cy, r, wgt in disks:
        dx = max(x0 - cx, 0.0, cx - x1)
        dy = max(y0 - cy, 0.0, cy - y1)
        pen = r - np.hypot(dx, dy)
        if pen > 0:
            # linear, not squared: a slight touch must not be cheaper than
            # moving the label a bit farther into free space
            cost += wgt * (pen / r)
    for b in boxes:
        ox = min(x1, b[2]) - max(x0, b[0])
        oy = min(y1, b[3]) - max(y0, b[1])
        if ox > 0 and oy > 0:
            cost += 4.0 * ox * oy / 1000.0
    cost += 4.0 * max(0.0, edge - x0) + 4.0 * max(0.0, x1 - (W - edge))
    cost += 4.0 * max(0.0, edge - y0) + 4.0 * max(0.0, y1 - (H - edge))
    return cost


def place_label(d, text, font, target, disks, boxes, W, H, ss):
    bb = d.textbbox((0, 0), text, font=font)
    pad = 14 * ss
    w, h = (bb[2] - bb[0]) + 2 * pad, (bb[3] - bb[1]) + 2 * pad
    hh = h + 18 * ss
    tx, ty = target
    # A finer ring search plus a stronger distance term: without it a boxed-in
    # contact (space-filling spheres leave no free space next to the anchor)
    # escaped to the far edge of the slab, where the label reads as if it
    # belonged to a bottom-row atom.
    best = None
    for dd in (0.9, 1.3, 1.8, 2.4, 3.0, 3.6, 4.4, 5.2, 6.2):
        for ang in range(0, 360, 30):
            a = np.radians(ang)
            dx, dy = np.cos(a) * dd * hh, np.sin(a) * dd * hh
            box = np.array([tx + dx - w / 2, ty + dy - h / 2,
                            tx + dx + w / 2, ty + dy + h / 2])
            c = box_penalty(box, disks, boxes, 16 * ss, W, H)
            c += 0.30 * np.hypot(dx, dy) / hh
            if best is None or c < best[0]:
                best = (c, box)
    box = best[1]
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0, y0, x1, y1], radius=10 * ss, fill=(255, 255, 255, 235),
                        outline=(25, 25, 25, 255), width=2 * ss)
    d.text((x0 + pad - bb[0], y0 + pad - bb[1]), text, font=font,
           fill=(20, 20, 20, 255))
    return box


def annotate(png, pov, atoms, out_png, anchor='auto', cutoff=2.6, ss=2,
             label_size=None, radii_scale=1.0):
    base = Image.open(png).convert('RGB')
    W, H = base.size
    ov = Image.new('RGBA', (W * ss, H * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # Font size is in pixels, not a fraction of the canvas: the images carry
    # 300 dpi, so 31 px is a constant ~7.5 pt whatever --px-per-A is.  That keeps
    # labels identical across panels of a composite (a width-proportional size
    # would shrink them as soon as the panel is scaled down for the grid).
    px = label_size or 31
    font = load_font(px * ss)

    syms = atoms.get_chemical_symbols()
    pos = project(pov)
    scale = pov.canvas_width / pov.image_width
    rpx = np.array([radius_of(s, radii_scale) for s in syms]) * scale
    # weight 2.0, not 1.0: with 1.0 a label may still straddle a big sphere rim
    # (one contact of a network solid is cheap next to the distance term), which
    # reads as a box pasted over an atom.  The X atoms and their bonded surface
    # atoms are raised to 6.0 below.
    disks = [(pos[i, 0] * ss, pos[i, 1] * ss, (rpx[i] + 6) * ss, 2.0)
             for i in range(len(atoms))]

    ads, frame = classify(atoms)
    ai = anchor_index(atoms, anchor, ads, frame)
    pairs = surface_pairs(atoms, ai, cutoff, frame)
    if not pairs:
        print(f'  warning: no {syms[ai]}-surface bond within {cutoff} A')
        base.save(out_png, dpi=(300, 300))
        return

    important = {ai} | {j for j, _, _ in pairs}
    for k in important:
        x, y, r, _ = disks[k]
        disks[k] = (x, y, r, 6.0)

    ac = pos[ai] * ss

    groups = {}
    for j, dist, s in pairs:
        # Group by surface element AND by distance to 0.02 A, not to 0.001:
        # the two bonds of a relaxed bridge site come out at 1.857 and 1.860 A,
        # which are the same contact and must share one label instead of
        # printing two nearly identical boxes.  Different elements never share
        # a label (a C and an O ligand can sit at the same distance).
        groups.setdefault((round(dist / 0.02), s), []).append((j, dist, s))

    # "<surface>-<adsorbate> <d>" only: no dashed guide lines, no "xN"
    # multiplicity.  The label carries the two atom names itself, so it does
    # not need to sit exactly on the contact to be unambiguous; it is still
    # dropped as close to the contact as the atom disks allow.
    boxes = []
    for (_, surf_sym), items in groups.items():
        js = [j for j, _, _ in items]
        dist = float(np.mean([d for _, d, _ in items]))
        mids = [(ac + pos[j] * ss) / 2.0 for j in js]
        target = np.mean(mids, axis=0)
        if np.hypot(*(pos[js[0]] * ss - ac)) <= 20 * ss:
            target = ac
        text = (f'{syms[ai]}\N{EN DASH}{surf_sym} '
                f'{dist:.3f} \N{ANGSTROM SIGN}')
        box = place_label(d, text, font, target, disks, boxes, W * ss, H * ss, ss)
        boxes.append(box)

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
    ap.add_argument('--px-per-A', type=float, default=None,
                    help='pixels per Angstrom; overrides --width and keeps every '
                         'structure at the same scale (use one value for all '
                         'panels of a comparison figure, e.g. 180)')
    ap.add_argument('--radii-scale', type=float, default=1.0,
                    help='multiply every drawing radius (1.0 = space filling); '
                         'drop to ~0.85 when layer spacing is smaller than the '
                         'tangent diameter, e.g. a three-layer MXene slab')
    ap.add_argument('--label-size', type=int, default=31,
                    help='annotation font size in px (31 px at the 300 dpi the '
                         'script writes is about 7.5 pt; keep one value for every '
                         'panel of a composite)')
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rot = {'top': TOP, 'side': SIDE_A if args.side_axis == 'a' else SIDE_B}

    files = []
    for arg in args.inputs:
        files.extend(find_inputs(arg))

    for f in files:
        atoms = read_structure(f)
        ads, frame = classify(atoms)
        print(f'{f.name}: {atoms.get_chemical_formula()} '
              f'({len(ads)} adsorbate / {len(frame)} framework)')
        bonds = (intramolecular_bonds(atoms, ads)
                 if args.bonds == 'intra' else [])
        for view in args.views:
            tag = f'{f.stem}_{view}'
            pov, png = make_scene(atoms, rot[view], args.width, out, tag, bonds,
                                  px_per_A=args.px_per_A,
                                  radii_scale=args.radii_scale,
                                  # an annotated panel needs white margin: with
                                  # the default crop the label box of a buried
                                  # contact has nowhere to go and escapes to the
                                  # far edge of the slab
                                  bbox_pad=1.5 if args.annotate else 1.18)
            final = out / f'{tag}.png'
            if args.annotate:
                annotate(png, pov, atoms, final, args.anchor, args.cutoff,
                         label_size=args.label_size,
                         radii_scale=args.radii_scale)
            else:
                Image.open(png).convert('RGB').save(final, dpi=(300, 300))
                print('  ', final)


if __name__ == '__main__':
    main()
