# Optics, typography and feasibility (Stage 01)

What this file is: the geometry the whole design rests on, the limits that
follow from it, and the choices made because of them. Every number is either a
**closed form** (hand-derived, pinned by a unit test), or a **model** result
(slice-stack ray model, `scripts/stage01_optics.py`, tables in
[RESULTS.md](RESULTS.md) §1–3). Nothing here is a physical measurement.

## 1. Frame and conventions

Right-handed, millimetres, radians inside the code (degrees only at the
interface).

```
        +Z up
         |      +Y  depth, away from the front viewer
         |    /
         |  /
         o--------> +X  length = the FRONT viewer's right
   front face of the plate: y = 0      back face: y = 10.4    desk: z = 0
```

| Item | Definition |
|---|---|
| Front viewer | at `(0, −D, z_eye)`, looks along +Y |
| Right-oblique viewer | at `(D sin θ, −D cos θ, z_eye)`, θ = +45° (the viewer has moved to **their** right) |
| Horizontal image axis | `u = x cos θ + y sin θ`; vertical image axis `z` |
| Ray through the plate | enters at `x_f` on the front, leaves the back at `x_b = x_f − (y_b − y_f) tan φ` — towards −X for the oblique viewer |
| Parallax | at φ = 45° a depth *d* gives *d* mm of sideways travel; at 0° none |

Handedness is not assumed, it is tested (`tests/test_optics.py`):
`test_frame_is_right_handed_and_viewer_axes`,
`test_oblique_ray_moves_minus_x_by_depth_times_tan`,
`test_camera_is_not_mirrored`, and
`test_asymmetric_letter_reads_unmirrored_from_both_eyes`, which cuts a letter
**F** through a plate for each viewer and requires the un-mirrored F to match
(IoU > 0.97) and the mirrored one to fail (IoU < 0.5). On the released files
the same question is asked again by `tests/test_release.py::test_mirrored_target_scores_worse`
and by the OCR check of the renders ([VALIDATION.md](VALIDATION.md)).

## 2. Design eye points

| | Front (VOGLER) | Right oblique (JARED) |
|---|---|---|
| Azimuth | 0° | +45° |
| Distance from the plate centre | 700 mm | 700 mm |
| Elevation above the letter centre | 15° | 15° |
| Eye position (x, y, z) mm | (0, −676.1, 207.7) | (478.1, −478.1, 207.7) |

700 mm is the middle of the 450–1000 mm desk range. The elevation is 15° —
the top of the 5–15° "seated" range of the brief — because a nameplate on a
desk is looked *down* on: a part designed for 15° serves eyes from about 5° to
25°, a part designed for 5° serves 0° to 15° and has lost much of JARED by 25°
(decision D-07; model sweep in [RESULTS.md](RESULTS.md) §5.2, ray-cast tables
for the released part in §8). Orthographic 0°/45° views are reported as a
reference only.

### Perspective matters: the sight lines are not parallel

Across the 203.2 mm length one eye sees the plate along different directions:

| Position on the plate | Front sight line | Oblique sight line | Sideways walk between the two, per mm of depth | Local anamorphic stretch 1/cos φ |
|---|---:|---:|---:|---:|
| left end, x = −101.6 | +8.55° | 50.49° | 1.062 | 1.57 |
| centre, x = 0 | 0° | 45.00° | 1.000 | 1.41 |
| right end, x = +101.6 | −8.55° | 38.22° | 0.938 | 1.27 |

(closed form; `test_parallax_walk_budget`.) A channel that is parallel to the
nominal direction is therefore up to 8.5° (front) or 6.8° (side) off the real
sight line at the ends. Channels are **aimed at the eye**, each along its own
sight line. The price is that the orthographic reference view is worse than
the real one; the gain, with the same rules and the same blades:

| Channels | Scored from the eye at 700 mm (VOGLER / JARED IoU) | Scored from infinity (VOGLER / JARED IoU) |
|---|---|---|
| aimed at the eye at 700 mm (**selected**) | 0.946 / 0.945 | 0.889 / 0.889 |
| collimated (parallel) | 0.899 / 0.856 | 0.951 / 0.940 |

(model, `stage01_collimated.json`.) A real viewer is at 0.45–1.2 m, never at
infinity, so the aimed channels are the right ones.

## 3. What a shallow slab can and cannot do

### 3.1 The classic two-silhouette solid — quantified and rejected

The old deep sculpture was the intersection of two extruded words: material
exists only where **both** words have ink, and each viewer sees a dark word
against the open background. Evaluated exactly for these two words, the real
eye points and this envelope (model, [RESULTS.md](RESULTS.md) §2):

| Plate depth | VOGLER ink that can exist | JARED ink that can exist | Separate unconnected lumps |
|---:|---:|---:|---:|
| 10 mm | 77 % | 86 % | 16 |
| 28 mm | 85 % | 99 % | 18 |
| 38.1 mm (the hard limit) | 84 % | 99 % | 21 |

It never reaches a complete VOGLER inside 38.1 mm and it is always a cloud of
loose pieces with nothing to hold them. **Rejected.** No claim is made that a
dual orthographic mask intersection fits this depth: it does not.

### 3.2 The complement works: bright letters through a dark slab

Turn the polarity round: one connected black slab, and each word *cut through
it along its own sight lines*. A viewer on a word's sight lines looks straight
through its channels at whatever is behind the plate; that is the bright
letter. Connectivity is no longer a problem (the slab is one piece); the
problem becomes **leakage** — light that gets through where the viewer should
see black:

| Plate depth | False-bright area, VOGLER view | False-bright area, JARED view |
|---:|---:|---:|
| 8 mm | 13.5 % | 14.8 % |
| 10 mm | 11.4 % | 12.4 % |
| 12 mm | 10.0 % | 10.0 % |
| 24 mm | 2.2 % | 0.7 % |
| 28 mm | 0.1 % | 0.0 % |

(plain two-direction cut, no blades, no relief, design eye; % of the word's
letter area.) Depth alone cures leakage only from about 28 mm, and §3.3 shows
what that depth costs. The released design cures it at 10.4 mm with blades (§3.4).

### 3.3 Angular acceptance of a straight-walled opening (closed form)

An opening of width *w* through depth *d*, cut along direction `axis`, passes
this fraction of its width to a viewer at azimuth `az`:

```
T = max(0, 1 − d · |tan(az) − tan(axis)| / w)
```

(`optics.channel_transmission`; unit-tested, and the slice model reproduces it
to within one pixel: `test_straight_slot_acceptance_matches_closed_form`,
`test_oblique_slot_acceptance_matches_closed_form`.) For the released layout at
*d* = 10.4 mm:

| Opening | Half clear at | Fully closed at |
|---|---|---|
| VOGLER stem, 6.6 mm | ±17.6° | ±32.4° |
| widest VOGLER cell between blades, 9.3 mm | ±24.0° | ±41.7° |
| JARED stem, 7.2 mm on the plate (5.3 mm as seen) | 33.1° and 53.4° | 16.9° and 59.5° |
| widest JARED cell, 9.4 mm on the plate (6.7 mm as seen) | 28.6° and 55.5° | 5.3° and 62.3° |

Two consequences:

- **Depth narrows the view zone in proportion.** At 28 mm the same 6.6 mm stem
  is half closed 6.7° off-axis and gone at 13.3°. A thick slab reads from one
  spot only. This is why the optical plate is 10.4 mm and the 24–30 mm of the
  brief is met by the *overall* depth including the foot (decision D-03).
- **The oblique zone is lopsided.** `tan` grows faster above 45°, so JARED
  survives further towards the front (33°) than towards the side (53°). The
  nominal azimuth stays 45°; the asymmetry is reported, not hidden (D-15).

### 3.4 The parallax budget and the blades (closed form)

Take a clear run of width *w* belonging to VOGLER. The oblique viewer's sight
line walks sideways by `d · walk` while crossing the plate (`walk` = 0.94–1.06
mm per mm, table in §2). If `w ≤ d · walk`, every oblique ray that enters the
run hits its far wall: the run is black from 45°. If `w` is longer — the bar
of the L, the bowl of the O — the excess leaks. So long runs are divided by
**blades**: full-depth walls 1.0 mm (front word) or 0.9 mm (side word) thick,
each lying exactly along *its own* word's sight line.

- Its own viewer sees a blade edge-on: a hair line 1 mm wide.
- The other viewer sees it broadside: a wall that closes the run.

Budget at 10.4 mm, with a 5 % reserve (κ = 0.95):

| | Clear-run limit | Where it binds |
|---|---|---|
| VOGLER | 9.3 mm on the plate | right end (walk 0.938) |
| JARED | 6.7 mm as seen = 9.4 mm on the plate at the centre | right end (as-seen walk 0.676) |

(`DesignParams.gap_limits`; enforced by `test_clear_runs_respect_the_parallax_budget`.)
The same blades tie every letter counter (the insides of O, A, R, D) to the
body, so there are no floating islands. The release has 22 blades in VOGLER and
19 in JARED. Their optical cost is the area they cover, about 5 % of the letter
area: at the design eye the words score a recall of about 0.94 against the
*unbroken* letters (exact figures in [VALIDATION.md](VALIDATION.md)).

The four visibility cases — bright for both, front only, side only, neither —
all occur in one horizontal slice of the same black material:

![top view and acceptance](figures/stage01_top_view_and_acceptance.png)

### 3.5 Elevation, and why the channel floors are flared

A channel aimed at an eye 15° up has a floor and a ceiling that slope at 15°.
An eye at a different height loses `d · |tan ε − tan 15°|` from the top or the
bottom of every opening: 1.6 mm at 23°, 1.5 mm at 7°, out of horizontal
strokes that are 5.8 mm (VOGLER) and 5.0 mm (JARED) high — about 30 % of each
bar. So the floors are dropped and the ceilings raised towards the back until
every eye from 2° to 30° has a clear path (**relief**), and the letter edges
are opened by ±6° (VOGLER) / ±5° (JARED) in azimuth. Relief is the dangerous
part of the design — hollowing the slab lets the *other* word's sight lines
through — so it is limited everywhere by an explicit clearance to those sight
lines (0.8 mm) and to neighbouring cuts (1.2 mm); see D-09 and
`src/nameplate_slim/tools.py`. Of the ideal vertical relief (floors 3.2 mm and
ceilings 2.4 mm at the back face for VOGLER, 4.6 mm and 3.4 mm for JARED) 65 %
survives these limits in VOGLER and 41 % in JARED.

### 3.6 End losses

Oblique sight lines leave the back face up to `10.4 · tan 50.5° = 12.6 mm` to
the left of where they entered. JARED therefore cannot start at the left end of
the plate: its first letter begins 23.4 mm in, and the usable as-seen width
falls with depth — 136 mm at 4 mm, 132 mm at 10.4 mm, 119 mm at 28 mm, 112 mm
at 38.1 mm ([RESULTS.md](RESULTS.md) §2, last column). Another reason to stay thin.

### 3.7 Budget summary

| Quantity | Value | Kind |
|---|---|---|
| Optical plate depth | 10.4 mm | chosen (D-03) |
| Sideways walk between the two views | 0.94–1.06 mm per mm depth → 9.8–11.0 mm across the plate | closed form |
| Longest clear run allowed | 9.3 mm (VOGLER), 9.4 mm on plate (JARED) | closed form × 0.95 |
| Blade thickness | 1.0 mm / 0.9 mm (1.15–1.4 mm wide in a print layer for the oblique ones) | chosen, below the brief's 1.2 mm local-detail figure — a deliberate deviation (DECISIONS D-18); printable as two 0.45 mm lines (assumed until the coupon is printed; coupon row 3 tests 0.8 / 1.0 / 1.2 mm) |
| Thinnest letter stroke | 6.6 mm (VOGLER), 5.3 mm as seen = 7.2 mm on plate (JARED) | from the font |
| Lateral resolution | not sampled: the letter outline itself is cut; limited by the 0.4 mm nozzle | — |
| Open (bright) area | VOGLER letters 40 % of their bounding band; JARED 42 % | from the font |
| Eye box built into the walls | elevation 2°–30°; azimuth ±6° / ±5° | chosen (D-07, D-09) |

A 10–30 mm slab **cannot** show two independent, arbitrary, continuous
pictures from arbitrary angles; it can show two words from two *zones*, with a
transition in between where both are partly visible. That is the realistic
result and it is what is delivered. Measured zone sizes: [VALIDATION.md](VALIDATION.md).

## 4. Typography

### 4.1 Targets

Both targets are vector outlines taken from the font files (fontTools +
HarfBuzz shaping, `src/nameplate_slim/typography.py`); nothing is drawn by hand.

![targets](figures/stage01_target_masks.png)

| | VOGLER (front) | JARED (right oblique) |
|---|---|---|
| Cap height | 31.0 mm | 31.0 mm (same apparent height) |
| Baseline above the desk | 11.0 mm | 11.0 mm (shared baseline) |
| Width | 196.0 mm on the plate (3.6 mm margins) | 123.7 mm **as seen** = 173.2 mm on the plate |
| Fitting | letter-spaced from a natural 178.2 mm | letter-spaced from a natural 118.1 mm |
| Geometric condensing | none | none |

### 4.2 JARED is sized for what the oblique viewer really sees

From 45° the 203 mm plate subtends only about 144 mm, less the end loss of
§3.6: 132 mm is available and JARED uses 94 % of it. The five letters are laid
out *as they should look* and then mapped onto the front face by inverse
projection through the real eye:

```
ds = cos φ(x) · dx        (s = as-seen coordinate, φ = local sight-line azimuth)
x(s) = X0 − Y0 · sinh( asinh((X0 − x_ref)/Y0) − s/Y0 )      (eye at (X0, −Y0))
```

so the local stretch is `1/cos φ`: 1.28 at the near (right) end of the word
and 1.53 at the far end, letter by letter J 1.51, A 1.46, R 1.40, E 1.35,
D 1.30 — not a uniform 1/cos 45° = 1.41. Each letter keeps its drawn
proportions for the oblique viewer although the incidence angle changes by 12°
along the plate (`test_oblique_map_inverse_and_local_stretch`). The two words
are **not** forced to the same width: VOGLER spans 196 mm, JARED appears 124 mm
wide at the same height.

### 4.3 Candidate fonts (all open-licensed)

Eight bold sans faces were pushed through identical rules — same depth, blade
rule, relief and objective, side word tried at five positions, no per-letter
kerning ([RESULTS.md](RESULTS.md) §3):

| Front + side face | JARED fit | Blades F / S | VOGLER P / R | JARED P / R | Loss | Loose mm³ |
|---|---|---|---|---|---:|---:|
| **Archivo 700/92 + 600/75 (selected)** | letter-spaced | 22 / 19 | 0.998 / 0.946 | 0.998 / 0.944 | 0.189 | 0.0 |
| Archivo 700/100 + 600/80 | condensed to 99 % | 22 / 22 | 0.997 / 0.948 | 0.998 / 0.935 | 0.203 | 11.8 |
| Inter Bold | condensed to 90 % | 26 / 22 | 0.996 / 0.933 | 0.999 / 0.933 | 0.205 | 0.7 |
| Barlow Bold + SemiCondensed Bold | letter-spaced | 21 / 18 | 0.979 / 0.943 | 0.999 / 0.943 | 0.209 | 0.0 |
| Montserrat 700 | condensed to 80 % | 23 / 24 | 0.998 / 0.944 | 0.999 / 0.928 | 0.206 | 3.9 |
| Saira 700 | condensed to 92 % | 21 / 9 | 0.875 / 0.955 | 0.985 / 0.975 | 0.302 | 148.6 |
| Mona Sans 700 | condensed to 91 % | 22 / 24 | 0.989 / 0.950 | 0.997 / 0.932 | 0.206 | 7.2 |
| Liberation Sans Bold | condensed to 82 % | 24 / 24 | 0.996 / 0.943 | 0.999 / 0.929 | 0.198 | 0.5 |

At the release depth the selected face has the lowest loss (0.189; six others
0.198–0.209). Saira, the face with the widest strokes (7.8 mm stems against a
9.3 mm budget), fails at this depth: 149 mm³ of letter interior comes loose
and VOGLER leaks (precision 0.875). Beyond the score:

- **Archivo** has a width axis, so both words get their width from the *design*
  of the typeface; five of the other faces had to be squeezed geometrically by
  8–20 % to fit JARED (and the wider Archivo setting by 1 %).
- Its bowls (O, G, D) are tall with nearly straight sides and generous
  counters, its R has a straight open leg, the J sits on the baseline with a
  short hook, the A is wide with a low crossbar — all shapes that survive
  blades well.
- Weight 700 for VOGLER, 600 for JARED: JARED's strokes are stretched 1.3–1.5×
  on the plate, and the lighter weight keeps them (7.2–7.9 mm) inside the
  9.4 mm budget so that no blade has to split a stem.

Licence and provenance: Archivo version 2.001 (© 2020 The Archivo Project
Authors), SIL Open Font License 1.1, committed as `assets/fonts/Archivo-VF.ttf`
with `assets/fonts/archivo/OFL.txt`; original file `Archivo[wdth,wght].ttf`,
downloaded on 2026-11-27 from the google/fonts repository (`ofl/archivo/`),
SHA-256 `0e094a7d…b05053` — full record in
[`assets/fonts/README.md`](../../assets/fonts/README.md). The comparison faces
are downloaded on demand by `scripts/fetch_fonts.py` into a git-ignored folder
and are not redistributed. No proprietary font is used.

### 4.4 Polarity

Bright negative-space letters in a dark body are the primary and only released
polarity (§3.2). Dark letters on an open background were evaluated and rejected
(§3.1). No part of the effect uses a second material, a surface colour, gloss,
or any marking: the letters are holes.

## 5. Limits that follow from the optics (stated, not hidden)

- Two **zones**, not two pictures for every angle. Between about 20° and 33°
  both words are partly visible.
- The letters show whatever is behind and below the plate. At 15° elevation the
  sight lines through the letters land on the desk roughly 40–160 mm behind the
  plate. A light desk or wall gives strong contrast; a black desk gives almost
  none. No backdrop is part of the design.
- Readability falls off with eye height outside about 5°–25° and with distance
  below about 450 mm (the perspective changes faster than the walls allow).
- Fine hair lines (the blades) cross the letters; from the correct view they
  are 1 mm wide.

## 6. Reproduce

```bash
python scripts/stage01_optics.py
```

writes `output/slim/metrics/stage01_*.json` and `docs/slim/figures/stage01_*.png`;

```bash
python -m pytest tests/test_optics.py tests/test_stack.py -q
```

runs the convention and closed-form tests.
