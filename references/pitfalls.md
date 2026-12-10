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
enlarge the spheres; use the dashed measurement line and put the label to the
side. The distance is from the file, not from the drawing.

**Label covers the bond it describes.**
Use a collision-aware placement (the script scores atom disks and a bond
corridor). If a label still lands on the contact, move it perpendicular to the
bond, not along it.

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
Use DejaVu Sans (Bold for labels, Regular for the caption). Avoid LaTeX-style
math; write `CH3OH`, `NH2`, `Å` as plain text.
