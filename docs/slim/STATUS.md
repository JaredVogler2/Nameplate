# Status — slim black nameplate, rev. JV-S1

**Label: PRINT-READY PROVISIONAL.** Digital work is complete; no part has been
printed. Physical gates wait for the owner.

## Gates

| Gate | Requirement | Status | Evidence |
|---|---|---|---|
| G1 | Analytical feasibility; real candidate ray tests | **passed (digital)** | [OPTICS.md](OPTICS.md), [CANDIDATES.md](CANDIDATES.md), RESULTS §1–4 |
| G2 | Printable coupon + preliminary optical validation | **digital part passed**; physical coupon **pending — owner** | [COUPON.md](COUPON.md), `calibration/slim/`, RESULTS §6, §9 |
| G3 | Full CAD, connected geometry, measured two-view readability | **passed (digital)** | [VALIDATION.md](VALIDATION.md), RESULTS §7–8 |
| G4 | Print release: verified files, slicer where available | **passed with a generic slicer profile**; printer-specific check **pending** (printer unknown) | [PRINT_GUIDE.md](PRINT_GUIDE.md), `output/slim/manifest.json`, RESULTS §9 |
| G5 | Physical print, owner-confirmed optics and structure | **not started — owner** | [PHYSICAL_TEST.md](PHYSICAL_TEST.md) |
| Audit | Independent review | in progress | [FINAL_REPORT.md](FINAL_REPORT.md) §8 |

## Stages

| Stage | Deliverables | State |
|---|---|---|
| 01 Optics and type | OPTICS.md, target masks, convention tests, budgets, 8-font comparison | done |
| 02 Candidates | 5 mechanisms + relief-only as CadQuery solids, ray metrics, renders | done |
| 03 Optimisation and coupon | objective + deterministic search, depth / width / elevation studies, coupon C1 (STEP, STL, drawing, rays, renders, slicer) | done (digital) |
| 04 Full CAD | CadQuery BRep, per-boolean checks, connectivity, sections, stability, printability, bed fit | done |
| 05 Verification | ray casting on the exported STL (255 eye points), heat maps, CSV/JSON, path-traced stills and turntable, OCR check | done |
| 06 Release | STEP + STL, manifest with hashes, print package, PRINT_GUIDE, slicer check | done (generic profile) |
| 07 Physical test | protocol written | **waiting for the owner** |
| 08 Audit | independent agent review, fixes, FINAL_REPORT | in progress |

## Open items (owner)

1. Print `output/slim/stl/coupon_C1_print.stl` and report as described in
   PHYSICAL_TEST.md §1 (photos at 0° and 45°, ladder results, sizes).
2. Tell me the printer model / usable bed and the black PLA or PLA+ used, if
   convenient. The part needs 203.2 × 47 mm of bed plus margin; it does not fit
   a 180 × 180 mm bed.
3. Say what the real desk and wall behind the nameplate look like (light, dark,
   cluttered). The letters show exactly that.
4. Confirm that **overall length** 203.2 mm with a **letter span** of 196.0 mm
   is what is wanted (the alternative, 203.2 mm of letters, needs a longer part).
5. Confirm the usual viewing height. The design eye is 15° above the plate
   (about 180 mm above it at 700 mm); a lower position favours `el_nom = 10`.

## Open items (design, none blocking the coupon)

- Printer-specific slicing (real profile, real bed) — after item 2.
- Blade thickness (1.0 / 0.9 mm) and the smallest reliable wall are assumptions
  until the coupon ladder has been printed.
- No lighting other than one ordinary room set-up was simulated.

## Revision log

| Revision | Date | What | Result |
|---|---|---|---|
| (pre-release build) | 2026-11-27/28 | first complete build, plate 12.0 mm, foot 14 mm | discarded: depth study with the final rules showed 10–11 mm better (DECISIONS D-17) |
| **JV-S1** | 2026-11-28 | plate 10.4 mm, foot 15.6 mm, overall 203.2 × 26.0 × 47.0 mm; layout re-optimised | released as PRINT-READY PROVISIONAL |
| coupon **C1** | 2026-11-28 | 62 × 26 × 47 mm, letters R / A, slot and blade ladder; same rules as JV-S1 | released; not printed |

## What would change the status

- Coupon printed and both letters read → proceed to the nameplate.
- Nameplate printed, both words read from their zones, stands, openings clear →
  **PHYSICALLY VERIFIED** (owner's statement and photos recorded in
  PHYSICAL_TEST.md §4).
- Any failure → the table in PHYSICAL_TEST.md §2 says which parameter changes;
  CAD, metrics and a new coupon follow under a new revision ID.
