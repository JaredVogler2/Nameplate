# Final report — JARED / VOGLER slim black nameplate, rev. JV-S1

## Status: PRINT-READY PROVISIONAL

Digitally complete and verified; **nothing has been printed**. Every optical
and structural statement below comes from simulation, CAD checks or a slicer
run with a generic profile. The label becomes PHYSICALLY VERIFIED only after
the owner has printed the coupon and the nameplate and confirmed both views
([PHYSICAL_TEST.md](PHYSICAL_TEST.md)).

## Start here (owner)

**Filament.** Your ELEGOO Matte PLA, Matte Black, is the design material:
opaque, black and matte. Print both parts in it; its settings are in
[PRINT_GUIDE.md](PRINT_GUIDE.md) §1a. The white PLA+ and black PETG are not
needed.

1. **Print the coupon first** — `output/slim/stl/coupon_C2_print.stl`
   (62 × 47 mm on the bed, 26 mm tall; about 2 h and 19 g with a generic
   profile). Black PLA or PLA+, 0.4 mm nozzle, 0.2 mm layers, **supports off**,
   no brim, do not rotate or scale. ElegooSlicer settings for your Centauri
   Carbon 2: [PRINT_GUIDE.md](PRINT_GUIDE.md) §4.
2. Look through it as described in [PHYSICAL_TEST.md](PHYSICAL_TEST.md) §1:
   straight ahead it should read **R**, from 45° to the right **A**.
3. If the coupon is good, print `output/slim/stl/nameplate_JV-S1_print.stl`
   the same way (about 5 h 15 min and 53 g with the same generic profile).
4. Stand it on the desk, foot towards you, something light behind and under it.

Everything needed at the printer is also in one archive:
`output/slim/print_package_JV-S1.zip`.

| | |
|---|---|
| ![front](../../output/slim/renders/front_0deg.png) | ![right](../../output/slim/renders/right_45deg.png) |
| straight ahead: VOGLER | 45° to the right: JARED |

Path-traced renders of the release STL, one black material, ordinary room
light. Animation: [`turntable.mp4`](../../output/slim/renders/turntable.mp4),
[`turntable.gif`](../../output/slim/renders/turntable.gif).

## 1. What it is

One piece of black PLA: a 10.4 mm thick plate standing on a low foot. Both
names are **cut through the plate as open channels**, each along the sight
lines of its own viewer. Looking along a word's channels you see what is behind
the plate — the desk and the wall — as bright letters in a black face; from the
other direction the same channels are closed by their own walls.

- VOGLER's channels run straight back, aimed at an eye 700 mm in front.
- JARED's channels run obliquely, aimed at an eye 700 mm away at 45° to the
  right; on the front face its letters are stretched 1.28–1.53× so that they
  look undistorted from there.
- Long openings would be see-through from both sides, so they are divided by
  hair-line **blades** (1 mm), each aligned with its own word's sight line: its
  own viewer sees it edge-on, the other viewer sees a wall. The blades also hold
  the insides of O, G, A, R, D in place. 22 blades in VOGLER, 19 in JARED.
- Channel floors fall and ceilings rise towards the back so that the letters
  stay open for eye heights from roughly 5° to 25°.

There is no second colour, no paint, no insert, no gloss trick, no light: the
letters are holes. Architecture choice and the alternatives that were built and
rejected: [CANDIDATES.md](CANDIDATES.md); the optics: [OPTICS.md](OPTICS.md);
every decision and failure: [DECISIONS.md](DECISIONS.md).

## 2. Dimensions (from the exported CAD)

| | mm | in |
|---|---:|---:|
| Overall length | 203.20 | 8.000 |
| Overall depth (plate + foot) | 26.00 | 1.024 |
| Height | 47.00 | 1.850 |
| Optical plate thickness | 10.4 | 0.409 |
| Foot (in front of the plate) | 15.6 deep, 2 → 6 high | |
| **VOGLER letter span** (ink, on the plate) | 196.0 | 7.717 |
| Side margins of VOGLER | 3.6 each | |
| JARED letter span on the plate / as seen from 45° | 173.2 / 123.7 | |
| Cap height, both words | 31.0 | 1.220 |
| Letter baseline above the desk | 11.0 | |

The **overall length** is the nominal 203.2 mm; the **letter span** of VOGLER
is 196.0 mm. If exactly 203.2 mm of letter span is wanted instead, the envelope
has to grow — it was not silently scaled.

Volume 62.97 cm³ (78 g if printed solid; the slicer's figure with 15 % infill
is 53 g). Depth is inside the 24–30 mm target and well under the 38.1 mm
limit; height is inside 38–50 mm.

Footprint against the earlier deep concept: a concept image the owner shared
during the design session (not stored in this repository) gives
7.49 × 5.89 in (44.1 in²) for the original deep design; this part stands on
8.00 × 1.02 in (8.2 in²), about 81 % less. (The original was never built in
this repository; its figures are quoted from that image, not measured.)

## 3. Structure, stability, printing (digital)

- One valid solid; 6 crumbs totalling 0.23 mm³ were dropped; no floating letter
  parts (every counter is tied by blades). Smallest solid cross-section along
  the length 184 mm² (at x = +42 mm), mean 309 mm².
- Stands on plate and foot: centre of mass 2.6 mm behind the front face and
  18.4 mm up; the desk contact runs from the tip of the foot (y = −15.6 mm) to
  y = 10.0 mm (the back edge is chamfered), so it tips forward at 44.7° and
  backward at 21.9° (uniform density; about 20–22° with the real infill).
- Printed flat on its back with **supports off**. The channels run along the
  build direction; of the downward-facing surface, 2 379 mm² leans 45°–50°
  from the build direction, 134 mm² 50°–55°, 19 mm² 55°–60° and about 8 mm²
  more (mostly the 0.4 mm deep identifier pockets). The steepest walls are the
  overhanging walls of JARED's channels near the left end. Blade segments that
  resume above a crossing channel bridge up to 8.8 mm. 45°–50° is ordinary for
  PLA; 50°–60° is the main open printing risk and is what the coupon's overhang
  rung tests. Supports would not help: PrusaSlicer's support generator, if
  switched on, puts 7.6 cm³ of support inside the letter channels, where it
  could never be removed.
- Slicer check (PrusaSlicer 2.7.2, generic 0.4 mm / 0.2 mm PLA profile, not the
  owner's printer): 130 layers; on the 11 layers audited, no extrusion lies
  more than 0.2 mm inside any opening and at most 2.5 mm² per layer of thin
  feature (under 2.4 mm wide) is left without plastic, out of 135–485 mm²; the
  slicer marks only 36 mm of perimeter, out of 130 m of external perimeter, as
  printed over air.
- Fits a 220 × 220 mm bed and larger with ≥ 5 mm margin; does **not** fit
  180 × 180 mm sensibly.

Details: [RESULTS.md](RESULTS.md) §7 and §9, [PRINT_GUIDE.md](PRINT_GUIDE.md).

## 4. Optical performance (simulated on the exported mesh)

Design eye: 700 mm from the plate centre, 15° above the horizontal.

| At the design eye | VOGLER (0°) | JARED (+45°) | Target |
|---|---:|---:|---:|
| IoU | 0.940 | 0.934 | ≥ 0.80 |
| Precision | 1.000 | 1.000 | ≥ 0.85 |
| Recall | 0.941 | 0.935 | ≥ 0.85 |
| Worst letter recall | 0.921 | 0.916 | ≥ 0.75 |
| Other word's area that is lit | 1.1 % | 1.4 % | — |

**Where to stand** (700 mm, eye 15° up; share of the letter area that is lit):

| | best | ≥ 85 % | ≥ 70 % |
|---|---|---|---|
| VOGLER | 0° | −6° … +8° | −13° … +17.5° |
| JARED | 45° | 41° … 48° | 34° … 52° |

- Distance: 450–1200 mm changes little (VOGLER IoU 0.91–0.94, JARED 0.88–0.93
  at 15° eye height); across a room, at 2–3 m, both still score 0.86–0.90.
  Best 600–900 mm.
- Eye height: VOGLER holds IoU ≥ 0.84 from 0° to 30°. JARED holds ≥ 0.80 from
  5° to 25° at 600 mm and beyond; from desk level (0°) or steeply above (30°)
  it drops to about 0.75.
- Between about 20° and 33° both words are partly visible: the transition.
- JARED's zone is narrower than VOGLER's and lopsided (more room towards the
  front than towards the side). At 700 mm the "≥ 85 %" zones are about 170 mm
  (VOGLER) and 85 mm (JARED) of head movement wide.

Method, tables, heat maps, references and cross-checks:
[VALIDATION.md](VALIDATION.md), [RESULTS.md](RESULTS.md) §8.

## 5. Known limitations — read before judging the print

- **Background.** The letters are exactly as bright as what is behind and below
  the plate (at 15° eye height: the desk some 40–160 mm behind it, and the
  wall). In the renders the letters are about 30 times brighter than the black
  face against off-white surroundings, about 20 times against mid grey, and 6–8
  times against dark ones — where everything is also 14 times dimmer. On a
  desk as black as the part there is almost nothing to read. Compare
  `output/slim/renders/background_*`. No backdrop is part of the design; a
  sheet of light paper under and behind it is the simplest remedy.
- **Material.** The optics assume opaque black PLA / PLA+, ideally matte. In
  the simulation, glossy black PETG still reads, but its letters stand out
  about 40 % less (18× instead of 30× brighter than the face), and the face
  mirrors the room. White PLA+ brings that down to about 2×. Real white PLA
  also lets light through thin walls, which the simulation leaves out
  (RESULTS §10.1). The owner's ELEGOO Matte PLA, Matte Black, is the design
  material. Matte PLA is reported to bond layers less well than plain PLA; the
  part carries only its own weight, and the coupon will show whether that
  matters.
- **Two zones, not two signs.** Each word reads from its zone; in between both
  are partly lit. This cannot be removed in a 10 mm deep one-material part.
- **JARED is the more delicate word**: narrower zone, more sensitive to eye
  height.
- **Hair lines.** 1 mm blades cross the letters. From the correct view they
  look like fine stencil bridges.
- **Printing risks not yet tested**: stringing inside the openings, the 0.9–1.0 mm
  blades, the steepest leaning walls of the oblique channels (up to about 60°
  from the build direction), elephant foot on the back face. The coupon tests
  all four on the owner's printer — its overhang rung reaches 60°, its blade
  row brackets 1.0 mm — but on a 62 mm piece, not on the full 203 mm part.
- Orthographic "0°/45°" views are worse than the real-eye views (IoU 0.82 /
  0.76 at 0° elevation, 0.88 / 0.88 at 15°) because the channels are aimed at
  a real eye 700 mm away (and, at 0°, the eye is also 15° below the design
  height).

## 6. Material and print settings

Opaque black PLA or PLA+, one extruder, 0.4 mm nozzle, 0.20 mm layers (0.16 mm
also fine), 3 walls, thin-wall handling on (Arachne), 15 % infill, supports
off, no brim, back face on the bed, 100 % scale. Full table and reasons:
[PRINT_GUIDE.md](PRINT_GUIDE.md). No printer-specific G-code is shipped. For
the owner's ELEGOO Centauri Carbon 2, PRINT_GUIDE §4 gives the ElegooSlicer
settings and §1a the settings for the owner's ELEGOO Matte PLA, Matte Black.

## 7. Files

| File | What |
|---|---|
| `output/slim/stl/coupon_C2_print.stl` | **print first** — coupon, bed orientation |
| `output/slim/stl/nameplate_JV-S1_print.stl` | nameplate, bed orientation (slice this) |
| `output/slim/step/nameplate_JV-S1.step`, `coupon_C2.step` | editable BRep (design frame) |
| `output/slim/stl/*_design.stl` | same solids in the design frame (used for verification) |
| `output/slim/renders/` | stills, `turntable.mp4`, `turntable.gif`, ray-cast pictures |
| `output/slim/metrics/` | every number behind the documents (JSON / CSV) |
| `output/slim/manifest.json` | hashes, dimensions, quantities, tool versions |
| `output/slim/print_package_JV-S1.zip` | the two print STLs, guide, test protocol, drawing |
| `calibration/slim/` | coupon drawing, expected views |
| `src/nameplate_slim/`, `scripts/`, `tests/` | CadQuery source, pipeline, tests |

Rebuild everything: `sh scripts/build_all.sh` (see [PRINT_GUIDE.md](PRINT_GUIDE.md) §8).

## 8. Independent audit

A second agent that wrote none of this audited the release read-only against
the brief on 2026-11-28 (Stage 08), with its own code. What it confirmed:

- Its own ray casting of the exported STL from both design eyes shows
  **VOGLER** straight ahead and **JARED** from 45°, upright, left to right,
  not mirrored, as bright openings; neither word is readable from the other's
  eye. Tesseract read "VOGLER", and "JARED" once the receding text line was
  levelled. With its own reference masks (FreeType), its scores — VOGLER IoU
  0.942, JARED 0.938 — and its view zones agree with the reported ones within
  about 0.01 and 1°; no light passes round the frame or under the plate.
- One watertight solid; the print STL is an exact rigid rotation of the design
  STL; the STEP solids are valid with the same volumes; centre of mass and
  dimensions as reported; the 52 tests pass in a clean environment; STLs
  rebuild byte-identically; renders use one black material and no tricks.
- Verdict: **PRINT-READY PROVISIONAL is justified; nothing blocks printing the
  coupon.**

Its findings and what was done about them:

| # | Severity | Finding | Done |
|---|---|---|---|
| B1 | major | "The slicer confirms no supports are needed" was circular: supports were switched off in the slicer profile. With automatic supports on, PrusaSlicer puts 7.6 cm³ of support into the channels. | Claim withdrawn. Exact overhang profile from the triangles and a support what-if run added; "supports off" made explicit everywhere; coupon row 4 tests 50° / 55° / 60° overhangs (D-11, D-19) |
| B2 | minor | Backward tipping angle taken about y = 10.4 mm; the chamfered back edge ends the desk contact at 10.0 mm. | Contact now taken from the solid: 21.9° (coupon C2: 19.1°) |
| B3 | minor | Coupon ladder had the letters' eye-box relief (slots wider at the back), no 2.0 mm wall rung, nothing as steep as the nameplate's steepest walls. | Coupon C2: prismatic ladder, 2.0 mm wall, 0.8 / 1.0 / 1.2 mm blades, overhang rung ([COUPON.md](COUPON.md)) |
| B4 | minor | Blades thinner than the brief's 1.2 mm local-detail figure, not declared. | Declared as a deviation with the measured cost of 1.2 and 1.6 mm blades (D-18) |
| B5 | minor | Orthographic references cast from an eye 10⁶ mm away in single precision gave false hits. | Parallel rays; JARED orthographic IoU at 15° now 0.881 (was 0.852), at 0° 0.757 (was 0.748) |
| B6 | minor | Up to 5.6 % of JARED's letter area fell outside the camera frame at 25°–30° elevation. | Larger frame; cropped share recorded for every view — none is cropped now (largest 0.00 %); JARED from 30° above scores up to 0.02 lower once its whole letter area counts |
| B7 | minor | D-17 said the 10.4 mm plate was "equal or better in every case". | Reworded with the numbers: lower loss, equal within about 0.01 |
| B8 | minor | "No plastic in any opening" did not say it was a 0.2 mm tolerance on 11 of 130 layers. | Stated wherever the check is quoted |
| B9 | minor | Eye-point count 255 in STATUS, 267 in RESULTS. | Corrected |
| B10 | minor | Transition zone given as 20°–35° in one place, 20°–33° elsewhere. | 20°–33° throughout |
| B11 | minor | Font provenance pointed at a moving branch. | Version 2.001, original file name, download date and SHA-256 recorded ([`assets/fonts/README.md`](../../assets/fonts/README.md)) |
| B12 | note | The footprint comparison cited a concept sheet that is not in the repository. | Attributed to the concept image the owner shared; marked as quoted, not measured |
| B13 | note | "C0 is the proof" overclaimed; how C relates to the brief's inverse-visibility formulation was not stated. | Reworded; conflict rate and ray relaxation stated ([CANDIDATES.md](CANDIDATES.md)) |
| B14 | note | Render camera aims 4.5 mm low; the turntable keeps the room fixed to the camera. | Stated in VALIDATION §5 and in the code |
| B15 | note | "The foot sets the backward tipping angle"; the print sketch drew the foot inset. | Corrected (D-14, PRINT_GUIDE §2) |
| B16 | note | The release was merged while this section still said "in progress". | This section; the fixes went into a follow-up pull request |
| B17 | note | STEP not byte-reproducible (time stamp); leftover parameter defaults; "smallest opening ≥ 2.5 mm"; upright printing only assessed in words; lock file without hashes. | STEP header fixed (rebuilds byte-identical); defaults documented as neutral test values; narrowest letter opening 4.6 mm stated; upright quantified (1 924 mm² of near-flat ceilings); hashes not added — exact versions are pinned |

## 9. Gates

| Gate | Status |
|---|---|
| G1 analytical feasibility and candidate ray tests | passed (digital) |
| G2 coupon: CAD, rays, slicer | passed (digital); **physical coupon pending (owner)** |
| G3 full CAD, connectivity, two-view readability | passed (digital) |
| G4 print release | passed for a generic slicer profile; printer known (ELEGOO Centauri Carbon 2): fits, ElegooSlicer settings written; owner's slice pending |
| G5 physical print and owner confirmation | **not started** |

Open items and revision history: [STATUS.md](STATUS.md).
