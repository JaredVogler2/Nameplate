# Print guide — JARED / VOGLER slim black nameplate, rev. JV-S1

**Status: PRINT-READY PROVISIONAL.** The files are digitally verified
(geometry, mesh, rays, one real slicer run with a generic profile). Nothing has
been printed. Print the coupon first — [PHYSICAL_TEST.md](PHYSICAL_TEST.md).

## 1. What you print

| # | File (slice this) | Size on the bed × build height | Qty | Material |
|---|---|---|---|---|
| 1 | `output/slim/stl/coupon_C1_print.stl` | 62.0 × 47.0 mm × 26.0 mm | 1 | black PLA or PLA+ |
| 2 | `output/slim/stl/nameplate_JV-S1_print.stl` | 203.2 × 47.0 mm × 26.0 mm | 1 | black PLA or PLA+ |

One material, one colour, one extruder. No colour change, no paint, no inserts,
no hardware, no glue, no supports, no brim. The nameplate is a single piece.

Editable geometry: `output/slim/step/nameplate_JV-S1.step`, `coupon_C1.step`
(design frame: X length, Y depth with the front face at y = 0, Z up).
Source: `src/nameplate_slim/`, rebuild with `scripts/build_release.py`.

## 2. Orientation — do not rotate the STL

The `*_print.stl` files already lie the way they must be printed:

```
        build direction (Z of the printer)
            ^
            |      ______ foot (26 mm tall)
            |     |      |
   front -> |_____|      |____________________
   face     |                                 |  plate (10.4 mm tall)
   (last    |_________________________________|
   layer)   ================ BED =============   <- BACK face of the nameplate on the bed
```

- The **back** face is on the bed; the **front** face (the one you look at) is the
  top surface of the 10.4 mm plate; the foot rises to 26 mm along one long edge.
- In this orientation the channel walls lean up to about 51° from vertical
  (only about 11 mm³ of material leans more), the longest unsupported span
  inside a layer is about 9 mm, and no support is needed (checked layer by
  layer on the model and in the slicer).
- Printing it upright (as it stands on the desk) is **not** recommended: every
  letter top would become a bridge and the counters would start in mid-air.

## 3. Slicer settings (baseline — tune to your printer and spool)

| Setting | Value | Why |
|---|---|---|
| Nozzle | 0.4 mm | design basis |
| Layer height | 0.20 mm (0.16 mm also fine) | the 10.4 mm plate is a whole number of layers at both; channel walls are staircases of this height |
| First layer | 0.20 mm, slow (≈ 20 mm/s) | large flat first layer with many small islands of plastic between openings |
| Perimeters / walls | 3 | blades (0.9–1.0 mm) print as two lines; do **not** enable anything that drops thin walls |
| Thin walls | Arachne / "variable line width" ON (or "detect thin walls" ON in classic) | keeps the 0.9–1.0 mm blades |
| Top / bottom layers | 5 top, 4 bottom | the front face is a top surface |
| Top surface pattern | monotonic lines, **along the long axis** (fill angle 0°) | gives the front a fine, even, brushed look; ironing is optional |
| Infill | 15 % gyroid (anything 10–20 %) | almost everything is walls anyway |
| Supports | **off** | none needed; supports inside the channels could not be removed |
| Brim / skirt | off (skirt optional if it fits) | 203 × 47 mm of bed contact; a brim would also have to be cut out of every opening |
| Elephant-foot compensation | 0.1–0.2 mm | the back openings are on the bed; the model already has a 0.4 mm chamfer round the back face |
| Seam | rear / aligned | keeps seams out of the letter edges |
| Speeds | outer wall ≈ 25 mm/s, inner ≈ 40 mm/s, small perimeters ≈ 20 mm/s | clean letter edges and leaning walls |
| Cooling | 100 % from layer 2 | the oblique channel walls lean up to ≈ 51° |
| Temperature | as recommended for your black PLA / PLA+ spool (typically 205–220 °C nozzle, 55–60 °C bed) | — |
| Retraction | tuned so no strings cross the openings | strings in the letters are the most likely cosmetic defect |
| "Avoid crossing perimeters" | on | fewer strings across openings |
| Scale | **100 %** — never scale | the optics depend on real millimetres |

Matte black PLA hides layer lines and fingerprints best. Any ordinary opaque
black PLA or PLA+ works; the design does not rely on gloss.

## 4. Does it fit your printer?

Footprint 203.2 × 47.0 mm, build height 26.0 mm.

| Bed | Fits straight (≥ 5 mm margin) | Note |
|---|---|---|
| 220 × 220 mm | yes | 8.4 mm each end along X |
| 235 × 235, 250 × 210, 256 × 256, 300 × 300 mm | yes | — |
| 180 × 180 mm | **no** | only diagonally with about 1.5 mm to spare — not recommended; ask for a two-piece keyed version instead of scaling |

Your printer's real usable area can be smaller than the nominal bed (clips,
purge line, kinematics). Check it in the slicer before printing; that check is
still open because the printer is not known (see STATUS.md).

## 5. What the slicer check showed (generic profile, not your printer)

PrusaSlicer 2.7.2, 0.4 mm nozzle, 0.2 mm layers, 3 walls, 15 % gyroid, no
supports, no brim. Figures are the slicer's own; full tables in
[RESULTS.md](RESULTS.md) §9, pictures in `output/slim/renders/slicer/`.

- no support material generated for either part;
- **no plastic laid inside any opening** on any checked layer (excess = 0.00 mm²);
- thin features (blades, thin walls) printed: at most 2.5 mm² per layer without
  plastic, out of 135–485 mm² of thin features in the plate layers;
- slicer's own figures for that generic profile: nameplate 5 h 15 min and 53 g,
  coupon 1 h 47 min and 18 g — treat them as an order of magnitude for your
  machine.

## 6. After printing

1. Let the bed cool; the part releases on its own. Do not pry at the foot.
2. Check every opening against the light. Remove strings with a fingernail or a
   short pass of hot air; do not sand the front face.
3. The letters need no finishing. Do not paint anything — a second colour is
   not part of the design.
4. Stand it on the desk, foot towards the viewer, with a light or neutral
   surface behind and under it.

## 7. Where to stand

Designed for an eye about 700 mm away and about 15° above the plate.

- **VOGLER**: straight in front.
- **JARED**: 45° to the right of straight ahead (the viewer moves to *their*
  right), same distance and height.

View zones (simulated): VOGLER reads with at least 85 % of its letter area
from 6° left to 8° right of straight ahead, JARED from 41° to 48°; details in
[FINAL_REPORT.md](FINAL_REPORT.md) §4. Between about 20° and 33° both words are
partly visible — that transition is inherent.

## 8. Reproduce the files

```bash
uv venv --python 3.13 .venv
```

```bash
. .venv/bin/activate
```

```bash
uv pip install -r requirements.lock && uv pip install -e .
```

```bash
sh scripts/build_all.sh
```

`scripts/build_all.sh` lists every step (tests, CAD, verification, slicer
check, studies, renders, manifest) so each can also be run on its own; the
whole run takes about two hours on four cores. The slicer check needs
`prusa-slicer` on the PATH and the OCR check needs `tesseract`; each is skipped
with a clear note if absent.
