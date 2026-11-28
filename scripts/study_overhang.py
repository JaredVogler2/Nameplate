#!/usr/bin/env python3
"""Stage-04 overhang fall-back study (cutter geometry + slice model).

The steepest overhangs of the print (back face on the bed) are the walls of
JARED's channels that lean further than the sight line because of the azimuth
relief for viewers BEYOND 45 deg.  This compares the release with variants that
give those viewers less relief (box_az_side upper limit 5 -> 2.5 -> 0 deg) or
the other side less (lower limit -5 -> 0), to put a number on the fall-back
offered in case the coupon's overhang rung shows drooping walls.

For each variant:
  * downward-facing cutter-wall area by lean from the build direction
    (estimate from the cutters: walls that end inside another opening are
    counted too, so it is an upper bound; the exact profile of the released
    part comes from its triangles, see structure_report.py)
  * voxel overhang volume beyond 50 / 55 deg (slice model)
  * the optimiser's objective and the nominal scores

Writes output/slim/metrics/study_overhang.json.  About 2 min; with --exact (run
afterwards) it also builds the (-5, 0) variant in CAD (about 6 min) and adds the
exact overhang profile of both from their triangles.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from nameplate_slim.config import RELEASE
from nameplate_slim.design import build_design
from nameplate_slim.evaluate import simulate
from nameplate_slim.optimize import score
from nameplate_slim.structure import print_report

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "slim" / "metrics" / "study_overhang.json"
VARIANTS = {
    "release (-5, +5)": (-5.0, 5.0),
    "(-5, +2.5)": (-5.0, 2.5),
    "(-5, 0)": (-5.0, 0.0),
    "(0, +5)": (0.0, 5.0),
}


def cutter_overhang(design) -> dict:
    """Downward-facing cutter-wall area (mm^2) in 5-degree lean bins, print frame (X = x, Y = z, Z = depth - y)."""
    D = design.params.depth
    hist: dict[int, float] = {}
    for t in design.tools:
        f, b = t.section(0.0), t.section(D)
        fc = f.mean(axis=0)
        n = len(f)
        for i in range(n):
            j = (i + 1) % n
            P = [np.array([f[i, 0], f[i, 1], D]), np.array([f[j, 0], f[j, 1], D]),
                 np.array([b[j, 0], b[j, 1], 0.0]), np.array([b[i, 0], b[i, 1], 0.0])]
            nrm = np.cross(P[1] - P[0], P[3] - P[0])
            area = float(np.linalg.norm(nrm))
            if area < 1e-9:
                continue
            nrm /= area
            mid = 0.5 * (P[0] + P[1])
            inward = np.array([fc[0] - mid[0], fc[1] - mid[1], 0.0])  # towards the channel axis
            part_n = nrm if np.dot(nrm, inward) > 0 else -nrm  # part surface normal points into the channel
            if part_n[2] < -1e-6:
                lean = float(np.degrees(np.arcsin(min(1.0, -part_n[2]))))
                k = int(lean // 5) * 5
                hist[k] = hist.get(k, 0.0) + area
    return {f"{k}-{k + 5}": v for k, v in sorted(hist.items())}


def exact_profiles(scratch: Path) -> dict:
    """Exact overhang profile from triangles: the released STL and a CAD build of the (-5, 0) variant."""
    import trimesh

    from nameplate_slim import export
    from nameplate_slim.structure import overhang_profile

    out = {"release (-5, +5)": overhang_profile(trimesh.load(ROOT / "output" / "slim" / "stl" / "nameplate_JV-S1_print.stl", force="mesh"))}
    d = build_design(RELEASE.with_(box_az_side=(-5.0, 0.0)))
    shape, rep = export.build(d, label=None)
    scratch.mkdir(parents=True, exist_ok=True)
    files = export.export(shape, d, scratch / "variant.step", scratch / "variant_print.stl", scratch / "variant_design.stl")
    out["(-5, 0)"] = overhang_profile(trimesh.load(scratch / "variant_print.stl", force="mesh"))
    out["(-5, 0)"]["build_check"] = {"valid": rep["valid"], "watertight": files["stl_print"]["watertight"], "model_disagreements": rep["model_agreement"]["disagreements"]}
    return out


def main():
    import sys

    if "--exact" in sys.argv:
        data = json.loads(OUT.read_text())
        rows = data if isinstance(data, list) else data["variants"]
        ex = exact_profiles(ROOT / "output" / "slim" / "cache" / "overhang_variant")
        OUT.write_text(json.dumps({"variants": rows, "exact_mesh_profile": ex}, indent=1, default=float))
        for k, v in ex.items():
            print(k, {t: round(a, 1) for t, a in v["area_mm2_leaning_more_than"].items()}, v.get("build_check", ""))
        return
    rows = []
    for label, box in VARIANTS.items():
        p = RELEASE.with_(box_az_side=box)
        d = build_design(p)
        st = simulate(d, px=0.1, dy=0.25)
        h = cutter_overhang(d)
        sc = score(p)
        rec = {
            "variant": label, "box_az_side_deg": list(box),
            "cutter_wall_area_mm2_by_lean_deg": h,
            "cutter_wall_area_mm2_leaning_more_than": {str(t): sum(v for k, v in h.items() if int(k.split("-")[0]) >= t) for t in (45, 50, 55, 60)},
            "voxel_overhang_mm3_beyond": {"50": print_report(st, "back_down", overhang_deg=50.0).overhang_volume,
                                          "55": print_report(st, "back_down", overhang_deg=55.0).overhang_volume},
            "objective": {k: sc[k] for k in ("J", "loss", "loss_front", "loss_side", "loose_mm3")},
            "nominal": sc["nominal"],
        }
        rows.append(rec)
        print(label, rec["cutter_wall_area_mm2_leaning_more_than"], {k: round(v, 1) for k, v in rec["voxel_overhang_mm3_beyond"].items()},
              {k: round(v, 4) for k, v in rec["objective"].items()}, flush=True)
    OUT.write_text(json.dumps({"variants": rows}, indent=1, default=float))


if __name__ == "__main__":
    main()
