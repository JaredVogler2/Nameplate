# Status — slim black nameplate, rev. JV-S1

**Label: PRINT-READY PROVISIONAL.** Digital work is complete; no part has been
printed. Physical gates wait for the owner.

## Gates

| Gate | Requirement | Status | Evidence |
|---|---|---|---|
| G1 | Analytical feasibility; real candidate ray tests | **passed (digital)** | [OPTICS.md](OPTICS.md), [CANDIDATES.md](CANDIDATES.md), RESULTS §1–4 |
| G2 | Printable coupon + preliminary optical validation | **digital part passed**; physical coupon **pending — owner** | [COUPON.md](COUPON.md), `calibration/slim/`, RESULTS §6, §9 |
| G3 | Full CAD, connected geometry, measured two-view readability | **passed (digital)** | [VALIDATION.md](VALIDATION.md), RESULTS §7–8 |
| G4 | Print release: verified files, slicer where available | **passed with a generic slicer profile**; printer known (ELEGOO Centauri Carbon 2): both parts fit, ElegooSlicer settings written (PRINT_GUIDE §4); a slice in ElegooSlicer itself **pending — owner** (not available here) | [PRINT_GUIDE.md](PRINT_GUIDE.md), `output/slim/manifest.json`, RESULTS §9 |
| G5 | Physical print, owner-confirmed optics and structure | **not started — owner** | [PHYSICAL_TEST.md](PHYSICAL_TEST.md) |
| Audit | Independent review | **done**: no critical finding, label confirmed; one major and fifteen minor findings fixed or answered (FINAL_REPORT §8) | [FINAL_REPORT.md](FINAL_REPORT.md) §8 |

## Stages

| Stage | Deliverables | State |
|---|---|---|
| 01 Optics and type | OPTICS.md, target masks, convention tests, budgets, 8-font comparison | done |
| 02 Candidates | 5 mechanisms + relief-only as CadQuery solids, ray metrics, renders | done |
| 03 Optimisation and coupon | objective + deterministic search, depth / width / elevation / tolerance / blade studies, coupon C2 (STEP, STL, drawing, rays, renders, slicer) | done (digital) |
| 04 Full CAD | CadQuery BRep, per-boolean checks, connectivity, sections, stability, printability, bed fit | done |
| 05 Verification | ray casting on the exported STL (267 eye points, parallel rays for the orthographic references, no view cropped), heat maps, CSV/JSON, path-traced stills and turntable, OCR check | done |
| 06 Release | STEP + STL, manifest with hashes, print package, PRINT_GUIDE, slicer check | done (generic profile) |
| 07 Physical test | protocol written | **waiting for the owner** |
| 08 Audit | independent agent review, fixes, FINAL_REPORT | done |

## Open items (owner)

1. **Get a spool of opaque black PLA or PLA+** (matte if possible). The spools
   on hand, white PLA+ and black Rapid PETG, are not the design material
   (PRINT_GUIDE §1a, RESULTS §10.1). Printing the nameplate in the black PETG
   is your call: it is outside the brief, its letters stand out about 40 %
   less from the face in the simulation (18× instead of 30× brighter), and it
   strings and droops more easily. Tell me if you choose it.
2. Print `output/slim/stl/coupon_C2_print.stl` and report as described in
   PHYSICAL_TEST.md §1 (photos at 0° and 45°, ladder results, sizes). A white
   PLA+ coupon can be printed now as a print test only; the optical test needs
   black (PHYSICAL_TEST §0).
3. Say what the real desk and wall behind the nameplate look like (light, dark,
   cluttered). The letters show exactly that.
4. Confirm that **overall length** 203.2 mm with a **letter span** of 196.0 mm
   is what is wanted (the alternative, 203.2 mm of letters, needs a longer part).
5. Confirm the usual viewing height. The design eye is 15° above the plate
   (about 180 mm above it at 700 mm); a lower position favours `el_nom = 10`.

## Open items (design, none blocking the coupon)

- Printer-specific slicing: the Centauri Carbon 2 recipe is written
  (PRINT_GUIDE §4), but ElegooSlicer cannot be run here; the owner's slice
  preview is the check.
- Blade thickness (1.0 / 0.9 mm, below the brief's 1.2 mm local-detail figure,
  DECISIONS D-18) and the smallest reliable wall are assumptions until the
  coupon ladder has been printed (row 3 brackets 0.8 / 1.0 / 1.2 mm).
- Whether the steepest channel walls (50°–60° from the build direction, about
  150 mm² near the left end of JARED) print cleanly without support — coupon
  row 4 answers this for the owner's printer. If they droop, the fall-back is
  less azimuth relief on JARED's overhanging walls, measured in CAD: half the wall area steeper than 50°, about 3 mm² steeper than 55° (DECISIONS D-19).
- Lighting: one ordinary room set-up, plus a window behind the viewer for the
  filament comparison; nothing else was simulated.

## Revision log

| Revision | Date | What | Result |
|---|---|---|---|
| (pre-release build) | 2026-11-27/28 | first complete build, plate 12.0 mm, foot 14 mm | discarded: depth study with the final rules gave 10–11 mm the lowest optical loss (DECISIONS D-17) |
| **JV-S1** | 2026-11-28 | plate 10.4 mm, foot 15.6 mm, overall 203.2 × 26.0 × 47.0 mm; layout re-optimised | released as PRINT-READY PROVISIONAL |
| coupon C1 | 2026-11-28 | 62 × 26 × 47 mm, letters R / A, slot and blade ladder with eye-box relief | superseded by C2 after the audit (ladder widths differed front to back; no overhang rung); never printed |
| **coupon C2** | 2026-11-28 | same letters; prismatic ladder with a 2.0 mm wall rung, 0.8 / 1.0 / 1.2 mm blades and an overhang rung at 50 / 55 / 60° | released; not printed |
| JV-S1 (audit fixes) | 2026-11-28 | same geometry (STL byte-identical); STEP now byte-reproducible; tip angles from the real desk contact; documents corrected | released as PRINT-READY PROVISIONAL |
| JV-S1 (owner's equipment) | 2026-11-28 | printer and spools known: ElegooSlicer settings for the Centauri Carbon 2 (PRINT_GUIDE §4); filament comparison black PLA / black PETG / white PLA+ (RESULTS §10.1, DECISIONS D-20) | no geometry change; STL files unchanged |

## What would change the status

- Coupon printed and both letters read → proceed to the nameplate.
- Nameplate printed, both words read from their zones, stands, openings clear →
  **PHYSICALLY VERIFIED** (owner's statement and photos recorded in
  PHYSICAL_TEST.md §4).
- Any failure → the table in PHYSICAL_TEST.md §2 says which parameter changes;
  CAD, metrics and a new coupon follow under a new revision ID.
