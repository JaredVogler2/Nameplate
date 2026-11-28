# Print guide — JARED / VOGLER slim black nameplate, rev. JV-S1

**Status: PRINT-READY PROVISIONAL.** The files are digitally verified
(geometry, mesh, rays, one real slicer run with a generic profile). Nothing has
been printed. Print the coupon first — [PHYSICAL_TEST.md](PHYSICAL_TEST.md).

## 1. What you print

| # | File (slice this) | Size on the bed × build height | Qty | Material |
|---|---|---|---|---|
| 1 | `output/slim/stl/coupon_C2_print.stl` | 62.0 × 47.0 mm × 26.0 mm | 1 | black PLA or PLA+ |
| 2 | `output/slim/stl/nameplate_JV-S1_print.stl` | 203.2 × 47.0 mm × 26.0 mm | 1 | black PLA or PLA+ |

One material, one colour, one extruder. No colour change, no paint, no inserts,
no hardware, no glue, no brim, and **supports off**. The nameplate is a single piece.

Editable geometry: `output/slim/step/nameplate_JV-S1.step`, `coupon_C2.step`
(design frame: X length, Y depth with the front face at y = 0, Z up).
Source: `src/nameplate_slim/`, rebuild with `scripts/build_release.py`.

## 1a. Filament — ELEGOO Matte PLA, Matte Black

You bought **ELEGOO Matte PLA, Matte Black** (1.75 mm, 1 kg; 2026-11-28).
That is the design material: opaque, black and matte. The letters are holes,
so they read only as clearly as the face around them is dark, and a matte face
reflects the room less than a glossy one. Print the coupon and the nameplate in
it: about 19 g + 53 g of the spool (generic slicer figures).

Settings for it (the full ElegooSlicer recipe is in §4):

- Nozzle about 210 °C, bed 55–60 °C. Third-party listings of ELEGOO's data give
  190–230 °C and a bed of 50–66 °C for this filament.
- Matte PLA contains matting additives, and users report that its layers bond
  less well than plain PLA's (forum reports, not tested here). This part asks
  little of its layer bonds: it carries only its own weight, and the blades
  span their openings within each layer. Still, let it cool on the plate before
  taking it off, and clean strings out of the openings gently.
- The coupon tunes the temperature (PHYSICAL_TEST §2): if the overhang rung
  droops, print 5 °C cooler; if the print splits along a layer line, print
  5–10 °C hotter and a little slower.
- Keep the spool dry (sealed bag with desiccant between prints): damp filament
  strings more and bonds worse.
- The cardboard spool probably has no RFID tag, so set the type and colour of
  its CANVAS slot by hand.

For reference, the other spools you have, simulated on the same geometry
([RESULTS.md](RESULTS.md) §10.1, [figure](figures/materials_comparison.png)):

| Spool | Letters vs face, VOGLER / JARED (room light) | Verdict |
|---|---|---|
| matte black PLA (your ELEGOO Matte PLA: the design material) | 30× / 26× brighter; still 22× with a window lighting the face | **use this** |
| ELEGOO Rapid PETG, black | 18× / 15× (simulated with an assumed glossy surface) | not needed: glossier (the face and foot mirror the room), strings and droops more, and outside the brief's "black PLA / PLA+ only" rule |
| ELEGOO PLA+, white | 2.3× / 2.6×, and 1.8× with light on the face (translucency not even simulated) | not for the nameplate: the letters wash out and thin white walls let light through |

## 2. Orientation — do not rotate the STL

The `*_print.stl` files already lie the way they must be printed:

Seen from one end (the part is 203.2 mm long into the page):

```
   build direction (printer Z)
   ^
26 +   __              foot: 2 mm thick at the top, 6 mm where it meets the plate,
   |  |  \             flush with the long edge that stands on the desk
   |  |   \
   |  |    \
10 +  |     \__________________________________________________
   |  |   plate, 10.4 mm: its top surface is the FRONT face     |
   |  |   (the face you look at, printed last)                  |
 0 +  |________________________________________________________|
      ============= BED: the BACK face of the nameplate lies here =====
      ^ edge that stands on the desk          <---- 47 mm across the bed ---->
```

- The **back** face is on the bed; the **front** face (the one you look at) is the
  top surface of the 10.4 mm plate; the foot rises to 26 mm along the long edge
  that stands on the desk.
- **Supports must be OFF.** The letter channels run up through the plate. Most
  channel walls lean less than 50° from vertical (2 379 mm² between 45° and
  50°); about 150 mm² near the left end of JARED leans 50°–60°. That is the one
  place where a printer may leave a slightly rough or drooping surface inside
  the J and the A; the coupon's overhang rung shows in advance how your printer
  does. A slicer's support generator would fill the letter channels with about
  7.6 cm³ of support that could never be removed, so leave supports off even if
  the slicer warns about overhangs.
- Where a blade crosses an oblique channel, the blade restarts over the channel
  as a short bridge, up to about 9 mm long. PLA bridges that distance easily
  with the fan on.
- Printing it upright (as it stands on the desk) is **not** recommended: about
  1 900 mm² of letter tops would print as flat ceilings over air.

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
| Supports | **off** — even if the slicer warns about overhangs | the steepest channel walls lean 50°–60° (about 150 mm²); overhangs like that usually print in PLA with the part fan on (general experience, not tested here — the coupon's row 4 shows how your printer does); support inside the channels could never be removed and would block the letters |
| Brim / skirt | off (skirt optional if it fits) | 203 × 47 mm of bed contact; a brim would also have to be cut out of every opening |
| Elephant-foot compensation | 0.1–0.2 mm | the back openings are on the bed; the model already has a 0.4 mm chamfer round the back face |
| Seam | rear / aligned | keeps seams out of the letter edges |
| Speeds | outer wall ≈ 25 mm/s, inner ≈ 40 mm/s, small perimeters ≈ 20 mm/s | clean letter edges and leaning walls |
| Cooling | 100 % from layer 2 | the oblique channel walls lean 38°–51° from vertical, and about 150 mm² of them up to 60° (§2) |
| Temperature | as recommended for your black PLA / PLA+ spool (typically 205–220 °C nozzle, 55–60 °C bed) | — |
| Retraction | tuned so no strings cross the openings | strings in the letters are the most likely cosmetic defect |
| "Avoid crossing perimeters" | on | fewer strings across openings |
| Scale | **100 %** — never scale | the optics depend on real millimetres |

Matte black PLA hides layer lines and fingerprints best. Any ordinary opaque
black PLA or PLA+ works; the design does not rely on gloss.

## 4. Your printer — ELEGOO Centauri Carbon 2 Combo

Fits easily: the 256 × 256 mm bed leaves 26 mm at each end of the 203.2 mm
part and the 26 mm build height is a tenth of the 256 mm available. Stock
0.4 mm nozzle = the design basis. Use either side of the PEI plate (the back
face lies on it and is not seen; the smooth side gives a flatter back).

Slicing in ElegooSlicer (it is based on OrcaSlicer; names below are Orca's):

1. Printer: Centauri Carbon 2, 0.4 mm nozzle. Filament: your ELEGOO Matte
   PLA. Pick ElegooSlicer's ELEGOO PLA Matte profile if your version lists one,
   otherwise ELEGOO PLA, and set the nozzle to about 210 °C and the bed to
   55–60 °C (§1a). Process: 0.20 mm standard.
2. Import `output/slim/stl/nameplate_JV-S1_print.stl` (or the coupon) as it is.
   Do **not** auto-orient, do not scale.
3. Change from the defaults:

| Setting (ElegooSlicer / OrcaSlicer) | Value | Why |
|---|---|---|
| Support → Enable support | **off** | supports would end up inside the letter channels (§2) |
| Quality → Overhangs → Make overhangs printable | **off** (default) | it would add material to the steep channel walls |
| Others → Brim type | **No-brim** | 203 × 47 mm of bed contact; a brim would have to be cut out of every opening |
| Strength → Wall loops / Top / Bottom shell layers | 3 / 5 / 4 | as §3 |
| Strength → Sparse infill | 15 %, gyroid | as §3 |
| Speed → Outer wall / Inner wall | about 60 / 120 mm/s to start | the CC2's defaults are tuned for speed; clean letter edges and thin blades want a slower outer wall. §3's 25 / 40 mm/s are for slower, generic printers; if the coupon shows ragged letter edges or strings, go down towards them |
| Speed → Slow down for overhangs | on (default) | the oblique channel walls overhang 45°–60° |
| Filament settings → Cooling | part fan 100 % from layer 2 (usually already the PLA default) | helps the overhangs and the short blade bridges |
| Quality → Seam position | Back (or Aligned) | keeps seams out of the letter edges |
| Quality → Elephant foot compensation | 0.15 mm | the openings start on the bed |
| Quality → Avoid crossing walls | on | fewer strings across openings |
| Strength → Top surface pattern | Monotonic line (solid infill direction 0°, along the long axis, if your version offers it) | the front face is the top surface; even, brushed look |
| Quality → Wall generator | Arachne (default) | keeps the 0.9–1.0 mm blades as continuous lines |

4. Multicolour: use **one** CANVAS slot for the whole part. With a single
   filament on the plate no prime tower is made; check that none appears.
5. Keep the chamber cool for PLA: on the original Centauri Carbon, ELEGOO's
   label on the lid says to remove the top cover for PLA. I found no
   CC2-specific statement, so follow your manual; open the door or top if it
   allows. A warm chamber softens PLA, and that matters here for the overhangs
   and the blade bridges.

ElegooSlicer's time and filament figures will differ from the generic
estimate in §5; the generic profile is deliberately slow, so expect a shorter
time and about the same weight. Trust ElegooSlicer's figures.
This printer-specific slice has not been run here — ElegooSlicer is not
available in this environment — so your slice preview is the check: look at
the layers around 5–10 mm for strings or extrusion inside the openings.

Other printers: the part needs a bed of at least 220 × 220 mm (8.4 mm margin
at each end); it does **not** fit 180 × 180 mm, except diagonally with about
1.5 mm to spare — ask for a two-piece keyed version instead of scaling.

## 5. What the slicer check showed (generic profile, not your printer)

PrusaSlicer 2.7.2, 0.4 mm nozzle, 0.2 mm layers, 3 walls, 15 % gyroid,
supports off, no brim. Figures are the slicer's own; full tables in
[RESULTS.md](RESULTS.md) §9, pictures in `output/slim/renders/slicer/`. The
toolpaths of 11 of the 130 layers were compared with the model's
cross-section:

- no extrusion lies more than 0.2 mm inside any opening on those layers;
- thin features (blades, thin walls) printed: at most 2.5 mm² per layer without
  plastic, out of 135–485 mm² of thin features in the plate layers;
- the slicer itself marks only 36 mm of perimeter (out of 130 m of external
  perimeter) as printed over air;
- with supports switched on, the slicer would add 7.6 cm³ of support, almost
  all inside the letter channels — the reason they stay off;
- slicer's own figures for that generic profile: nameplate 5 h 15 min and 53 g,
  coupon 1 h 56 min and 19 g — treat them as an order of magnitude for your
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
