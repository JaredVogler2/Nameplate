# Coupon C2 — the two-hour test to print first (Stage 03)

**Status: designed, verified digitally, sliced with a generic profile. Not
printed.** Physical gate G2 is the owner's.

File to print: `output/slim/stl/coupon_C2_print.stl` · editable:
`output/slim/step/coupon_C2.step` · pictures and print card: `calibration/slim/`

![drawing](../../calibration/slim/coupon_C2_drawing.png)

C2 replaces C1 (never printed). The independent audit found that C1's ladder
had inherited the letters' eye-box relief, so its slots were wider at the back
than at the front (the 1.0 mm slot was 2.25 mm wide on the bed side), that it
had no 2.0 mm wall rung, and that nothing on it was as steep as the
nameplate's steepest overhangs. C2 fixes all three; the letter block is
unchanged.

## Why this coupon

It is a 62 mm long piece of the real thing, **not a scaled nameplate**: same
10.4 mm plate, same 47 mm height and foot, same typeface and cap height, same
blade and relief rules for the letters, same eye distance (700 mm, 15°) and
the same print orientation. Scaling the nameplate down would have changed
every wall and slot, which are exactly what needs testing.

| Region | What it contains | What it tests |
|---|---|---|
| Letter block | From the front it reads **R** (stem, bowl with a tied counter, diagonal leg, bars with 1.0 mm blades). From 45° to the right it reads **A** (two diagonals, tied counter, crossbar). The two cuts cross. | curved and diagonal strokes, counters held by blades, all four visibility cases side by side (front only, 45° only, both, neither) — and the same blade bridges as the nameplate: where an R blade crosses an A channel it restarts above it as a short bridge (up to 7.6 mm here, 8.8 mm on the nameplate) |
| Row 1 (top) | straight slots 1.0 / 1.5 / 2.0 / 3.0 / 3.0 mm with walls 2.0 / 1.6 / 1.2 / 0.8 mm between them | narrowest slot that prints open; thinnest wall that survives; closes from 45° |
| Row 2 | oblique slots 1.0 / 1.5 / 2.5 mm wide **as seen from 45°** (1.38 / 2.07 / 3.46 mm on the plate), walls 1.2 / 0.8 mm as seen | the ordinary leaning walls of the oblique channels (about 44° here); open from 45°, closed from the front |
| Row 3 | a straight bar of four 3.0 mm cells split by blades of 0.8 / 1.0 / 1.2 mm | the blade thickness: the nameplate uses 1.0 mm (VOGLER) and 0.9 mm (JARED); 1.2 mm is the fall-back |
| Row 4 (orange) | three 2.5 × 3.0 mm slots leaning 50° / 55° / 60° from the build direction (print test only, not aimed at any viewer) | the steepest overhangs of the nameplate: 134 mm² of its channel walls lean 50°–55° and 19 mm² 55°–60°, near the left end of JARED |

Every ladder rung is **prismatic** (no eye-box relief). Straight rungs follow
the front viewer's sight line, oblique ones the 45° viewer's, so they taper by
the perspective of a 700 mm eye only: +1.5 % from front to back.

Size 62.0 × 26.0 × 47.0 mm (length × overall depth × height), 23.4 cm³. The
identifier `C2` is debossed on the underside, outside the optical area.

## Digital results

Ray casting on the exported STL, eye 700 mm away and 15° up, scored on the
flat front face; row 4 is left out of the scored area because it belongs to
neither view (full tables: [RESULTS.md](RESULTS.md) §6):

| View | Letter | Precision | Recall | IoU | IoU vs stencil | Other letter's area lit |
|---|---|---:|---:|---:|---:|---:|
| 0° | R | 0.999 | 0.949 | 0.948 | 0.987 | 1.5 % |
| 45° | A | 0.999 | 0.952 | 0.952 | 0.984 | 1.4 % |
| 0° ± 5° | R | 0.97–0.99 | 0.80–0.82 | 0.79–0.80 | | 3–9 % |
| 45° ± 5° | A | 0.95–0.98 | 0.71–0.81 | 0.70–0.78 | | 5–10 % |

Ladder, as built (front-face and back-face widths from the cutters, clear
fraction from rays through the exported mesh):

| Rung | Widths on the front face → back face (mm) | Clear from the front | Clear from 45° |
|---|---|---|---|
| Row 1 slots | 1.00 → 1.02, 1.50 → 1.52, 2.00 → 2.03, 3.00 → 3.05, 3.00 → 3.05 | 0.92 – 0.98 | 0 |
| Row 1 walls | 2.00 → 2.03, 1.60 → 1.62, 1.20 → 1.22, 0.80 → 0.81 | — | — |
| Row 2 slots (on the plate) | 1.38 → 1.41, 2.07 → 2.12, 3.46 → 3.53 | 0 | 0.93 – 0.97 |
| Row 3 cells | 3.00 → 3.05 (four), blades 0.8 / 1.0 / 1.2 between them | 0.97 – 0.98 | 0 |
| Row 4 slots | 2.50 → 2.50, leaning 50° / 55° / 60° | 0 | 0.09 / 0 / 0 |

So the expected behaviour is binary: rows 1 and 3 are open from the front and
black from 45°; row 2 is the reverse; row 4 stays dark from both (the 50° slot
shows a 9 % sliver from 45°).

Row 4 was placed by a search over its position, spacing and height: it
descends through the plate like the oblique channels and keeps at least
1.1 mm of wall to every other cut at every depth.

| Expected, straight ahead | Expected, 45° to the right |
|---|---|
| ![R](../../calibration/slim/coupon_C2_render_front_0deg.png) | ![A](../../calibration/slim/coupon_C2_render_right_45deg.png) |

(Path-traced renders of the coupon STL, one black material; in between:
`calibration/slim/coupon_C2_render_between_22deg.png`. The binary ray-cast
pictures are next to them.)

Downward-facing surface in the print orientation, by lean from the build
direction (mm², exact from the triangles), next to the nameplate's:

| Part | 45°–50° | 50°–55° | 55°–60° | 60°–70° |
|---|---:|---:|---:|---:|
| nameplate JV-S1 | 2 379 | 134 | 19 | 1 |
| coupon C2 | 352 | 67 | 55 | 63 |

The coupon is deliberately harsher than the nameplate beyond 55°: if its 60°
slot prints acceptably, so will the nameplate's steepest walls.

CAD and print checks:

| Check | Result |
|---|---|
| BRep valid; solids | yes; 1 (two crumbs, 0.69 and 0.01 mm³, dropped) |
| Boolean passes / retries | 17 passes (one per letter group and per ladder cell), each checked; 0 retries |
| BRep vs slice model, 800 random points | 0 disagreements |
| STL watertight, one body, no degenerate triangles | yes (5 970 triangles) |
| Stands | tips at 43.9° forward, 19.1° backward (desk contact from the solid) |
| Slicer (PrusaSlicer 2.7.2, generic 0.4 mm / 0.2 mm profile, supports off) | 130 layers; on the 11 audited layers no extrusion lies more than 0.2 mm inside any opening and at most 0.75 mm² of thin feature per layer is left without plastic; slicer's figures 1 h 56 min, 18.7 g. With supports switched on it would add 2.6 cm³ of support, 2.4 cm³ of it inside the slots |

The 0.8 mm blade in row 3 and the 0.8 mm wall in row 1 sit below what a
0.4 mm nozzle prints comfortably; they are there to find the limit, not
because the nameplate needs them.

## How to print and what to report

Print exactly like the nameplate — [PRINT_GUIDE.md](PRINT_GUIDE.md), supports
off — and then follow [PHYSICAL_TEST.md](PHYSICAL_TEST.md) §1: inspect the
openings, blades and the overhang rung, look at 0° and 45° from about 700 mm
with something light behind, photograph both, report the ladder.

## Reproduce

```bash
python scripts/build_release.py --coupon
```

```bash
python scripts/coupon_report.py
```

```bash
python scripts/slice_check.py coupon_C2
```
