# Candidate mechanisms (Stage 02)

Five aperture mechanisms and one relief-only comparison were **built as real
CadQuery solids** at full length, with the same letters, the same 10.4 mm plate
(one also at 28 mm), the same body and foot and the same printable feature
sizes, then measured and rendered the same way. Source:
`src/nameplate_slim/candidates.py`, `scripts/stage02_candidates.py`; numbers:
[RESULTS.md](RESULTS.md) §4 and `output/slim/metrics/stage02_candidates.json`;
solids: `output/slim/stl/candidates/*.stl`.

Optics here are **model** results (slice-stack rays on the same cutters that
CAD subtracts, design eye 700 mm / 15°, loose pieces removed before scoring);
solid counts, volumes and loose volumes are **CadQuery** results; the pictures
are path-traced from the candidate STLs with one black material.

![candidates](figures/stage02_comparison.png)

## The candidates

| | Mechanism | How it is made |
|---|---|---|
| **A** | Two-mask parallax barrier | Two 2 mm masks, one at the front face and one at the back face, joined by a 3 mm frame; hollow in between. Each mask carries the openings of both words where their sight lines cross it; 1.0 / 0.9 mm blades as in C. |
| **B** | Interleaved louver lattice | Fixed 8 mm pitch. In every period one straight slot 2.6 mm wide samples VOGLER and one oblique slot 3.4 mm wide samples JARED, with 1.0 mm walls between. Slots exist only where the word has ink. |
| **C0** | Plain two-direction cut, 10.4 mm | Both words cut through the solid plate along their own sight lines. No blades, no relief. |
| **C0-28** | The same at 28 mm | As C0, plate 28 mm thick: the "let depth do it" option inside the 24–30 mm figure. |
| **C** | Inverse-visibility hull (**selected**) | C0 plus sight-line blades wherever a clear run exceeds the parallax budget, plus clearance-limited eye-box relief (see [OPTICS.md](OPTICS.md) §3.4–3.5). |
| D | Relief only (secondary comparison) | VOGLER raised 1.2 mm on a solid bar. No openings. |

All of A–C use the same polarity: bright letters (the surroundings seen through
openings) on a dark body.

## Measured

| | A two-mask | B lattice | C0 plain 10.4 mm | C0 plain 28 mm | **C hull** | D relief |
|---|---:|---:|---:|---:|---:|---:|
| VOGLER precision / recall / IoU | 0.921 / 0.944 / 0.874 | 0.999 / 0.318 / 0.317 | 0.712 / 0.987 / 0.705 | 0.924 / 0.984 / 0.910 | **0.998 / 0.947 / 0.945** | no openings |
| JARED precision / recall / IoU | 0.921 / 0.952 / 0.880 | 0.999 / 0.420 / 0.420 | 0.705 / 0.992 / 0.701 | 0.914 / 0.985 / 0.901 | **0.999 / 0.944 / 0.943** | no openings |
| False-bright share of what is lit (cross-talk), V / J | 7.9 % / 7.9 % | 0.1 % / 0.1 % | 28.8 % / 29.5 % | 7.6 % / 8.6 % | **0.2 % / 0.1 %** | — |
| Objective loss (17 eye points per word) | 0.384 | 0.771 | 0.926 | 0.585 | **0.189** | — |
| VOGLER zone (recall ≥ 0.6 and precision ≥ 0.85) | −12.5° … +12.5° | none | none | −5° … +7.5° | **−17.5° … +17.5°** | — |
| JARED zone | 37.5° … 50° | none | none | 42.5° … 47.5° | **35° … 52.5°** | — |
| Open area of the letter band | 62 % | 33 % | 64 % | 59 % | 62 % | 0 |
| Narrowest opening / thinnest wall | 4.8 mm / 1.0 mm | 2.6 mm slots / 1.0 mm | 12.4 mm / — | 12.4 mm / — | 4.8 mm / 0.9 mm | — |
| Solids in CAD / volume that falls out | 5 / 19 mm³ | 1 / 0 | 15 / **7 393 mm³** | 15 / **15 227 mm³** | 7 / 0.2 mm³ | 1 / 0 |
| Longest unsupported span, printed on its back | **38.6 mm** | 5.7 mm | 5.2 mm | 17.6 mm | 8.8 mm | — |
| Volume | 44 cm³ | 88 cm³ | 62 cm³ | 146 cm³ | 63 cm³ | 115 cm³ |
| CadQuery solid valid | yes | yes | yes | yes | yes | yes |

Angular behaviour (recall of the intended word, model):

![acceptance](figures/stage02_acceptance.png)

## What each one does, and why

**A — two-mask barrier.** A ray is bright if it passes an opening in both
masks. With two words in each mask there are four kinds of opening pairs and
only two are wanted; wherever a front opening of one word lines up with a back
opening of the other, light gets through. The measured cross-talk is 8 % of the
lit area at the *correct* viewing points (precision 0.92), visible in the
render as ragged ghost shapes in and between the letters. It is the lightest
candidate (44 cm³) and looks airy, but the hollow needs the front mask printed
as a 2 mm roof over spans of up to 39 mm — supports inside a closed cavity, or
bridges — and thin unsupported masks are the weakest structure of the set.
Baffles between the masks to stop the ghost paths turn it, step by step, into C.

**B — interleaved lattice.** No ghosts (precision 0.999) and a pleasant regular
grille, one piece with nothing loose. But each word is sampled by slots that
cover a third of its area: recall 0.32 / 0.42 against the unbroken word, and it
never reaches the "recall ≥ 0.6" zone at any angle. Against its own
same-bandwidth reference (the word multiplied by the slot comb, which can show
33 % / 44 % of the letter area) it scores IoU 0.953 / 0.964 — the geometry does
what a lattice can do; a lattice at this pitch simply cannot carry bold
letters. In the render the words are a row of dim bars. A finer pitch would
need slots and walls below what prints reliably (the budget is 8 mm = 2.6 + 3.4
+ two 1.0 mm walls), and narrower slots close faster off-axis.

**C0 — plain cut.** The most elegant idea and the most open, but two things
fail at 10.4 mm. Every letter counter and every piece between crossing channels
is cut loose — 15 solids, 7.4 cm³ would fall out of the print — and with those
gone, plus long bars that are see-through from both directions, 29 % of what is
lit is false (precision 0.71). No usable zone.

**C0 at 28 mm.** Depth does block the direct leaks (the plain-cut leak with the
counters held in place falls to 0.1 % at 28 mm, RESULTS §2), but nothing holds
the counters, so they still fall out (15 cm³) and precision stays at 0.92. The
view zone shrinks to about a third (VOGLER −5° … +7.5°, JARED ±2.5°) because
the acceptance of every opening scales with 1/depth, and the part weighs 146 cm³
— a block, which the brief explicitly does not want.

**C — inverse-visibility hull (selected).** Blades do both jobs that C0 lacks:
they close the long runs for the wrong viewer and they tie the counters to the
body, at a cost of about 5 % of the letter area. Precision 0.998 / 0.999,
recall 0.947 / 0.944, the widest zones of all candidates, one connected solid
(0.2 mm³ of crumbs), meant to print on its back without supports (the
overhang question is discussed in DECISIONS D-11). It is the only candidate
that meets the Stage-05 targets, and it does so at the smallest depth. Its
look — bold stencil letters crossed by hair lines in a solid black bar — is
also the most deliberate of the five.

How C relates to the brief's inverse-visibility formulation: the mandatory
free space is the union of both words' sight-line channels (every bright ray
of either word must pass); a dark ray is in conflict when its whole path lies
inside that free space, so no blocker can be placed without darkening a bright
ray of the other word. That conflict set is exactly the plain cut's
false-bright light: 11.4 % / 12.4 % of the letter area at 10 mm when every
counter is imagined held in place (RESULTS §2), and 29 % of the lit area once
the loose counters are removed as they would fall out of a print (C0 above). C
resolves the conflicts by
relaxing bright rays: the blades are the relaxed ray samples, placed by a
constructive rule (every clear run shorter than the parallax walk, blades
along the owner word's sight line, anchored in solid) rather than by a set
cover or MILP; the residual conflict after blades and relief is 0.2 % / 0.1 %
of the lit area. The reconstruction is not a voxel solution converted to CAD:
the same cutter definitions drive the ray model and the CadQuery booleans, and
the exported solid is checked against the model point by point.

**D — relief only.** Black letters raised on a black bar: in the render the
letter tops and the face differ by 1 % in luminance (0.0526 against 0.0516,
Michelson contrast 0.010); what can be seen is a thin shadow line that depends
on where the light is. And relief has no directional selectivity — VOGLER shows
from every angle and JARED from none. It does not meet the primary requirement
and is not presented as an alternative.

## Selection and sensitivity

C is selected. How sensitive that is:

- **Depth:** the model optimum of C is flat from 10 to 11 mm; below 9.5 mm the
  blade count jumps and VOGLER starts to leak, above 12 mm the zones narrow
  (RESULTS §5.1, `figures/stage03_pareto.png`).
- **Typeface:** seven of eight open faces give a loss within 0.02 of the best
  with the same rules; one with very wide strokes fails (RESULTS §3).
- **Viewer position, print error:** see [VALIDATION.md](VALIDATION.md) §3 for
  the released part. Walls that print 0.1–0.2 mm thinner than CAD lower the
  precision at the design eye from 0.998 to 0.97 / 0.94, mostly because the
  letter outlines themselves grow; walls 0.1 mm thicker cost 4 points of recall
  (model, RESULTS §5.3).
- **What would change the choice:** a requirement for a see-through, airy look
  would favour A with baffles; a requirement that the letters contain no hair
  lines was not met at this depth by any candidate tried here: without blades
  (C0) the long runs leak and the counters fall out.

G1 (credible ray-based discrimination with real geometry, no rendering tricks)
is met by C. The same conclusion is re-measured on the exported release mesh in
[VALIDATION.md](VALIDATION.md).
