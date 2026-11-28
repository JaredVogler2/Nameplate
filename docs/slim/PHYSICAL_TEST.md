# Physical validation protocol (Stage 07) — owner gate G5

**Status: NOT STARTED. Nothing in this repository has been printed.**
Only the owner prints. This file says what to print first, what to look at,
what to send back, and what each kind of failure means for the design.

## 0. Your set-up (as you described it on 2026-11-28)

- Printer: **ELEGOO Centauri Carbon 2 Combo** (CoreXY, 256 × 256 × 256 mm,
  0.4 mm nozzle, CANVAS four-spool unit). Both parts fit with room to spare;
  ElegooSlicer settings in [PRINT_GUIDE.md](PRINT_GUIDE.md) §4.
- Spools: ELEGOO PLA+ **white** and ELEGOO Rapid PETG **black**. Neither is the
  design material (opaque black PLA or PLA+); what each would do is in
  PRINT_GUIDE §1a.
- Still useful later: the black PLA / PLA+ you buy, the temperatures that work
  for it, and your ElegooSlicer version.

What that means for the coupon:

- **A white PLA+ coupon is a print test only.** §1.1 works the same: slots,
  blades, walls, the overhang rung, size, back face. Pigment changes flow and
  cooling a little, so treat the result as a preview. Looked through, its
  letters will be faint and the other letter may glow through the thin white
  walls. That comes from the white plastic, not the design. Skip §1.2 for it.
- **The optical test (§1.2) needs a black coupon**, printed in the spool you
  will use for the nameplate.
- If you decide on the black PETG for the nameplate (PRINT_GUIDE §1a), print
  the coupon in PETG first, with the PETG settings in PRINT_GUIDE §4.

## 1. Print the coupon first

File: `output/slim/stl/coupon_C2_print.stl` (62 × 47 mm on the bed, 26 mm tall,
about 1 h 56 min and 19 g with the generic profile — slicer figures, not a
promise for your machine). Settings: [PRINT_GUIDE.md](PRINT_GUIDE.md) §3, and §4
for your Centauri Carbon 2. Use the settings and orientation you will use for
the nameplate, and for the optical test also the same filament (§0).

Drawing: `calibration/slim/coupon_C2_drawing.png`. Expected appearance:
`calibration/slim/coupon_C2_render_front_0deg.png`, `..._right_45deg.png`.
All ladder slots are straight-sided (prismatic): a slot or wall has the same
width on the front and on the back face, to within the 1.5 % perspective
taper listed in [COUPON.md](COUPON.md).

### 1.1 Before looking through it — inspect the print

| Check | Pass | If it fails |
|---|---|---|
| All openings clear, no strings or blobs inside | light passes every slot of rows 1–3 | note which slot widths are blocked (row 1: 1.0 / 1.5 / 2.0 / 3.0 / 3.0 mm, row 2: 1.0 / 1.5 / 2.5 mm as seen = 1.38 / 2.07 / 3.46 mm on the plate) |
| Blades intact | the three blades in row 3 (0.8, 1.0, 1.2 mm) and the 1.0 mm blades in the R are complete, not wavy, not missing | note the thinnest blade that survived (the nameplate uses 1.0 and 0.9 mm) |
| Walls between slots intact | row 1 walls 2.0 / 1.6 / 1.2 / 0.8 mm all present | note the thinnest wall that survived |
| Overhang rung (row 4, print test) | look through each of the three slots along its own slant, from the front right: the 50° and 55° slots are clean, the 60° one may be rough | note the steepest slot whose lower wall is still clean (no sagging threads); the nameplate's steepest walls are 50°–60° |
| Leaning walls of the oblique cuts | smooth enough, no drooping threads hanging into the opening | photo of the inside of the A |
| Back face (on the bed) | flat, no elephant foot closing the openings | measure the 2.0 mm slot of row 1 on the front and on the back with callipers (nominal 2.00 / 2.03 mm) |
| Size | 62.0 × 26.0 × 47.0 mm within ±0.3 mm; plate 10.4 mm thick | report the numbers |
| Stands | upright on a flat desk, does not rock | — |

### 1.2 Optical test

Put the coupon on the desk with a **light, plain surface behind and under it**
(white paper on the desk is fine for the test; note separately what your real
desk and wall look like). Ordinary room light. No lamp aimed at it.

1. Stand or sit so your eye is about **700 mm** from the coupon and about
   **15° above it** (eye roughly 180 mm higher than the coupon at that distance).
2. **Straight ahead (0°):** you should read **R**; rows 1 and 3 of the ladder are open, row 2 is closed. Row 4 is a print test and stays dark from both positions — ignore it here.
3. **45° to the right** (move to your right, keep distance and height): you should read **A**; row 2 opens, rows 1 and 3 close.
4. Repeat at about 450 mm and 1000 mm.
5. Move ±5° and ±10° sideways around each position; raise and lower your eye.
6. Repeat once with the coupon on your **real** desk in front of your real wall.

Photos (phone is fine): normal lens (1× — not the ultra-wide one), camera at the
positions of steps 2 and 3, same distance for both, no editing, no overlays.
Say for each photo: distance, angle, what is behind the coupon.

If possible ask someone who has not seen the design what the two views say.

### 1.3 What to send back

- the photos of 1.2, the inspection table of 1.1, the three measured sizes
- printer, filament, temperatures, layer height, anything you changed
- print time and filament weight if the printer or slicer reports them

## 2. What each outcome means

| Observation | Likely cause | Design response (I regenerate CAD + metrics; you reprint only the coupon) |
|---|---|---|
| Both letters read, ladder behaves | — | print the nameplate |
| Letters read but thin blades missing / broken | wall too thin for this printer | blades 1.0 → 1.2 mm (`fin_t_front`, `fin_t_side`); costs about 1 % of the letter area (estimate: 41 blades × 0.2 mm) |
| Narrow slots closed (≤ 1.5 mm) but letters fine | over-extrusion / elephant foot | no design change; lower flow or add elephant-foot compensation. The narrowest letter opening is 4.6 mm across |
| Strings across openings | retraction / temperature | tune retraction; brief hot-air pass. No design change |
| White coupon: letters faint, the other letter glows through the walls | white plastic is bright and lets light through thin walls (PRINT_GUIDE §1a) | none; judge only §1.1 on a white print and repeat §1.2 in black |
| PETG coupon: strings in the openings, or row 4 rough already at 50°–55° | PETG oozes more and is printed with less fan than PLA | more fan, slightly cooler nozzle, tune retraction; if it stays bad, print the nameplate in black PLA+ |
| Leaning walls of the oblique cuts droop, or row 4 is rough already at 55° | overhangs of 50°–60° from the build direction (the nameplate has about 150 mm² of them, near the left end of JARED) | more cooling, slower outer wall; if still bad: a revision with less azimuth relief on JARED's overhanging walls (`box_az_side` from (−5, +5) to (−5, 0)) halves the wall area steeper than 50° and leaves about 3 mm² steeper than 55°, at a cost of about 0.01 in JARED's optical loss (RESULTS §5.4) |
| The other letter shows as bright patches at the correct angle | walls thinner than CAD (under-extrusion), or viewed from much higher/lower | measure slot widths; if the print is true to size: lower `kappa_*` from 0.95 to 0.85 (more blades, less leak) |
| Letters only read from a very narrow spot | expected to a degree (see FINAL_REPORT §4, view zones); worse than the model if walls are rough or openings are narrowed by over-extrusion | check walls and flow; the plate is already at the thin end of the usable range (below about 9.5 mm the other word starts to leak) |
| Letters read on white paper but not on the real desk | dark or cluttered surface behind/below | not a geometry fault — see "Known limits" in the final report |
| Letter reads best from a different height than expected | design elevation does not match your desk | change `el_nom` (currently 15°) to your real viewing elevation and rebuild |

## 3. Then the nameplate

Print `output/slim/stl/nameplate_JV-S1_print.stl` exactly like the coupon.

Check: length 203.2 ± 0.5 mm, overall depth 26.0 ± 0.3 mm, height 47.0 ± 0.3 mm,
plate thickness 10.4 ± 0.2 mm; base flat (no warp along the 203 mm), stands
without rocking, all openings clear, blades intact, underside mark `JV-S1`
present.

Photograph at 0° and at +45° from the same measured distance (about 700 mm) and
the same eye height (about 15° above the plate); repeat at 450 mm and 900 mm
and at ±5° / ±10°; repeat under a different ordinary room light. Same rules as
for the coupon: 1× lens, no editing, no overlays. Compare with
`output/slim/renders/front_0deg.png` and `right_45deg.png`.

## 4. Record

| Date | Part / revision | Printer / filament | Result | Photos | Decision |
|---|---|---|---|---|---|
| — | coupon C2 | — | not printed | — | — |
| — | nameplate JV-S1 | — | not printed | — | — |

G5 is passed only when the owner confirms a successful print and both words
readable from their views. Until then every statement about the physical
object in this repository is a prediction.
