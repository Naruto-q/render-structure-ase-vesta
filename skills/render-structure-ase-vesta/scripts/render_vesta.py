#!/usr/bin/env python
"""Render structure figures with VESTA (default style) on an X display.

VESTA has no headless renderer.  This script writes a compact visualization
cell, drives VESTA's command line (`-open`, `-rotate_z`, `-rotate_x`,
`-export_img`), then crops the white margin and the orientation-axis arrows.

Examples
--------
  python render_vesta.py POSCAR --out figs
  python render_vesta.py ./structures --out figs --vesta /path/to/VESTA-gui
  VESTA_BIN=/path/to/VESTA-gui python render_vesta.py POSCAR --out figs
"""
import argparse
import glob
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image
from ase.io import read, write

DEF_VESTA_CANDIDATES = (
    '/usr/local/bin/VESTA-gui',
    '/opt/VESTA-gui/VESTA-gui',
    '/opt/vesta/VESTA-gui',
)
TOP_ROT = []
SIDE_ROT = ['-rotate_z', '-90', '-rotate_x', '-90']  # view along a, c up


def find_vesta(explicit=None):
    """Resolve VESTA-gui without a personal hard-coded path."""
    cand = [explicit, os.environ.get('VESTA_BIN'),
            shutil.which('VESTA-gui'), shutil.which('VESTA')]
    cand += list(DEF_VESTA_CANDIDATES)
    cand += sorted(glob.glob(os.path.expanduser('~/soft/vesta/*/VESTA-gui')))
    cand += sorted(glob.glob(os.path.expanduser('~/VESTA*/VESTA-gui')))
    for c in cand:
        if c and os.path.exists(c):
            return os.path.abspath(c)
    sys.exit('VESTA-gui not found. Pass --vesta /path/to/VESTA-gui or set '
             'VESTA_BIN (the bundled binary needs its own directory on '
             'LD_LIBRARY_PATH, which this script sets for you).')


def find_inputs(arg):
    p = Path(arg)
    files = sorted(f for f in p.iterdir() if f.is_file()) if p.is_dir() else [p]
    if not files:
        sys.exit(f'no input files in {arg}')
    return files


def read_structure(path):
    last = None
    for fmt in ('vasp', 'cif', 'xyz'):
        try:
            return read(str(path), format=fmt)
        except Exception as exc:  # noqa: BLE001
            last = exc
    raise SystemExit(f'cannot read {path}: {last}')


def make_viz_cell(atoms, path, cell_c, z0):
    a = atoms.copy()
    cell = np.asarray(a.cell)
    # The compact cell reassigns c = (0, 0, cell_c) and shifts atoms along z,
    # which is only meaningful if c already points along z and a, b lie in the
    # xy plane.  A monoclinic/triclinic cell (or a slab oriented along another
    # axis) would be silently sheared, and the "top view along c" would really
    # be a view along z.
    nrm = np.linalg.norm(cell, axis=1)
    if nrm[2] > 0 and abs(cell[2, 2]) / nrm[2] < 0.999:
        print(f'  warning: {path.name}: c is not parallel to z '
              f'(cos = {abs(cell[2, 2]) / nrm[2]:.3f}); the viz cell will be '
              'sheared. Reorient the structure so c is along z first.')
    for name, v, n in (('a', cell[0], nrm[0]), ('b', cell[1], nrm[1])):
        if n > 0 and abs(v[2]) / n > 0.02:
            print(f'  warning: {path.name}: {name} has a z component; the '
                  'xy projection is not the ab plane.')
    a.positions[:, 2] -= a.positions[:, 2].min() - z0
    a.cell[2] = [0.0, 0.0, cell_c]
    write(str(path), a, format='vasp', direct=False)
    return a


def env_for(work, vesta):
    home = work / 'vesta_home'
    for sub in ('.config', '.cache', '.local/share'):
        (home / sub).mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update({
        'HOME': str(home),
        'XDG_CONFIG_HOME': str(home / '.config'),
        'XDG_CACHE_HOME': str(home / '.cache'),
        'XDG_DATA_HOME': str(home / '.local/share'),
        'GDK_BACKEND': 'x11',
        'LIBGL_ALWAYS_SOFTWARE': '1',
        'LD_LIBRARY_PATH': str(Path(vesta).parent) + ':' +
                           env.get('LD_LIBRARY_PATH', ''),
    })
    return env


def vesta_export(vesta, vasp, png, rotation, env, display, scale, retries=3):
    png.unlink(missing_ok=True)
    cmd = [str(vesta), '-open', str(vasp), *rotation,
           '-export_img', f'scale={scale}', str(png)]
    env = dict(env, DISPLAY=display)
    for attempt in range(1, retries + 1):
        proc = subprocess.Popen(cmd, cwd=str(Path(vesta).parent), env=env,
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        ok = False
        for _ in range(30):
            time.sleep(1)
            if png.exists() and png.stat().st_size > 0:
                ok = True
                break
        time.sleep(4)  # VESTA keeps writing after creating the file
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        if ok:
            try:
                Image.open(png).verify()
                return
            except Exception:  # noqa: BLE001 - truncated PNG -> retry
                pass
        print(f'  retry {attempt}/{retries} for {png.name}')
        time.sleep(2)
    raise SystemExit(f'VESTA export failed: {png}')


def crop(png, out, sat=35, pad=35):
    im = Image.open(png).convert('RGB')
    a = np.asarray(im).astype(int)
    H, W = a.shape[:2]
    mx, mn = a.max(2), a.min(2)
    mask = ((mx - mn) > sat) & (mx > 100)
    # the a/b/c arrows live in the bottom-left corner of the VESTA viewport.
    # The mask only keeps them OUT OF THE CROP BOX -- it does not erase pixels,
    # so if the structure reaches that corner the arrows stay in the figure.
    ax0, ay0 = 0, int(0.75 * H)
    ax1 = int(0.20 * W)
    mask[ay0:, :ax1] = False
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        raise SystemExit(f'no coloured atoms found in {png}: the export is blank '
                         f'or --sat {sat} is too high')
    box = (max(0, xs.min() - pad), max(0, ys.min() - pad),
           min(W, xs.max() + pad), min(H, ys.max() + pad))
    if box[0] < ax1 and box[3] > ay0:
        print('  warning: the crop reaches the bottom-left corner, where VESTA '
              'draws the a/b/c arrows -- they will remain visible. Lower '
              '--scale, change --z0/--cell-c to shrink the cell on screen, or '
              'mask that corner afterwards.')
    out_im = im.crop(box)
    out_im.save(out)
    print('  ', out, out_im.size)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('inputs', nargs='+', help='files or directories')
    ap.add_argument('--out', default='figs')
    ap.add_argument('--vesta', default=None,
                    help='VESTA-gui executable (default: $VESTA_BIN, then PATH, '
                         'then common install locations)')
    ap.add_argument('--display', default=os.environ.get('DISPLAY', ':0'))
    ap.add_argument('--views', nargs='+', default=['top', 'side'],
                    choices=['top', 'side'])
    ap.add_argument('--scale', type=int, default=4,
                    help='VESTA export_img scale (window x scale)')
    ap.add_argument('--cell-c', type=float, default=15.0,
                    help='compact c lattice parameter for framing (A)')
    ap.add_argument('--z0', type=float, default=2.0,
                    help='z of the lowest atom in the viz cell (A)')
    ap.add_argument('--sat', type=int, default=35,
                    help='saturation threshold for the atom crop')
    args = ap.parse_args()

    vesta = Path(find_vesta(args.vesta))

    out = Path(args.out).resolve()
    work = out / '_work'
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    env = env_for(work, vesta)

    files = []
    for arg in args.inputs:
        files.extend(find_inputs(arg))

    for f in files:
        print(f'{f.name}')
        atoms = read_structure(f)
        vasp = work / f'{f.stem}_viz.vasp'
        make_viz_cell(atoms, vasp, args.cell_c, args.z0)
        for view in args.views:
            rot = TOP_ROT if view == 'top' else SIDE_ROT
            raw = work / f'{f.stem}_{view}_raw.png'
            vesta_export(vesta, vasp, raw, rot, env, args.display, args.scale)
            crop(raw, out / f'{f.stem}_{view}.png', sat=args.sat)

    print('done:', out)


if __name__ == '__main__':
    main()
