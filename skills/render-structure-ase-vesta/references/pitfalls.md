# Pitfalls and fixes

## ASE + POV-Ray

**`UnknownFileTypeError` on a POSCAR without extension.**
VASP cache files often have no suffix. Read them with
`ase.io.read(path, format='vasp')`; the script tries `vasp`, `cif`, `xyz`.

**POV-Ray cannot find the `.pov` file.**
ASE writes a relative `Input_File_Name` into the `.ini`. `POVRAYInputs.render()`
runs `povray` in the current directory, so `chdir` to the directory containing
the `.pov` before rendering (the script does this).

**Background is transparent/black.**
`POVRAY(..., transparent=True)` is the default. Pass `transparent=False` and
`background='White'`; otherwise the PNG has an alpha channel and viewers show
black or checkerboard.

**Atoms look disconnected.**
With no bond sticks, use space-filling radii (the default table: Ir 0.99,
C 0.77, O 0.68, N 0.70, H 0.54). With ball-and-stick radii, the molecule looks
like floating balls.

**A short adsorbate–metal bond disappears inside the spheres.**
The O–Ir distance can be shorter than the sum of the drawing radii. Do not
enlarge the spheres; the annotation writes the pair name and the distance
(`O–Ir 1.950 Å`) beside the contact and draws no guide line at all. The number
is from the file, not from the drawing.

**Label covers the atom pair it describes.**
`place_label` scores candidate positions against every atom disk (the anchor
and its bonded metals weigh 6×) plus a border penalty, and keeps the cheapest.
The disk penalty is linear in penetration depth, so a slight touch never beats
moving the box into free space. If a label still lands on the contact, the
anchor is probably boxed in by spheres on all sides — raise `--width` (more
pixels per atom) or crop the view.

**Label escapes to the far edge of the slab.**
Space-filling spheres leave no free space next to a buried contact, and the box
only needs a gap — it will happily walk to the bottom of the slab, where it
reads as if it described a bottom-row atom. Two fixes, both applied by default:
`--annotate` pads the bbox to 1.5 (vs 1.18), and the ring search uses 30°
steps out to 6.2 box-heights with a 0.30 distance weight so the box prefers
near-contact free space. If a panel is still tight, render it alone with a
larger `--px-per-A` — the label stays in the vacuum above the adsorbate.
(The label is `<adsorbate>–<surface> <d> Å`, so even a walked label is
unambiguous; the placement only decides *where*, never *what*.)

**`--anchor auto` used to pick a methyl hydrogen.**
It took the lowest H/C/N/O/S atom. In CH3OH-on-Ir(100) one methyl H sits at
z = 12.70 while the O that actually bonds is at z = 12.87, so the label read
`H–Ir 2.022 Å`. It now takes the organic atom closest to any surface atom
(minimum image), with H considered only when there is no heavier atom:
`O–Ir 1.950 Å`. On an oxide support "closest to the surface" can still land on
a lattice O, so pass the adsorbate element explicitly there.

**POV-Ray warning about `VESTA.ini` / missing config.**
That warning is from VESTA, not POV-Ray. POV-Ray only needs its own `povray.conf`
(absent is fine).

## VESTA

**VESTA exits immediately / no PNG.**
VESTA writes configuration to `$HOME`. If `$HOME` is not writable (sandbox,
read-only mount), redirect `HOME`, `XDG_CONFIG_HOME`, `XDG_CACHE_HOME`,
`XDG_DATA_HOME` into a writable directory. The script uses
`<out>/_work/vesta_home`.

**The installation directory is read-only.**
VESTA normally runs from its install directory (`startvesta.sh` does `cd`).
If that directory is read-only, copy the whole installation to a writable
location and pass `--vesta /path/to/copy/VESTA-gui`; keep the `lib*.so`
symlinks intact and set `LD_LIBRARY_PATH` to that directory.

**Export sometimes produces a 0-byte or truncated PNG.**
VESTA creates the file before it finishes writing. Wait several seconds after
the file appears, verify with Pillow, and retry. The script waits 4 s and
retries three times.

**The a/b/c arrows are still visible.**
`VECTS 0.000000` in a `.vesta` file does not hide them (VESTA ignores/clamps
it). They are drawn in screen space at the bottom-left; crop them away with
the bottom-left mask, or arrange the view so they sit in the white margin.

**`-scale_width_to` after a rotation moves the structure out of frame.**
VESTA zooms about the cell/view centre; after a rotation the slab may not be
there. Do not zoom after rotating. Export at the default zoom and crop to the
coloured atoms; or build a compact visualization cell (c auto, slab shifted to
z = 2 Å) so the cell centre is near the slab.

**The side view is at an arbitrary angle.**
Use `-rotate_z -90 -rotate_x -90` for a view along **a** with c vertical, or
`-rotate_x -90` for a view along **b**. Check the axes indicator before
cropping.

**Keep the unit-cell box — do not try to remove it.**
`VECTS 0.000000` is ignored, and setting the "black" colours in
`$HOME/.VESTA/style.ini` changes nothing: the frame is **not** drawn from that
style file (the install-dir `style/default.ini` is only a read-only template, so
editing it is doubly useless). Hiding the boundary exists only in the GUI
(*Objects → Boundary*), which the CLI cannot reach. Keep the frame: it is also
the scale reference (see next entry) and it reads as normal VESTA output.

**Crop with a brightness mask, not a saturation mask.**
An earlier version excluded `max-min > 35` pixels to drop grey cell lines — but
VESTA's P is a pale lilac and Pd a sage grey, so the mask ate whole atoms and
left a water molecule floating in white. Use `max(r,g,b) < 246` (plus the
bottom-left arrow exclusion) to find ink; light atoms survive.

**VESTA auto-fits the structure, so px/Å is not constant.**
Two slabs exported with identical flags came out at 171 and 186 px/Å — a 9 %
atom-size difference in one composite. Recover the scale from the unit-cell
frame, which is drawn at exact cell coordinates: `longest dark run / |screen-x
component of the cell edge|`. Print it per panel and resample every panel to one
`--px-per-A`. This is why the frame stays.

**EPS is not vector.**
VESTA's `-export_img out.eps` writes a bitmap (`colorimage`) wrapped in
PostScript. A PDF built from it is raster. True vector requires the GUI
*File → Export Vector Image…*, which is not part of the command-line interface.

## Composite

**Panels have different aspect ratios.**
Fit each panel to a fixed row height and centre it in its cell; do not stretch.
A top view is typically 1.6–1.7:1, a VESTA a-axis side view 0.8–0.95:1.

**Text disappears or looks soft.**
Render the composite at the final pixel size; keep the PNG at 300 dpi. Pillow's
PDF export stores the raster, so do not upscale a small composite.

**Fonts.**
Use DejaVu Sans (Bold for panel letters, Regular for the key). Avoid LaTeX-style
math; write `CH3OH`, `NH2`, `Å` as plain text.

## Review fixes in 1.1.1 (2026-12)

* **`--side-axis b` was a shear, not a rotation.** The old matrix
  `[[1,0,-0.5],[0,0,0.866],[0,1,0]]` has non-unit rows (|row0| = 1.118) and
  det = 0.866, so `depth = -0.5a + 0.866b`: two atoms separated only along **a**
  ended up 0.5·a apart in depth, and the renderer drew far atoms in front of
  near ones. The 2D axes were accidentally right (x = a, y = c); only the depth
  column was wrong. A rotation matrix here is read **by column** (screen x,
  screen y, depth) and must be orthonormal: now `[[1,0,0],[0,0,-1],[0,1,0]]`.
* **Hard-coded font path.** `annotate()` called
  `ImageFont.truetype('/usr/share/fonts/truetype/dejavu/...')` with no guard, so
  `--annotate` died with `OSError` anywhere else. Now `load_font()` walks a
  platform list (DejaVu → Arial on Windows/macOS → Pillow's scalable
  `load_default(size)`). The same helper replaced the `FB`/`FR` constants in
  `compose.py`.
* **`'poscar'` is not an ASE format.** `read_structure()` listed it last, so the
  fourth attempt always raised and the error message reported a bogus last
  exception. Removed; ASE accepts `vasp`, `cif`, `xyz`.
* **The arrow mask only affects the bbox.** In `crop()` the bottom-left region
  is excluded from the mask, not erased from the pixels, so arrows inside the
  crop box survive. The docstring still claimed they were "cropped away". Now
  the script warns when the crop reaches that corner, and raises a clear error
  on an all-white export instead of `ValueError: zero-size array`.
* **`--vesta` default was a personal path.** `DEF_VESTA` pointed at
  `/home/uer/soft/vesta/...`. Now resolved from `--vesta`, `$VESTA_BIN`, `PATH`,
  common install dirs and `~/soft/vesta/*/VESTA-gui`.
* **Tilted c silently sheared the viz cell.** `make_viz_cell()` sets
  `c = (0, 0, cell_c)`; that is only valid when c ∥ z. Monoclinic/triclinic
  CIFs now trigger a warning instead of a quietly wrong cell.
* **`compose.py` could overflow the cell.** A wide panel (aspect > cell_width /
  height) overlapped its neighbour with no warning; panels are now sized by one
  common factor that also respects `cell_width`. The legend also drops below
  the subtitle when a long title would run into it, missing manifest keys give a
  readable error, and the docstring example no longer uses the obsolete
  `_left.png` name.
* **Labels were sized as a fraction of the canvas.** `31 × width/1800` gave 9 px
  text once the panel was scaled down for a composite. `--label-size` is now a
  plain pixel size (31 px ≈ 7.5 pt at 300 dpi).

## One scale for the whole figure (2026-12)

**`--width` does not fix the scale.** `auto_bbox_size` fits the structure into the
canvas, so two structures rendered at the same `--width` come out at different
px/Å: measured here, a 2×2 Ir(100) slab with CH3OH was 171 px/Å while the NH2
one was 192 px/Å — an 11 % difference in atom size, invisible in isolation and
obvious side by side. Use `--px-per-A` (e.g. 72 for a panel that ends up ~540 px
tall, 180 for a standalone large panel); the canvas size then follows the
content and every structure shares one scale.

**`compose.py` normalises with ONE factor, not per panel.** Scaling each panel
to the row height individually silently re-introduces the mismatch. The script
now takes `k = min(top_height/h, side_height/h, cell_width/w)` over all panels,
resizes everything by that single k, and bottom-aligns the panels inside each
row so the substrate sits at the same screen height even when an adsorbate
makes one crop taller. `cell_width` and the row heights are then upper bounds,
not exact sizes.

**Label size must not be a fraction of the canvas.** Sizing the font as
`31 × width/1800` looked right on a 1800 px render and came out at 9 px in a
composite that had been scaled to 0.46. Keep `--label-size` in pixels: the PNG
carries 300 dpi, so 31 px is a constant ~7.5 pt, and every panel keeps matching
text.

**Panel letters belong in the picture, not above the column.** Centred above
each image, `(a)` sits over the cell rather than the panel: with a narrow image
and a wide cell it drifts away from the structure, and when the column widths
differ the letters stop looking like a set. They are now drawn inside each panel
at its top-left corner (drawn after the paste, so they land on top), and the row
gap shrank from 110 px (it existed only to hold the letter row) to 64 px.

**The element legend belongs above the rule, not in the key block.** A
horizontal legend on the title/subtitle line collided with a long title, then a
vertical one in the bottom-right corner of the key block competed with the key
text for the same width (the key had to be wrapped short to keep the column
free, which broke a two-line key into four). It is now a vertical stack,
right-aligned, in a band reserved between the bottom row and the rule: it reads
as part of the figure, the key uses the full width, and neither can collide
whatever the number of elements or key lines.

**Formula digits are subscripts; facet indices are not.** `compose.py` splits
the key text into runs: a token that is a sequence of element symbols plus
digits (`CH3OH`, `Ti3C2`, `H2O`) gets its digits set as subscripts in a smaller
font, while digits inside parentheses (`Ir(100)`, `Pd(111)`) and numbers that do
not start with an element symbol (`2.039 Å`, `0.25 ML`) stay on the baseline.
Wrapping still measures the full-size font, so a subscript never pushes a line
past the margin.

**Trim the auto-bbox margin, but not symmetrically.** Each render carries
`auto_bbox_size` white margin; in a composite the panel then floats in white and
the letter ends up far from the structure. `trim_content()` crops to the ink
(threshold 6/255, so POV-Ray's anti-aliased edges do not count) and adds a
34–38 px top/left border back for the letter. A symmetric crop about the image
centre was tried first and rejected: allocating the label margin on both sides
inflates the raw panel, which lowers the shared k in the fixed-height cell, and
the structures came out *smaller* than with no trim at all (k 0.774 vs 0.917 on
the same set). Asymmetric is safe because the label box is small next to the
silhouette — re-centring on the ink moved the substrate by ~5 px.

## Radii: verify, do not trust the table (2026-12)

**H at 0.54 Å was visibly too big.** The table was 0.45 × Bondi vdW, which is
fine for C/N/O (C–C 1.54 = 2 × 0.77, C–O 1.43 vs 1.45) but wrong for hydrogen:
vdW H (1.20) describes an unbonded atom. 0.54 + 0.77 = 1.31 Å against a 1.09 Å
C–H bond buries H 0.2 Å inside C, so it draws as a ball 0.77 × the N radius and
reads as oversized. 0.36 makes X–H contacts touch (C–H 1.13, N–H 1.06,
O–H 1.04, S–H 1.24 — a hair of a gap). Check any new element the same way:
`r_A + r_B` should be close to the typical A–B bond length, computed from
`radius_of()`, not eyeballed.

**P and Ge need covalent radii, not 0.45 × vdW.** A phosphorene P–P bond is
2.24 Å; 2 × 0.81 = 1.62 Å left the sheet as separated balls, and GeP3 looked
like a pile rather than a layer. P 1.07 and Ge 1.20 (covalent) give P–P 2.14 and
Ge–P 2.27 against 2.24 / 2.30, so the layer reads as a connected solid. This is
the one place the "0.45 × vdW" rule is deliberately broken: a network former is
not a molecule.

**A relaxed bridge site prints two labels 0.003 Å apart.** 1.857 and 1.860 Å are
the same contact; two boxes side by side look like a mistake. Contacts of the
same element within 0.02 Å now share one label, printed as their mean.

**Label over a sphere rim.** The base disk weight was 1.0, so one cheap contact
with a big Ge sphere still beat moving the box into the white margin; the box
was pasted over an atom. Weight 2.0 (the anchor and its bonded atoms stay at
6.0) pushes it out.

**GASCAP's cache holds generated, not always relaxed, geometries.** The
`*-N-1-1` entries on GeP3/bP sit at a fixed 1.49 Å from the surface, which is a
placement height, not a bond (C–Ge should be ~1.95). Pick entries whose anchor
distance is chemically sane (`Pt111-H2O-O-2-1` O–Pt 2.050, `GeP3-CO-C-5-1`
C–Ge 2.053, `bP-H2O-O-2-1` O–P 1.857) before using them in a figure — otherwise
the number in the label is wrong even though the render is right.

**The anchor distance is not enough — check the molecule itself.** Every
`ZnO100-*` entry in the 0.8 cache is an unrelaxed placement: NH3 on ZnO(100)
comes out with N–O 1.274 Å and NO/NO2 with N–O(lattice) 1.169/1.212 Å, i.e. the
molecule is pushed into the lattice, and the same N also "bonds" a Zn at 2.15 Å.
The picture renders fine and is chemically nonsense. Print the intramolecular
distances (C–O 1.14, N–O 1.17/1.21, N–H 1.02) before trusting a file; a
physically impossible neighbour pair is the cheapest warning that the geometry
is a placement, not a minimum.

**Three-layer slabs merge under space filling.** MXene Ti3C2 has Ti layers
2.32 Å apart and a 1.20 Å Ti radius, so the projected diameter (2.40 Å) exceeds
the layer spacing and the side view becomes one grey mass; the top view loses
the hexagon because three Ti layers overlap in projection. `--radii-scale 0.8`
separates them (0.96 Å radius, 1.9 Å diameter). Do not push the scale to fix
one structure and then reuse it for a compact molecular slab in the same figure:
one scale per figure, so pair MXene with something that tolerates 0.8, or use
the VESTA backend for the layered panel.

**A slab that reaches its own corner puts the panel letter on an atom.**
`trim_content` keeps only the letter margin (38/30 px); a Pt(111) top view fills
that corner and `(b)` was drawn straight over a sphere. The letters are now
drawn with a 5 px white stroke, which keeps them legible on any background.

**One global bond cutoff invents bonds.** `--bonds intra` used to test every
adsorbate pair against 1.8 A. In NH3 the H...H contact is 1.64 A, so all three
hydrogens were joined by sticks, and since two of them sit on opposite sides of
the nitrogen, one stick ran straight across the N sphere: ammonia read as a
blue ball with a bar through it. The threshold is now pair-specific,
1.25 x the covalent radii sum, which keeps the real bonds and rejects the
contact pairs:

| pair | typical length | cutoff |
|---|---|---|
| N-H | 1.02 | 1.28 |
| C-H | 1.09 | 1.34 |
| O-H | 0.96 | 1.21 |
| C-C | 1.54 | 1.90 |
| N-O | 1.21 | 1.71 |
| H...H | 1.64 | 0.78 |

H2 (0.74 A) is still bonded, so the rule does not simply forbid H-H; it only
refuses the through-space contact. VESTA's own bond search never had this
problem, which is why only the ASE panel showed the triangle.
