# Validation — what was checked, how, and what was not

Revision JV-S1. **All results below are digital.** Nothing has been printed;
the physical gates are open (see [STATUS.md](STATUS.md) and
[PHYSICAL_TEST.md](PHYSICAL_TEST.md)). Full tables: [RESULTS.md](RESULTS.md)
(generated from `output/slim/metrics/`); this file explains and summarises.

## 1. Verdict against the Stage-05 targets

Measured by ray casting against the **exported STL** of the CadQuery solid
(`output/slim/stl/nameplate_JV-S1_design.stl`, 22 442 triangles), eye 700 mm
from the plate centre, 15° above the horizontal.

| Target (per word, at the design eye) | Required | VOGLER, 0° | JARED, +45° | Met |
|---|---:|---:|---:|---|
| IoU against the unbroken word | ≥ 0.80 | 0.940 | 0.934 | yes |
| Precision (bright pixels that belong to the word) | ≥ 0.85 | 1.000 | 1.000 | yes |
| Recall (letter area that is bright) | ≥ 0.85 | 0.941 | 0.935 | yes |
| Worst single-letter recall | ≥ 0.75 | 0.921 (E) | 0.916 (E) | yes |
| Read by inspection | — | yes | yes | see §5 |

Other figures at the design eye: IoU against the stencil reference (the word
minus its own blades — the best this construction could show) 0.986 / 0.982;
whole-face IoU (everything inside the front-face outline, no ROI) 0.936 /
0.925; the *other* word's own area that is lit 1.1 % / 1.4 %; false light in
the dark part of the text band 0.16 % / 0.19 %; geometric contrast 0.997 /
0.996. Per letter: V 0.964, O 0.943, G 0.936, L 0.951, E 0.921, R 0.937;
J 0.935, A 0.950, R 0.929, E 0.916, D 0.945.

These are engineering targets met in simulation, not a guarantee of what a
print will show.

## 2. How it was measured

| Engine | Works on | Used for | Independent of |
|---|---|---|---|
| Closed forms | — | acceptance, parallax budget, layout law | everything (hand-derived, unit-tested) |
| Slice-stack model (`stack.py`, `evaluate.py`) | the cutter definitions | optimisation, studies, candidate comparison | CAD kernel, mesh |
| **Embree ray casting** (`verify.py`) | the exported STL | **all verdict numbers in this file** | the slice model (shares only the reference outlines and the camera) |
| OpenCascade line–solid intersection | the exported STEP | cross-check of the ray caster (`test_brep_rays_agree_with_mesh_rays`, 300 rays, ≥ 98.5 % agreement required) | Embree, mesh |
| OpenCascade solid classifier | the BRep | 800 random points, BRep vs slice model: 0 disagreements | boolean engine |
| Mitsuba 3 path tracer | the exported STL | pictures, turntable; one black material | all metrics |
| Tesseract OCR | the path-traced pictures | wrong-word / mirror check | everything above |

The slice model predicted IoU 0.946 / 0.945 for the design eye; the ray-cast
mesh gives 0.940 / 0.934. The difference (≤ 0.011) is the measure of how far
the fast model can be trusted in the studies.

### Camera, registration and ROI

- Pin-hole eye at the stated position looking at the plate reference point;
  image axes fixed by `tests/test_optics.py` (not mirrored, up is up). For the
  orthographic references the rays are cast **parallel**, starting 2 m in front
  of the plate: casting them from an eye 10⁶ mm away, as an earlier version
  did, loses precision in Embree's single-precision arithmetic and produced
  false hits (found by the independent audit).
- The reference for a view is the word's vector outline on the front face
  projected through **the same camera** (a planar homography). There is no
  per-letter warping, no fitting of scale or position to the result, no crop
  chosen after the fact. The frame (1760 × 1216 px at 0.125 mm per pixel at the
  target) holds the whole front face in every view, and the share of the text
  ROI outside the frame is recorded for every one of the 267 eye points:
  largest 0.00 %. (An earlier, smaller frame lost up to 5.6 % of JARED's
  letter area in the views from 25°–30° above.)
- Scores are reported for the active text ROI (the letter band inside the frame
  plus 1.5 mm) *and* for the whole front-face outline. The foot and the area
  outside the plate are not part of either.

![where the scores are taken](figures/stage05_roi_and_reference.png)

## 3. View zones and tolerance (ray-cast on the exported mesh)

Azimuth sweep at 700 mm and 15° elevation, 1° steps near the targets:

| | ≥ 85 % of the letter area lit | ≥ 70 % | ≥ 50 % |
|---|---|---|---|
| VOGLER (nominal 0°) | −6° … +8° | −13° … +17.5° | −22.5° … +18° |
| JARED (nominal 45°) | 41° … 48° | 34° … 52° | 33° … 55° |

(contiguous range around the nominal view in which precision also stays
≥ 0.85; that condition is what ends the 50 % ranges at +18° and 33°.)

![angle sweep](figures/stage05_angle_sweep.png)

- At 700 mm, 1° of azimuth is 12 mm of head movement: the "≥ 85 %" zones are
  about 170 mm (VOGLER) and 85 mm (JARED) wide, the "≥ 70 %" zones about 370 mm
  and 220 mm.
- The JARED zone is lopsided, as predicted in [OPTICS.md](OPTICS.md) §3.3: it
  extends 11° towards the front and 7° towards the side.
- Between about 20° and 33° neither word is clean: both are partly lit. This is
  the transition, shown in `output/slim/renders/transition_22.5deg.png`.

Distance and eye height (IoU; full tables in RESULTS §8):

| | 450 mm | 600–900 mm | 1200 mm |
|---|---|---|---|
| VOGLER, elevation 5°–25° | 0.87–0.91 | 0.88–0.94 | 0.88–0.92 |
| VOGLER, elevation 0° and 30° | 0.84 | 0.85–0.86 | 0.85 |
| JARED, elevation 5°–25° | 0.79–0.88 | 0.82–0.93 | 0.82–0.91 |
| JARED, elevation 0° and 30° | 0.71–0.74 | 0.74–0.77 | 0.75–0.77 |

Azimuth error combined with distance (IoU): VOGLER ±5° 0.86–0.88, ±10°
0.76–0.79 at every distance from 450 to 1200 mm; JARED −5° 0.79–0.83, +5°
0.76–0.80, −10° 0.65–0.68, +10° 0.50–0.57.

Far viewers (someone across the room, eye 10°–20° up): at 2 m and 3 m VOGLER
scores IoU 0.88–0.90 and JARED 0.86–0.90, precision ≥ 0.97 — the channels are
aimed at 700 mm, but the sight lines change little beyond that.

Print error (slice model, RESULTS §5.3): walls that come out 0.1 / 0.2 mm
thinner than the CAD lower the precision at the design eye from 0.998 to about
0.97 / 0.94 (mostly because the letter outlines themselves grow) and raise the
recall; walls 0.1 mm thicker cost about 4 points of recall. The knife edges
left where channels cross — solid that a 0.4 mm nozzle cannot print — do not
matter: removing every feature narrower than 0.5 mm, or 0.7 mm, from each
print layer changes precision and recall at the design eye by at most 0.003.

![heat maps](figures/stage05_heatmaps.png)

Reading of these numbers: VOGLER is tolerant (IoU ≥ 0.84 over the whole tested
range of distance and eye height). JARED meets the 0.80 target for eye heights
5°–25° from 600 mm outwards and is weaker when viewed from desk level (0°),
from steeply above (30°) or from closer than about 500 mm.

## 4. References and what they show

| Reference view | VOGLER P / R / IoU | JARED P / R / IoU | Why it is reported |
|---|---|---|---|
| Design eye (700 mm, 15°) | 1.000 / 0.941 / 0.940 | 1.000 / 0.935 / 0.934 | the verdict |
| Orthographic, 15° elevation | 0.993 / 0.881 / 0.876 | 0.976 / 0.900 / 0.881 | required reference; channels are aimed at a real eye, so an eye at infinity sees them slightly off-axis at the ends |
| Orthographic, 0° elevation | 0.981 / 0.830 / 0.817 | 0.953 / 0.786 / 0.757 | required reference; combines infinity with a 15° elevation error — not a condition a viewer can be in |

The orthographic 0° / 45° views are *not* the design condition and are worse:
the channels are aimed at an eye 700 mm away, so parallel rays meet them up to
8.5° (VOGLER) and 6.8° (JARED) off-axis at the ends of the plate; the 0° row
adds a 15° error in eye height. They are listed so that nothing is hidden.
These are cast with parallel rays (§2); the first release cast them from an
eye 10⁶ mm away, which produced false hits and understated JARED (0.852 /
0.748 instead of 0.881 / 0.757). JARED's worst single-letter recall is 0.707
in the 0°-elevation orthographic view (below the 0.75 target, which applies at
the design eye, where it is 0.916).

Same-bandwidth versus continuous reference: the released design is not a
sampled (louver) image — each letter is one opening — so its reference is the
unbroken letter; the stencil reference (letter minus blades) is reported next
to it everywhere. The sampled candidate B is scored against both references in
[CANDIDATES.md](CANDIDATES.md).

## 5. Pictures (path-traced, CAD-derived)

`scripts/render_release.py`, Mitsuba 3, on the release STL. One opaque black
rough-plastic material (diffuse reflectance 0.022, GGX roughness 0.28) for the
whole part; a matte desk, a matte wall 650 mm behind the part, one ceiling
light panel and dim uniform room ambient. No emissive surface near the part,
no backdrop that belongs to the part, no light behind it, no recolouring, no
text overlays in the scene. Exposure and tone curve are fixed for every
picture. Camera, light and material never change in the turntable; only the
part turns. Two details, so that nobody has to find them in the code: the
desk, wall and light stay fixed to the camera while the part turns, so the
turntable is the part turning, not exactly a viewer walking round it (the wall
behind would then change; what the part itself shows does not); and the render
camera aims 22 mm above the desk, 4.5 mm below the letters' centre used by the
ray verification, which tilts its line of sight by 0.4°. The turntable's
caption strip lies below the scene, never over the part.

| Picture(s) in `output/slim/renders/` | Shows |
|---|---|
| `front_0deg.png`, `right_45deg.png` | the two nominal views |
| `transition_22.5deg.png`, `side_90deg.png`, `top.png` | transition, side and top |
| `closeup_baffles.png` | the blades and channel walls from close up |
| `hero_desk_front.png`, `hero_desk_right.png` | desk-scale views |
| `background_{off_white,light_gray,mid_gray,dark}_az{00,45}.png` | the same two views against four surroundings — **the dark one is the limitation demonstration** |
| `elevation_{00,05,10,25,30}_az{00,45}.png` | eye heights other than 15° |
| `materials/{pla_black,petg_black,pla_white}_az{00,45}.png`, `..._az00_window.png` | the two views in three filaments (RESULTS §10.1) |
| `turntable.mp4`, `turntable.gif`, `turntable/frame_az*.png` | 0° → 90° → 0° with pauses at 0° and 45° |
| `verification/*.png` | the binary ray-cast pictures the scores were taken from |

Machine reading (Tesseract 5.3.4, verbatim output in RESULTS §8.1), on the 22
pictures taken within 5° of a nominal view: VOGLER is returned exactly from
the untouched render in 11 of 11; JARED in 6 of 11 from the untouched render
and in 9 of 11 once the picture is rotated so that its (receding, hence
sloping) text line is level — the two misses are the eye heights of 25° and
30°, where JARED is ragged. No output contains the other word or a mirrored
word. This is a check against wrong or mirrored words, not a measure of
legibility.

Background: the letters are exactly as bright as what lies behind and below
the plate. Measured in the renders (linear light, RESULTS §10), the letters are
30× / 26× (VOGLER / JARED) brighter than the black face against the off-white
surroundings, 27× / 25× against light grey, 19× / 20× against mid grey and
6.5× / 8.1× against the dark set-up (wall and desk reflectance 0.05 / 0.06) —
and in that last case everything is dim in absolute terms, 14 times darker
than against off-white. The dark figure also depends on the black PLA
(modelled at a diffuse reflectance of 0.022) being darker than the
surroundings; on a desk as black as the part the ratio tends to 1 and the
words disappear. This is a property of every aperture design in one black
material and is not worked around.

Filament (RESULTS §10.1, `scripts/material_study.py`): the same release STL
rendered with three material stand-ins from both design eyes in the off-white
surroundings, and once more with a window-sized light behind the viewer
falling on the front face. Letters against the face, VOGLER / JARED: matte
black PLA 30× / 26× (22× for VOGLER with the window light); glossy black PETG
18× / 15× (16×); white PLA+ 2.3× / 2.6× (1.8×). The PETG and white materials
are assumed (gloss and refractive index; no translucency for white, which
would make it worse), so this shows the trend, not those spools. Figure:
[figures/materials_comparison.png](figures/materials_comparison.png).

## 6. Geometry, mesh and manufacturing checks

| Check | Result |
|---|---|
| BRep validity (`BRepCheck`), nameplate / coupon | valid / valid |
| Solids in the released nameplate | 1 (after dropping 6 crumbs totalling 0.23 mm³) |
| Boolean passes with manifold + cutter-removed check | 11 passes, 0 retries needed (nameplate); 0 retries (coupon) |
| BRep vs slice model, 800 random points | 0 disagreements (nameplate), 0 (coupon) |
| STL: watertight, consistent winding, one body, no degenerate triangles | yes (both parts, both orientations) |
| BRep volume vs mesh volume | relative difference 1.7 × 10⁻⁶ |
| Dimensions (exact, from edges) | 203.20 × 26.00 × 47.00 mm |
| Print STL = design STL rotated, not scaled | same triangle count, same sorted edge lengths (`test_print_stl_is_the_same_solid_lying_on_its_back`) |
| Structure, stability, printability | RESULTS §7, [FINAL_REPORT.md](FINAL_REPORT.md) §3 |
| Slicer (PrusaSlicer 2.7.2, generic profile, supports off) | RESULTS §9: on the 11 audited layers (of 130) no extrusion lies more than 0.2 mm inside any opening; at most 2.5 mm² (nameplate) / 0.75 mm² (coupon) of thin feature per layer left without plastic; outline covered ≥ 99.6 %; the slicer marks 36 mm of perimeter as printed over air. Because supports were off, the slicer could not have added any — that is a setting, not a result |
| Supports | Must be off. Overhang profile from the triangles (RESULTS §7): 2 379 mm² of downward-facing wall at 45°–50° from the build direction, 134 mm² at 50°–55°, 19 mm² at 55°–60°, about 8 mm² steeper (mostly the identifier pockets). With supports switched on, PrusaSlicer would add 7.6 cm³ of support inside the letter channels (RESULTS §9) — impossible to remove. Whether the 50°–60° walls print cleanly is tested only by the coupon (row 4) |
| Automated tests | 52 pass (`python -m pytest`): frame and handedness (7), slice model against the closed forms (26), cutter rules on the release design (13), exported files (6) |

## 7. What has NOT been validated

- **No physical print exists.** Wall opacity, real minimum wall, stringing in
  the openings, surface finish of the leaning walls, elephant foot on the back
  openings, warping along 203 mm and the real look against a real desk are all
  unknown. The coupon exists to answer the first five in two hours of printing.
- The owner's printer is known (ELEGOO Centauri Carbon 2), but ElegooSlicer
  could not be run here; the slicer check used PrusaSlicer with a generic
  profile. The owner's filament (ELEGOO Matte PLA, Matte Black) has not been
  printed or measured; its layer bonding, reported weaker than plain PLA's,
  is untested.
- Human legibility was judged by the author on the renders and by OCR as a
  sanity check; no unprimed reader has seen the object.
- Lighting other than the ordinary room set-up in the renders and the window
  behind the viewer in the filament comparison (for example a strong lamp
  behind the plate, or direct sun on the front) was not simulated.
