# Structure Rendering by ASE or VESTA

**A DeepSeek Harness (DSH) plugin** that bundles the
`render-structure-ase-vesta` skill for publication-quality crystal, surface,
slab, and adsorption structure figures.

Two rendering backends:

* **ASE + POV-Ray** — Jmol/CPK spheres, orthographic, pure white background,
  optional adsorbate–surface distance labels (`O–Ir 1.950 Å`; no guide lines, no
  `×N`).
* **VESTA 3.5.x** — VESTA default style, top view along **c**, side view along
  **a** (or b) with c vertical, no orientation-axis arrows.

A manifest-driven `compose.py` turns the panels into a two-row figure with
chemistry-keyed panel letters and a 300 dpi PDF. The bottom carries the letter
key under a thin rule; the element legend is a vertical stack above that rule on
the right, and formula digits in the key are set as subscripts automatically
(`CH3OH` → CH₃OH, `Ti3C2` → Ti₃C₂) while facet indices keep the baseline
(`Ir(100)`, `Pd(111)`).

## What the plugin does

On startup the bundle syncs its bundled skill into the user skill library:

```
~/.agents/skills/render-structure-ase-vesta/
```

`dsh-skill-filesystem` scans that directory, so the skill appears in the DSH
catalog without a restart. The sync is `x-version`/hash gated: a plugin upgrade
refreshes the bundled copy, but a locally edited skill is left alone.

There is **no MCP server** and no npm runtime dependency. The Python scripts
need `ase`, `numpy`, `Pillow`, POV-Ray, and (for the VESTA backend) VESTA plus
an X display.

## Install in DSH

From GitHub:

```bash
dsh plugin --profile <your-profile> add github:Naruto-q/render-structure-ase-vesta
```

From the release tarball (npm installs it globally, then the plugin manager
finds the package by name):

```bash
npm install -g https://github.com/Naruto-q/render-structure-ase-vesta/releases/download/v1.1.7/render-structure-ase-vesta-1.1.7.tgz
dsh plugin --profile <your-profile> add render-structure-ase-vesta
```

For plugin development, point the plugin manager at a local checkout if your
DSH build supports local paths.

After the next start, the skill is available as `render-structure-ase-vesta`.

## Use as a plain skill (no DSH)

The skill is self-contained under `skills/render-structure-ase-vesta/`. Copy or
unzip that directory into any agent skill root (`~/.dsh/skills/`,
`~/.agents/skills/`, a project `.dsh/skills/`, or another agent's skills
folder). `SKILL.md` has the full instructions.

## Quick start

```bash
# ASE + POV-Ray, with O/N–surface distance callouts
python scripts/render_ase.py POSCAR --out figs --annotate --anchor O

# VESTA default style, top + a-axis side view
VESTA_BIN=/path/to/VESTA-gui python scripts/render_vesta.py POSCAR --out figs

# two-row composite (edit examples/manifest_*.json first)
python scripts/compose.py examples/manifest_vesta.json
```

All paths above are inside `skills/render-structure-ase-vesta/`.

## Layout

```
package.json                 DSH plugin manifest (dsh.bundle.patch)
index.js                     syncs the bundled skill into ~/.agents/skills
cordis.patch.yml             plugin insertion row
skills/render-structure-ase-vesta/
  SKILL.md                   full agent instructions and hard rules
  scripts/render_ase.py      ASE + POV-Ray renderer
  scripts/render_vesta.py    VESTA CLI renderer + crop
  scripts/compose.py         manifest-driven composite
  references/pitfalls.md     failure modes and fixes
  examples/                  manifest templates
```

## Hard rules encoded in the skill

* Only the lowest adsorbate atom (O of CH3OH, N of NH2) binds the surface; no
  H–metal or metal–metal sticks. The consequence: an ASE-rendered metal slab is
  a pile of space-filling spheres with no visible layer stacking — use the
  VESTA backend when the lattice has to be readable.
* Top = along c; side = along a or b with c vertical.
* White background, no axis vectors in the final panels.
* Adsorbate–surface distances are printed to 3 decimals; no guide lines, no
  multiplicity suffix.
* VESTA's CLI export is raster (its EPS is a bitmap in PostScript); the PDF is
  300 dpi raster, not vector.

## Tested on

VESTA 3.5.8 (Linux/GTK3), POV-Ray 3.7.0.10, ASE 3.30, Python 3.12,
Debian/Ubuntu with GNOME/XWayland.

## License

MIT. The bundled skill is also usable outside DSH.
