# JARED / VOGLER — dual-view anamorphic nameplate

Build a single static, physical, desktop nameplate that reads **JARED** from the front and **VOGLER** from the right, approximately 90 degrees apart. In between, it should look like an intriguing three-dimensional typographic sculpture. Five letters in JARED; six in VOGLER. No mirrors, electronics, lenticular sheets, printed labels, separate signs, software product, or moving parts. The same shared three-dimensional letter geometry must generate both readings.

Use Python and CadQuery as the authoritative solid-modeling workflow. Print in ordinary PLA or PLA+ using a conventional FDM printer; default to a 0.4 mm nozzle. Retain the prior 8-inch envelope as a conservative project constraint: maximum 203.2 mm per axis, target 195 mm or less including base and print margins, and verify actual printer bed and Z. Prefer a compact, stable, one-piece nameplate; modular construction is a fallback only if necessary for manufacturing and must look integrated.

## Agent execution

Start with [START_AGENT.txt](prompt_series/START_AGENT.txt), then read [00_MASTER.md](prompt_series/00_MASTER.md) and execute 01–07 in sequence. The agent is expected to implement, run, render, test and revise actual CAD, not just explain how to do it.

| Stage | Objective |
|---|---|
| 01 | Typography and viewing geometry |
| 02 | Exact shared-volume construction and candidate optimization |
| 03 | Structural connectivity, printability and base |
| 04 | Optical verification and visual refinement |
| 05 | PLA production package |
| 06 | Physical validation and targeted iteration |
| 07 | Independent review and final handoff |

Final outputs: editable CadQuery source, STEP and STL, validated orthographic and perspective renders, angle-sweep visualization, comparison against reference masks, geometry/connectivity checks, print instructions, and a physical test plan. Clearly distinguish simulated from physically verified results. A visual mockup alone is not a finished CAD model.

No user-specific data beyond the requested names is needed. Do not add personal information or branding.
