# Structure Rendering by ASE or VESTA

`render-structure-ase-vesta`

A reusable skill for publication-quality crystal/surface/adsorption structure
figures, with two rendering backends:

* **ASE + POV-Ray** — Jmol/CPK spheres, orthographic, pure white background,
  optional dashed adsorbate–surface distance callouts.
* **VESTA 3.5.x** — VESTA default style, top view along **c**, side view along
  **a** (or b) with c vertical, no orientation-axis arrows.

`compose.py` turns the per-structure panels into a two-row figure with English
captions and a 300 dpi PDF.

## Install / share

The skill is a plain folder (`SKILL.md` + `scripts/` + `references/` +
`examples/`). To use it:

1. Copy or unzip `render-structure-ase-vesta/` into the agent's skills directory, or
   keep it anywhere and point the agent at `SKILL.md`.
2. Make sure the requirements below are available.
3. Ask for a structure figure; the agent should load `SKILL.md` and follow it.

DSH users can drop the folder next to their other skills, or package it as a
plugin (`skills/render-structure-ase-vesta/SKILL.md` inside the plugin).

## Requirements

* Python 3.10+ with `numpy`, `Pillow`, `ase` (tested with ASE 3.30).
  On this machine: `/home/uer/soft/miniconda3/envs/atoms/bin/python`.
* POV-Ray 3.7 on `PATH` (for the ASE backend).
* VESTA 3.5.x (for the VESTA backend), and an X display.
  Set `VESTA_BIN` or pass `--vesta`.
* DejaVu Sans fonts at `/usr/share/fonts/truetype/dejavu/` (for labels).

## Quick start

```bash
# ASE + POV-Ray, with O/N–surface distance callouts
python scripts/render_ase.py POSCAR --out figs --annotate --anchor O

# VESTA default style, top + a-axis side view
VESTA_BIN=/path/to/VESTA-gui python scripts/render_vesta.py POSCAR --out figs

# two-row composite (edit examples/manifest_*.json first)
python scripts/compose.py examples/manifest_vesta.json
```

## What the scripts encode

* The bottom adsorbate atom (O of CH3OH, N of NH2) is the only atom bonded to
  the surface; no H–metal or metal–metal sticks.
* Top = along c; side = along a or b, with c vertical.
* White background, no axis vectors in the final panels.
* Distances are read from the input geometry (minimum image in the surface
  plane), printed to 3 decimals.
* VESTA’s command-line export is raster (its EPS is a bitmap in PostScript);
  the PDF is 300 dpi raster, not vector.

## Layout

```
SKILL.md                 full instructions for the agent
scripts/render_ase.py    ASE + POV-Ray renderer
scripts/render_vesta.py  VESTA CLI renderer + crop
scripts/compose.py       manifest-driven composite
references/pitfalls.md   failure modes and fixes
examples/                manifest templates
```

## Tested on

VESTA 3.5.8 (Linux, GTK3), POV-Ray 3.7.0.10, ASE 3.30, Python 3.12,
Debian/Ubuntu with GNOME/XWayland.
