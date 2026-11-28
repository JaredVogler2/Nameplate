#!/usr/bin/env python3
"""Stage 06 - slice the print-orientation STL with PrusaSlicer and audit the toolpaths.

    python scripts/slice_check.py nameplate_JV-S1
    python scripts/slice_check.py coupon_C2

Uses a GENERIC 0.4 mm / 0.2 mm PLA profile (see slicing.GENERIC_PROFILE); the
times and grams reported are PrusaSlicer's own figures for that profile and
are NOT a prediction for the owner's printer.  G-code is kept out of the repo
on purpose: no printer-specific G-code is shipped.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from nameplate_slim import slicing

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "slim"


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "nameplate_JV-S1"
    stl = OUT / "stl" / f"{name}_print.stl"
    cache = OUT / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    rep = {"name": name, "slicer": slicing.slicer_version(), "profile": slicing.GENERIC_PROFILE}
    if slicing.slicer_path() is None:
        rep["status"] = "PrusaSlicer not available - slicer check NOT performed"
    else:
        prof = slicing.write_profile(cache / "generic_pla_0.4.ini")
        gcode = cache / f"{name}.gcode"
        run = slicing.slice_stl(stl, gcode, prof)
        rep["run"] = {k: run[k] for k in ("returncode", "command")}
        rep["slicer_messages"] = (run["stdout"] + run["stderr"]).strip()[-1500:]
        if run["returncode"] != 0 or not gcode.exists():
            rep["status"] = "slicing failed"
        else:
            rep["status"] = "sliced"
            from nameplate_slim.config import RELEASE

            d, foot = RELEASE.depth, RELEASE.foot_depth
            # layers checked (print frame, z = 0 on the bed): through the plate, its last two layers
            # (the front face is the top surface at z = plate depth), and two in the foot above it
            heights = [0.2, 1.0, 2.0, 4.0, 6.0, 8.0, d - 1.0, d - 0.2, d, d + 2.0, d + foot - 0.4]
            rep["audit"] = slicing.audit(stl, gcode, heights=heights, out_png=OUT / "renders" / "slicer" / f"{name}_toolpath_audit.png")
            _, info = slicing.parse_gcode(gcode)
            rep["audit"]["overhang_perimeter_mm"] = info["types"].get("Overhang perimeter", 0.0)
            rep["audit"]["external_perimeter_mm"] = info["types"].get("External perimeter", 0.0)
            # what the slicer's support generator would add if supports were left ON (they must be OFF)
            rep["support_whatif"] = slicing.support_whatif(stl, cache, plate_top_mm=d)
    (OUT / "metrics" / f"slicer_{name}.json").write_text(json.dumps(rep, indent=1, default=float))
    a = rep.get("audit", {})
    print(name, rep["status"], "| layers", a.get("layers"), "| footer", a.get("slicer_footer"),
          "| support used", a.get("support_material_used"), "| worst missing", a.get("worst_missing_mm2"), "mm2 | worst excess", a.get("worst_excess_mm2"), "mm2")
    for r in a.get("layer_heights_checked", []):
        print("   z=%5.2f model %7.1f laid %7.1f thin %6.1f missing %6.2f excess %6.2f mm2 outline covered %.3f" % (
            r["z_print_mm"], r["model_area_mm2"], r["laid_area_mm2"], r["thin_feature_area_mm2"], r["missing_mm2"], r["excess_mm2"], r["outline_covered_fraction"]))
    print("   extrusion by type (mm):", a.get("extrusion_length_by_type_mm"))
    for r in rep.get("support_whatif", {}).get("runs", []):
        print("   supports ON, threshold %s: %.2f cm3 (%.2f in the plate layers)" % (r["threshold_deg"], r.get("support_cm3", float("nan")), r.get("support_cm3_in_plate_layers", float("nan"))))


if __name__ == "__main__":
    main()
