---
name: render-structure-ase-vesta
x-version: 1
description: Structure Rendering by ASE or VESTA — publication-quality crystal, surface, slab, and adsorption structure figures with ASE + POV-Ray (Jmol/CPK) or VESTA (default style), including top view along c, side view along a or b, white background, optional bond-length callouts, and multi-panel composites with English captions.
whenToUse: The user asks for structure renderings, POSCAR/CIF figures, slab top/side views, Jmol/CPK or VESTA style, adsorbate-surface bond distances, or a combined figure panel.
metadata:
  title: "Structure Rendering by ASE or VESTA"
  engines: "ASE + POV-Ray; VESTA 3.5.x"
---

# Structure Rendering by ASE or VESTA

> Ships as the **`render-structure-ase-vesta` DSH plugin** (DeepSeek Harness).
> The same `skills/render-structure-ase-vesta` folder also works as a plain
> skill in other agents.

`render-structure-ase-vesta` — publication-quality structure figures with two backends.

Two independent renderers are provided. Pick one before starting; do not mix
styles inside a single figure.

| Engine | Use it for | Style |
|---|---|---|
| `ASE + POV-Ray` | full control, per-atom radii, bond-length callouts, dashed measurement lines | Jmol/CPK spheres, orthographic, pure white |
| `VESTA` | "VESTA default" look, quick publication panels, unit-cell outline | VESTA 3.5.x defaults, perspective, default colours/bonds |

Both scripts output `<stem>_top.png` and `<stem>_side.png`; `compose.py`
assembles them into a two-row figure with English captions and a PDF.

## Hard rules (learned the hard way)

1. **Only the lowest adsorbate atom binds the surface.** For CH3OH that is O,
   for NH2 it is N. Never draw H–metal or metal–metal sticks unless the user
   explicitly asks for them.
2. **Do not invent bonds.** If the user asks for no bonds, draw spheres only
   (`--bonds none`). If intramolecular sticks are wanted, use `--bonds intra`
   (H–C, C–O, N–H, …) and still no H–metal.
3. **Views are crystallographic.** Top = projection along **c**. Side =
   projection along **a** (or **b**) with **c vertical**. Never use an
   arbitrary azimuth and call it "left".
4. **White background, no axis vectors.** ASE: `background='White'`,
   `transparent=False`. VESTA: the a/b/c arrows are screen-space and cannot be
   hidden by the `VECTS` entry in a `.vesta` file — crop them away with the
   bottom-left corner mask in `render_vesta.py`.
5. **Bond lengths come from the file, not from the picture.** Read them from
   the POSCAR/CIF (minimum image in the surface plane), print 3 decimals, and
   mention genuinely short outliers instead of "fixing" them.
6. **Check the output.** White background; no arrows; no H–metal sticks; the
   adsorbate visible from both views; labels not sitting on top of the atom
   pair they describe; composite rows aligned.
7. **VESTA's CLI is raster.** `-export_img` writes a bitmap; its `.eps` output
   is a bitmap wrapped in PostScript. A PDF made from it is 300 dpi raster,
   not vector. Say so if the user asks for vector; true vector needs VESTA's
   GUI *File → Export Vector Image…*.

## ASE + POV-Ray

Requirements: Python with ASE, Pillow, numpy; `povray` on `PATH`.
Use the environment where ASE is installed (this machine: conda env `atoms`,
`/home/uer/soft/miniconda3/envs/atoms/bin/python`).

```bash
python scripts/render_ase.py POSCAR --out figs
python scripts/render_ase.py POSCAR --out figs --annotate --anchor O --cutoff 2.6
python scripts/render_ase.py ./structures --out figs --bonds intra --side-axis a
```

| flag | meaning |
|---|---|
| `--views top side` | which views to write (default both) |
| `--side-axis a\|b` | crystallographic side view (default a) |
| `--bonds none\|intra` | no sticks (default) or intramolecular sticks |
| `--annotate` | dashed anchor–surface links + distance labels |
| `--anchor auto\|O\|N\|…` | auto = lowest H/C/N/O/S atom |
| `--cutoff 2.6` | anchor–metal distance cutoff, Å |
| `--width 1800` | image width in pixels |

The scene uses Jmol colours, per-element space-filling radii (connected
molecule without sticks), an orthographic camera, and `finish { jmol }`.
Annotation draws a white-haloed dashed line from the anchor to each bonded
metal atom, groups equivalent distances (`×2`, `×3`), and labels with 3
decimals. It never draws a bond cylinder.

POV-Ray note: ASE writes a relative `.pov`/`.ini`; the script `chdir`s into the
output directory before rendering. If you call `POVRAY` yourself, do the same.

## VESTA

Requirements: VESTA 3.5.x, an X display (`DISPLAY=:0` works on the desktop),
`VESTA_BIN` or `--vesta`.

```bash
VESTA_BIN=/path/to/VESTA-gui python scripts/render_vesta.py POSCAR --out figs
VESTA_BIN=/path/to/VESTA-gui python scripts/render_vesta.py ./structures --out figs --scale 4
```

| flag | meaning |
|---|---|
| `--vesta` | `VESTA-gui` executable (or `$VESTA_BIN`) |
| `--display :0` | X display |
| `--scale 4` | export resolution multiplier |
| `--cell-c 15` | compact c parameter for framing the side view |
| `--z0 2` | z of the lowest atom in the visualization cell |
| `--sat 35` | saturation threshold for the atom crop |

The script makes a temporary `<stem>_viz.vasp` with the slab shifted to
z = `z0` and c = `cell_c` (a, b and all distances unchanged), opens it in
VESTA, exports the top view (default c projection) and the a-axis side view
(`-rotate_z -90 -rotate_x -90`), then crops the white margin and the
bottom-left arrow corner. It retries up to three times because VESTA
occasionally exits before flushing the PNG.

VESTA installs are often on a read-only mount and VESTA writes its config to
`$HOME`. The script redirects `HOME`/XDG dirs to `<out>/_work/vesta_home`; keep
that. If VESTA still fails, copy the installation to a writable directory and
point `--vesta` at the copy.

## Composite figure

```bash
python scripts/compose.py manifest.json
```

Minimal manifest (paths relative to the manifest, or absolute):

```json
{
  "title": "Adsorption structures of CH3OH and NH2 on Ir",
  "subtitle": "Top row: view along c. Bottom row: view along a (c vertical).",
  "caption": "Cell edges are VESTA defaults. No bond lengths are drawn.",
  "top_suffix": "top view (along c)",
  "side_suffix": "side view (along a)",
  "columns": [
    {"label": "Ir100-CH3OH-O-1-1",
     "top": "figs/Ir100-CH3OH-O-1-1_top.png",
     "side": "figs/Ir100-CH3OH-O-1-1_side.png"}
  ],
  "legend": {"Ir": [201, 206, 114], "O": [255, 0, 0]},
  "layout": {"cell_width": 960, "gap": 36, "margin": 70,
             "top_height": 560, "side_height": 760}
}
```

It writes `<manifest>_summary.png` and `.pdf` (300 dpi). Use ASCII text;
DejaVu Sans covers Å, but keep captions English and short.

## Files

```
scripts/render_ase.py      ASE + POV-Ray batch renderer (optional callouts)
scripts/render_vesta.py    VESTA CLI batch renderer + crop
scripts/compose.py         manifest-driven two-row composite (PNG + PDF)
references/pitfalls.md     VESTA/ASE failure modes and fixes
examples/                  manifest templates for both engines
```

See `references/pitfalls.md` before debugging a blank/offset VESTA export or a
POV-Ray parse error.
