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
enlarge the spheres; the annotation places the distance label beside the
contact and draws no guide line at all. The distance is from the file, not from
the drawing.

**Label covers the atom pair it describes.**
`place_label` scores candidate positions against every atom disk (the anchor
and its bonded metals weigh 6×) plus a border penalty, and keeps the cheapest.
The disk penalty is linear in penetration depth, so a slight touch never beats
moving the box into free space. If a label still lands on the contact, the
anchor is probably boxed in by spheres on all sides — raise `--width` (more
pixels per atom) or crop the view.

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
coloured atoms; or build a compact visualization cell (c = 15 Å, slab shifted
to z = 2 Å) so the cell centre is near the slab.

**The side view is at an arbitrary angle.**
Use `-rotate_z -90 -rotate_x -90` for a view along **a** with c vertical, or
`-rotate_x -90` for a view along **b**. Check the axes indicator before
cropping.

**The unit-cell box dominates the side view.**
VESTA draws the full c cell (vacuum included). Crop to coloured atoms: exclude
grey/black cell lines with a saturation mask (`max-min > 35`) instead of a
brightness mask; this removes the cell box and keeps the atoms.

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
