---
name: render-structure-ase-vesta
x-version: 8
description: Structure Rendering by ASE or VESTA — publication-quality crystal, surface, slab, and adsorption structure figures with ASE + POV-Ray (Jmol/CPK) or VESTA (default style), including top view along c, side view along a or b, white background, optional adsorbate–surface distance labels, and multi-panel composites with a letter key.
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
| `ASE + POV-Ray` | full control, per-atom radii, adsorption-distance labels | Jmol/CPK spheres, orthographic, pure white |
| `VESTA` | "VESTA default" look, quick publication panels, unit-cell outline | VESTA 3.5.x defaults, perspective, default colours/bonds |

Both scripts output `<stem>_top.png` and `<stem>_side.png`; `compose.py`
assembles them into a two-row figure: panels lettered (a), (b), ... and a chemistry key at the bottom, plus a PDF.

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
   hidden by the `VECTS` entry in a `.vesta` file. `render_vesta.py` excludes
   the bottom-left corner from the crop box, but the mask does not erase
   pixels: if the structure reaches that corner the arrows stay in the figure,
   and the script prints a warning. Shrink the cell on screen (`--scale`,
   `--cell-c`, `--z0`) or mask that corner afterwards.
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
8. **Name the chemistry, not the file.** Panel captions carry only `(a)`, `(b)`,
   …; the description lives in the bottom key and states substrate, facet,
   adsorbate and site (`CH3OH on Ir(100), O-top site`), determined from the
   geometry. Never paste the input file name (`Ir100-CH3OH-O-1-1`) into a
   figure — it tells the reader nothing.

## Known limits

* **A metal slab drawn with `--bonds none` is a pile of spheres.** Rule 1
  forbids metal–metal sticks, and space-filling radii then hide the layer
  stacking: a 2-layer Ir slab reads as one jumble and you cannot count layers.
  That is the price of the rule, not a bug. If the figure has to show the
  lattice, switch to the VESTA backend (it draws VESTA's default metal bonds);
  do not smuggle metal sticks back into the ASE scene.
* **A molecular adsorbate can hide its own binding atom.** In a top view of
  CH3OH the O sits directly under the C sphere and shows at most a red sliver,
  so "O-top site" cannot be verified from that panel. Check the side view, or
  use VESTA, whose default ball-and-stick radii leave the atoms visible.
* **Both backends assume c is the surface normal.** `render_vesta.py` rebuilds
  the cell with c = (0, 0, cell_c) and shifts atoms along z, which is only
  valid when c is parallel to z and a, b lie in the xy plane. Orthorhombic,
  tetragonal and hexagonal cells are fine; monoclinic/triclinic CIFs are not,
  and the script warns when it detects a tilted c. Reorient the structure
  first (`atoms.rotate` + `atoms.cell`) instead of ignoring the warning.
* **`--anchor O` takes the first O in the file.** On an oxide support that can
  be a lattice O instead of the adsorbate. Use `--anchor auto` (the H/C/N/O/S
  atom closest to the surface; H only when the adsorbate has no heavier atom) —
  *lowest atom* would pick a methyl H of CH3OH over the O that actually binds.
  With an oxide support, name the adsorbate element explicitly.

## ASE + POV-Ray

Requirements: Python with ASE, Pillow, numpy; `povray` on `PATH`.
Use the Python environment where ASE is installed (whichever conda env or venv
you normally use for ASE; activate it first, then call the script with that
`python`).

```bash
python scripts/render_ase.py POSCAR --out figs
python scripts/render_ase.py POSCAR --out figs --annotate --anchor O --cutoff 2.6
python scripts/render_ase.py ./structures --out figs --bonds intra --side-axis a
# one scale for a whole comparison set (panels end up ~540 px tall)
python scripts/render_ase.py ./structures --out figs --annotate --px-per-A 72
```

| flag | meaning |
|---|---|
| `--views top side` | which views to write (default both) |
| `--side-axis a\|b` | crystallographic side view (default a) |
| `--bonds none\|intra` | no sticks (default) or intramolecular sticks. The bond test is per element pair (1.25 × covalent radii sum), not one global cutoff — a flat 1.8 Å threshold bonds the 1.64 Å H···H contact of NH₃ and draws a triangle of H–H sticks |
| `--annotate` | adsorbate–surface distance labels, named pair + value (`O–Ir 1.950 Å`; no guide lines, no `×N`) |
| `--anchor auto\|O\|N\|…` | auto = H/C/N/O/S atom nearest the surface (H only if no heavier adsorbate atom) |
| `--cutoff 2.6` | anchor–metal distance cutoff, Å |
| `--width 1800` | image width in pixels (fits the content, so px/Å varies with the structure) |
| `--px-per-A 180` | pins pixels per Ångström instead; **use one value for every panel of a comparison figure** |
| `--label-size 31` | annotation font in px (31 px ≈ 7.5 pt at the 300 dpi written into the file); keep it constant across panels |
| `--radii-scale 0.8` | multiply every radius; 1.0 = space filling. Drop it when the layer spacing is smaller than the tangent diameter (three-layer MXene) |

The scene uses Jmol colours, per-element space-filling radii (connected
molecule without sticks), an orthographic camera, and `finish { jmol }`.
Annotation writes `<adsorbate>–<surface> <d> Å` (e.g. `O–Ir 1.950 Å`) to three
decimals and nothing else: no guide line, no bond cylinder, no `×N`
multiplicity. Contacts of the same element within 0.02 Å share one label (the
two bonds of a relaxed bridge site are 1.857 and 1.860 Å — one contact, one
box, printed as their mean), because two nearly identical boxes read as a
mistake. The pair name is in the text, so the label does not have to sit
exactly on the contact; it is still dropped as close to it as the atom disks
allow.
`--annotate` also enlarges the white margin around the structure (bbox padding
1.5 instead of 1.18) — with the plain crop a labelled contact buried in
space-filling spheres has no free space and the box escapes to the far edge of
the slab, where it reads as if it belonged to a bottom-row atom.

**Radii are set so neighbouring spheres just touch** (see `RADII` in
`render_ase.py` for the full rationale):

| element | r / Å | why |
|---|---|---|
| H | 0.36 | 0.45 × vdW (0.54) buried H 0.2 Å inside C/N/O; 0.36 makes X–H contacts touch (C–H 1.13, N–H 1.06, O–H 1.04) |
| C, N, O | 0.77, 0.70, 0.68 | 0.45 × Bondi vdW; C–C 1.54 = 2 × 0.77 |
| S, F, Cl, Br, I | 0.88, 0.60, 0.90, 1.00, 1.10 | 0.45 × vdW, halogens nudged up (their vdW radius is small next to a C–X bond) |
| P, Ge | 1.07, 1.20 | network formers: covalent radius, so a phosphorene / GeP3 sheet reads as a solid (P–P 2.14 vs 2.24, Ge–P 2.27 vs 2.30); 0.45 × vdW left 0.6 Å holes |
| Zn | 1.28 | an oxide Zn binds O (1.98 Å), not Zn; 0.75 × covalent (0.92) left a 0.3 Å hole to O 0.68 and the slab read as floating balls |
| anything else | 0.75 × covalent | keeps metals bulky (Ir 1.06), close to the table for P/Ge |

**Space filling is an idiom, not a law.** It works for a molecule on a metal
because there is white space between the spheres. It fails for stacked slabs
whose layer spacing is smaller than the tangent diameter: a three-layer MXene
(Ti–Ti 2.32 Å, 2 × 1.20 Å radius) renders the layers as one grey mass, and no
radii table fixes that — the geometry does. Use `--radii-scale 0.8` there, or
switch to the VESTA backend, which draws small balls with sticks and keeps the
stack readable (see `pitfalls.md`).

**Adsorbate vs framework is decided by abundance, not by element class.**
H/C/N/O/S as "the molecule" breaks as soon as the substrate contains them:
Ti3C2 has 18 lattice carbons, ZnO(100) 64 lattice oxygens. `classify()` takes a
species supplying ≥ 25 % of the atoms as framework, then pulls back a
framework-species atom that carries fewer than two framework neighbours but
does touch the adsorbate (the carbonyl O in CO-on-ZnO). This is what `--anchor
auto`, `surface_pairs` and `--bonds intra` all use.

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
| `--cell-c` | compact c parameter for framing; default **auto** = atom height + `--z0` + 3 Å |
| `--z0 2` | z of the lowest atom in the visualization cell |
| `--px-per-A 55` | resample every panel to this scale — needed for a consistent composite |
| `--legend legend.json` | write the element colours of these structures, for `compose.py` |

The script makes a temporary `<stem>_viz.vasp` with the slab shifted to
z = `z0` and c = `cell_c` (a, b and all distances unchanged), opens it in
VESTA, exports the top view (default c projection) and the a-axis side view
(`-rotate_z -90 -rotate_x -90`), then crops the white margin and the
bottom-left arrow corner. It retries up to three times because VESTA
occasionally exits before flushing the PNG.

**VESTA fits each structure to the window, so px/Å is not constant** — two slabs
rendered with identical flags came out at 171 and 186 px/Å, which reads as a
9 % difference in atom size side by side. The scale is recovered from the unit
cell frame, which is drawn at exact cell coordinates: `longest_dark_run /
|screen-x component of the cell edge|`. That measurement is printed per panel and
`--px-per-A` resamples everything to one value; do not build a VESTA composite
without it. The frame also has to stay for this to work — VESTA's CLI has **no
option to hide the boundary** or the arrows (whitening the "black" entries in
`~/.VESTA/style.ini` changes nothing, the frame is not drawn from that style).
**Keep the frame** — it is the scale reference and it reads as normal VESTA
output; hiding it is not worth losing `--px-per-A`. If the user insists on no
frame, the only reliable route is VESTA's GUI (Objects → boundary off) and a
manual export.

**Use `--legend` instead of copying colours.** VESTA has its own palette (P is a
pale lilac, C is a brown, Pd a sage grey), so a Jmol/CPK legend next to VESTA
spheres is simply wrong. The flag reads the installed `elements.ini` and writes
the exact colours of the elements present.

**Leave `--cell-c` at auto.** A fixed 15 Å compact cell put a 3 Å thick
phosphorene slab in the bottom third of a tall empty box; auto sizing fills the
panel and keeps the side view readable.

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
```

**Panels carry a letter only, in the top-left corner of the picture.** The
letter is drawn inside each panel image, a few pixels in from its top-left
edge — not centred above the column: that is where the eye enters the panel, and
it stays put when an image is narrower than its cell. `title` and `subtitle` are
optional; leave them out when the manuscript caption carries that line.
Everything a letter means is printed in a key at the bottom, one line per column
tagged with both of its panel letters:

```
(a, c)  CH3OH on Ir(100), O-top site — top view (along c); side view (along a).
(b, d)  NH2 on Ir(100), N-bridge site — top view (along c); side view (along a).
```

So `label` is the **chemistry**: substrate, facet, adsorbate, adsorption site
(`CH3OH on Ir(100), O-top site`). Never reuse the input file name
(`Ir100-CH3OH-O-1-1`) — the file name says nothing about what the reader is
looking at, and the letter key is the only place the reader learns it. Read the
site off the geometry (which surface atoms the adsorbate actually sits on), not
off the folder. If two columns differ only by coverage or configuration, say so
in the label. Long entries wrap automatically; continuation lines align with
the description.

It writes `<manifest>_summary.png` and `.pdf` (300 dpi). The bottom area holds
the letter key below a thin rule and nothing else — no extra grey caption line
and no distance numbers in the panels. The **element legend is a vertical
stack** (one swatch-and-symbol row per element) right-aligned **above that
rule**, so it reads as part of the figure and never lands in the key text.
Formula digits in the key are set as **subscripts** automatically — `CH3OH`
prints as CH₃OH, `Ti3C2` as Ti₃C₂ — while facet indices keep the baseline
(`Ir(100)`, `Pd(111)`) and prose numbers are untouched (`2.039 Å`); no markup is
needed in the manifest. Each panel is
trimmed to its ink before layout (the renderer's auto-bbox margin would make it
float in white), leaving a small white border at the top-left for the letter.
Every panel is resized by **one** common factor, so render all structures with
the same `--px-per-A` and the composite keeps that scale; `cell_width`,
`top_height` and `side_height` are upper bounds, not exact sizes. Use ASCII
text; DejaVu Sans covers Å, but keep captions English and short.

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
