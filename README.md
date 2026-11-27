# JARED / VOGLER — slim monochrome anamorphic desk nameplate

## Current design (supersedes original deep-volume concept)
Build one premium static desk nameplate, approximately 8 inches long, using **only black PLA or black PLA+**. It reads **VOGLER** straight ahead and **JARED** from roughly 45 degrees to the right. The nameplate must be shallow, not a square block. Target depth 24–30 mm, stretch maximum 38.1 mm; target height 38–50 mm. Nominal overall length 203.2 mm (8 inches), with VOGLER spanning nearly the full usable length. Prefer one piece and no hardware, paint, second filament, labels, electronics or special lighting. Use geometric apertures, directional channels, occlusion, and natural background contrast.

This is a challenging inverse visibility design. The prior colored facet animation is aesthetic inspiration only; it does not establish monochrome feasibility. Do not simply recolor the two-tone model black. Build and test a real geometric solution with both names recognizable from their intended views. Light/neutral background contrast is allowed; no custom light source or hidden backdrop is required or supplied. Black-on-black environments will naturally reduce contrast.

## Agent start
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
