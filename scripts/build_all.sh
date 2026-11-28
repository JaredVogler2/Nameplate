#!/bin/sh
# Reproduce every released artefact from source.  Run from the repository root
# inside the project's virtual environment (see README: "Reproduce").
# Total time on 4 cores: roughly 2 h (the path-traced renders take about half).
#
# The layout stored in src/nameplate_slim/config.py (RELEASE) is the result of
#     python scripts/optimize_layout.py        # 5 min, deterministic
# Re-run it only to re-derive those numbers; it does not edit config.py.
set -e
python -m pytest -q tests/test_optics.py tests/test_stack.py tests/test_tools.py   # conventions, closed forms, cutter rules
python scripts/build_release.py                       # nameplate: STEP + STL + build report
python scripts/build_release.py --coupon              # coupon:    STEP + STL + build report
python -m pytest -q tests/test_release.py             # checks on the exported files
python scripts/verify_release.py                      # ray verification on the exported mesh
python scripts/coupon_report.py                       # coupon rays, renders, drawing
python scripts/slice_check.py nameplate_JV-S1         # PrusaSlicer + toolpath audit (skipped with a note if not installed)
python scripts/slice_check.py coupon_C2
python scripts/structure_report.py                    # connectivity, sections, stability, printability
python scripts/fetch_fonts.py || true                 # comparison fonts for the Stage-01 table (needs network; optional)
python scripts/stage01_optics.py                      # feasibility numbers and figures
python scripts/stage02_candidates.py                  # candidate mechanisms: CAD, rays, renders
python scripts/study_global.py                        # depth x letter widths, design elevation, trade-off figure
python scripts/study_tolerance.py                     # viewer position, wall error, thicker blades
python scripts/study_overhang.py                      # overhang fall-back: less azimuth relief for JARED
python scripts/study_overhang.py --exact              # ... and its exact overhang profile from a CAD build of the variant
python scripts/render_release.py stills               # path-traced stills
python scripts/render_contrast.py                     # letter / face luminance in the background renders
python scripts/material_study.py                      # the same views in black PLA / black PETG / white PLA+ (owner's spools)
python scripts/render_release.py turntable            # GIF + MP4
python scripts/ocr_check.py                           # machine reading of the renders (skipped with a note if no tesseract)
python scripts/make_manifest.py                       # hashes, dimensions, quantities, print package
python scripts/make_docs.py                           # docs/slim/RESULTS.md from the metric files
