#!/usr/bin/env python3
"""Build the release nameplate: CadQuery solid -> STEP + STL + build report.

    python scripts/build_release.py            # nameplate
    python scripts/build_release.py --coupon   # full-scale test coupon

Writes output/slim/step/*.step, output/slim/stl/*_print.stl (bed orientation),
output/slim/stl/*_design.stl and output/slim/metrics/build_*.json.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from nameplate_slim import export
from nameplate_slim.config import COUPON_REVISION, RELEASE, REVISION
from nameplate_slim.design import build_design

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "slim"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--coupon", action="store_true")
    ap.add_argument("--no-label", action="store_true")
    ap.add_argument("--out", type=Path, default=OUT, help="output root (default output/slim); a scratch folder is used to check reproducibility")
    a = ap.parse_args()
    out = a.out
    t0 = time.time()
    if a.coupon:
        from nameplate_slim.coupon import build_coupon

        design, info = build_coupon(RELEASE)
        name, label = f"coupon_{COUPON_REVISION}", COUPON_REVISION
    else:
        design, info = build_design(RELEASE), {}
        name, label = "nameplate_JV-S1", REVISION
    shape, report = export.build(design, label=None if a.no_label else label, verbose=True)
    files = export.export(shape, design, out / "step" / f"{name}.step", out / "stl" / f"{name}_print.stl",
                          out / "stl" / f"{name}_design.stl")
    report["files"] = files
    report["name"] = name
    report["pieces"] = len(design.tools)
    report["blades"] = {"front": len(design.fins_front), "side": len(design.fins_side)}
    report["total_seconds"] = round(time.time() - t0, 1)
    for k in ("ladder_front", "ladder_side", "ladder"):  # shapely geometry: the coupon report records the ladder
        info.pop(k, None)
    report["info"] = info
    (out / "metrics").mkdir(parents=True, exist_ok=True)
    (out / "metrics" / f"build_{name}.json").write_text(json.dumps(report, indent=1, default=float))
    bb = report["bbox"]
    print(f"{name}: valid={report['valid']} solids(before drop)={report['n_solids_before_drop']} loose={report['loose_solids_mm3']} "
          f"faces={report['n_faces']} size={bb['length']:.2f} x {bb['depth']:.2f} x {bb['height']:.2f} mm "
          f"volume={report['volume_mm3'] / 1000:.1f} cm3 watertight={files['stl_print']['watertight']} "
          f"tip fwd/back={report['tip_angle_forward_deg']:.1f}/{report['tip_angle_backward_deg']:.1f} deg ({report['total_seconds']} s)")


if __name__ == "__main__":
    main()
