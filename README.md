# JARED / VOGLER — slim monochrome anamorphic desk nameplate

One physical object: an 8-inch desk nameplate in **black PLA only** that reads
**VOGLER** straight ahead and **JARED** from 45° to the right. No second
colour, no paint, no inserts, no electronics, no special light — the letters
are open channels through a black plate, and each word's channels can be looked
through only from its own direction.

## Result — rev. JV-S1, status PRINT-READY PROVISIONAL

Designed, built as CadQuery solids, verified by ray casting on the exported
mesh, sliced with a generic profile. **Not printed yet**: the owner prints, and
the first print is a two-hour coupon.

| Straight ahead | 45° to the right |
|---|---|
| ![VOGLER](output/slim/renders/front_0deg.png) | ![JARED](output/slim/renders/right_45deg.png) |

![turntable](output/slim/renders/turntable.gif)

Path-traced renders of the release STL — one black material, ordinary room
light, a light desk and wall. Against a dark desk the contrast is much lower
(`output/slim/renders/background_dark_*`); that is inherent and stated plainly
in the reports.

| | |
|---|---|
| Size | 203.2 × 26.0 × 47.0 mm (8.00 × 1.02 × 1.85 in); optical plate 10.4 mm |
| Letter span | VOGLER 196.0 mm (3.6 mm margins) |
| Simulated at the design eye (700 mm, 15° up) | VOGLER IoU 0.940, JARED IoU 0.934, precision 1.000 for both |
| View zones (≥ 85 % of the letter area) | VOGLER −6° … +8°, JARED 41° … 48° |
| Print | one piece, flat on its back, supports off, no brim; ≈ 5 h 15 min / 53 g on a generic profile |

### Start here

**Filament:** opaque black PLA or PLA+, matte if possible. The owner's ELEGOO
Matte PLA, Matte Black, is exactly that; settings in
[PRINT_GUIDE §1a](docs/slim/PRINT_GUIDE.md).

1. **[docs/slim/FINAL_REPORT.md](docs/slim/FINAL_REPORT.md)** — what it is, dimensions, performance, limits.
2. **Print the coupon first:** `output/slim/stl/coupon_C2_print.stl` — [calibration/slim/README.md](calibration/slim/README.md).
3. [docs/slim/PRINT_GUIDE.md](docs/slim/PRINT_GUIDE.md) — filament, orientation, slicer settings, and ElegooSlicer settings for the Centauri Carbon 2 (§4).
4. [docs/slim/PHYSICAL_TEST.md](docs/slim/PHYSICAL_TEST.md) — what to check and photograph.
5. Then `output/slim/stl/nameplate_JV-S1_print.stl`.

Everything for the printer in one file: `output/slim/print_package_JV-S1.zip`.

### Documents

| | |
|---|---|
| [FINAL_REPORT](docs/slim/FINAL_REPORT.md) | summary and hand-off |
| [STATUS](docs/slim/STATUS.md) | gates G1–G5, open items, revisions |
| [OPTICS](docs/slim/OPTICS.md) | geometry, feasibility limits, typography (Stage 01) |
| [CANDIDATES](docs/slim/CANDIDATES.md) | the mechanisms that were built and compared (Stage 02) |
| [COUPON](docs/slim/COUPON.md) | the test coupon (Stage 03) |
| [VALIDATION](docs/slim/VALIDATION.md) | what was verified, how, and what was not (Stage 05) |
| [RESULTS](docs/slim/RESULTS.md) | every table, generated from the metric files |
| [DECISIONS](docs/slim/DECISIONS.md) | decisions, failures, assumptions |
| [PRINT_GUIDE](docs/slim/PRINT_GUIDE.md), [PHYSICAL_TEST](docs/slim/PHYSICAL_TEST.md) | manufacturing and physical validation (Stages 06–07) |

### Repository layout

```
src/nameplate_slim/   CadQuery model, optics, optimiser, verification (Python package)
scripts/              one script per pipeline step; build_all.sh runs them in order
tests/                conventions, closed forms, cutter rules, checks on the exported files
output/slim/stl       print-ready STL (*_print.stl) and design-frame STL
output/slim/step      editable STEP
output/slim/renders   stills, turntable, ray-cast pictures
output/slim/metrics   JSON / CSV behind every number
calibration/slim      coupon drawing and expected views
docs/slim             the documents above
assets/fonts          Archivo (SIL OFL 1.1) with its licence
slim_black_prompts/   the brief that controls this design
prompt_series/        the earlier deep-volume brief — historical only
```

### Reproduce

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

About two hours on four cores. `prusa-slicer` and `tesseract` are optional
(their checks are skipped with a note if missing). Tested with Python 3.13,
CadQuery 2.8.0; exact versions in `requirements.lock` and
`output/slim/manifest.json`.

Python here is a design and analysis tool. Nothing in this repository is needed
to use the nameplate, and it designs only these two words.

---

## Brief (as given)

### Current design (supersedes original deep-volume concept)
Build one premium static desk nameplate, approximately 8 inches long, using **only black PLA or black PLA+**. It reads **VOGLER** straight ahead and **JARED** from roughly 45 degrees to the right. The nameplate must be shallow, not a square block. Target depth 24–30 mm, stretch maximum 38.1 mm; target height 38–50 mm. Nominal overall length 203.2 mm (8 inches), with VOGLER spanning nearly the full usable length. Prefer one piece and no hardware, paint, second filament, labels, electronics or special lighting. Use geometric apertures, directional channels, occlusion, and natural background contrast.

This is a challenging inverse visibility design. The prior colored facet animation is aesthetic inspiration only; it does not establish monochrome feasibility. Do not simply recolor the two-tone model black. Build and test a real geometric solution with both names recognizable from their intended views. Light/neutral background contrast is allowed; no custom light source or hidden backdrop is required or supplied. Black-on-black environments will naturally reduce contrast.

### Agent start
Read [slim_black_prompts/00_MASTER.md](slim_black_prompts/00_MASTER.md), then execute stages 01–08 in order as actual implementation tasks. Use [START_AGENT.txt](slim_black_prompts/START_AGENT.txt) to launch Claude Code or another coding agent.

| Stage | Goal |
|---|---|
| 01 | Optical geometry, typography, feasibility bounds |
| 02 | Compare manufacturable directional aperture architectures |
| 03 | CAD-derived optical coupon and numerical optimization |
| 04 | Full-length parametric CadQuery model and stability |
| 05 | Monochrome optical verification and actual turntable renders |
| 06 | STL/STEP and PLA print-release package |
| 07 | Physical coupon/full-print testing and corrections |
| 08 | Independent review and release |

The [original prompt_series](prompt_series/) is preserved as historical reference only (deep, orthogonal visual-hull sculpture with opposite word ordering). Do not execute that series for the current design. The new series controls all requirements, including orientation, footprint and material.

Final deliverable is a physical black nameplate, not a software product. CAD source, STL/STEP, real geometry renders, print guide and validation evidence accompany it. Do not claim physical validation before the owner has printed and tested.
