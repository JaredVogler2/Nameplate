# Coupon C1 — the two-hour test to print first (Stage 03)

**Status: designed, verified digitally, sliced with a generic profile. Not
printed.** Physical gate G2 is the owner's.

File to print: `output/slim/stl/coupon_C1_print.stl` · editable:
`output/slim/step/coupon_C1.step` · pictures: `calibration/slim/`

![drawing](../../calibration/slim/coupon_C1_drawing.png)

## Why this coupon

It is a 62 mm long piece of the real thing, **not a scaled nameplate**: same
10.4 mm plate, same 47 mm height and foot, same typeface and cap height, same
blade and relief rules, same eye distance (700 mm, 15°) and the same print
orientation. Scaling the nameplate down would have changed every wall and slot,
which are exactly what needs testing.

| Region | What it contains | What it tests |
|---|---|---|
| Letter block | From the front it reads **R** (stem, bowl with a tied counter, diagonal leg, bars with 1.0 mm blades). From 45° to the right it reads **A** (two diagonals, tied counter, crossbar). The two cuts cross. | curved and diagonal strokes, counters held by blades, and all four visibility cases side by side: front only, 45° only, both, neither |
| Ladder row 1 (top) | straight slots 1.0 / 1.5 / 2.0 / 3.0 mm wide with walls of 1.6 / 1.2 / 0.8 mm between them | narrowest slot that prints open; thinnest wall that survives; closes from 45° |
| Ladder row 2 (middle) | oblique slots 1.0 / 1.5 / 2.5 mm wide **as seen from 45°** (1.38 / 2.07 / 3.46 mm on the plate), walls 1.2 / 0.8 mm as seen | the leaning walls of the oblique channels; closes from the front |
| Ladder row 3 (bottom) | one straight bar divided by blades of 0.6 and 0.8 mm (the nameplate uses 1.0 mm) | whether thinner blades would be possible on this printer |

Size 62.0 × 26.0 × 47.0 mm (length × overall depth × height), 22.7 cm³. The
identifier `C1` is debossed on the underside, outside the optical area.

## Digital results

Ray casting on the exported STL, eye 700 mm away and 15° up, scored on the
flat front face (full tables: [RESULTS.md](RESULTS.md) §6):

| View | Letter | Precision | Recall | IoU | IoU vs stencil | Other letter's area lit |
|---|---|---:|---:|---:|---:|---:|
| 0° | R | 0.999 | 0.947 | 0.946 | 0.987 | 1.5 % |
| 45° | A | 0.999 | 0.952 | 0.952 | 0.984 | 1.4 % |
| 0° ± 5° | R | 0.97–0.99 | 0.82–0.85 | 0.81–0.82 | | 3–9 % |
| 45° ± 5° | A | 0.95–0.98 | 0.74–0.84 | 0.72–0.81 | | 5–10 % |

Ladder, clear fraction of each slot:

| Row | From the front | From 45° |
|---|---|---|
| 1 — straight slots 1.0 / 1.5 / 2.0 / 3.0 mm | 0.93 / 0.95 / 0.97 / 0.97 | 0 / 0 / 0 / 0 |
| 2 — oblique slots 1.0 / 1.5 / 2.5 mm as seen | 0 / 0 / 0 | 0.93 / 0.96 / 0.97 |
| 3 — bar segments between 0.6 and 0.8 mm blades | 0.98 / 0.97 / 0.98 | 0 / 0 / 0 |

So the expected behaviour is binary: rows 1 and 3 are open from the front and
black from 45°; row 2 is the reverse.

| Expected, straight ahead | Expected, 45° to the right |
|---|---|
| ![R](../../calibration/slim/coupon_C1_render_front_0deg.png) | ![A](../../calibration/slim/coupon_C1_render_right_45deg.png) |

(Path-traced renders of the coupon STL, one black material; in between:
`calibration/slim/coupon_C1_render_between_22deg.png`. The binary ray-cast
pictures are next to them.)

CAD and print checks:

| Check | Result |
|---|---|
| BRep valid; solids | yes; 1 (two crumbs, 0.69 and 0.01 mm³, dropped) |
| Boolean passes / retries | 12 / 0 |
| BRep vs slice model, 800 random points | 0 disagreements |
| STL watertight, one body, no degenerate triangles | yes (5 936 triangles) |
| Stands | tips at 43.7° forward, 20.6° backward |
| Slicer (PrusaSlicer 2.7.2, generic 0.4 mm / 0.2 mm profile) | 130 layers, no supports, no plastic in any opening, at most 0.9 mm² of thin feature per layer without plastic; slicer's figures 1 h 47 min, 18 g |

The 0.6 mm blade in row 3 is deliberately below what a 0.4 mm nozzle is
expected to print well; it is there to find the limit, not because the
nameplate needs it.

## How to print and what to report

Print exactly like the nameplate — [PRINT_GUIDE.md](PRINT_GUIDE.md) — and then
follow [PHYSICAL_TEST.md](PHYSICAL_TEST.md) §1: inspect the openings and
blades, look at 0° and 45° from about 700 mm with something light behind,
photograph both, report the ladder.

## Reproduce

```bash
python scripts/build_release.py --coupon
```

```bash
python scripts/coupon_report.py
```

```bash
python scripts/slice_check.py coupon_C1
```
