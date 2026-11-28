#!/usr/bin/env python3
"""Stage-03 tolerance study (slice-stack model).

How do the scores move when the viewer is not at the design eye and when the
printed walls are not where the CAD puts them?  Two designs are compared under
identical conditions:

  release      the released plate depth with its optimised layout
  12 mm plate  the same rules at 12 mm (the depth of the discarded first
               build), layout without per-letter kerning, best side-word
               position of the grid study

Also two variants of the release with thicker blades (1.2 and 1.6 mm), scored
at the same eye points without perturbation, to show what the brief's minimum
feature sizes would cost.

For each of the first two: openings grown by +0.1 / +0.2 mm (walls recede: under-extrusion) and
shrunk by 0.1 mm (over-extrusion); and every solid feature narrower than 0.5 or
0.7 mm removed from each print layer (knife edges where channels cross, which a
0.4 mm nozzle cannot print).  Scored at the design eye, at +/-5 and +/-10 deg
azimuth, +/-8 deg elevation and at 450 / 1000 / 1200 mm.

Writes output/slim/metrics/study_tolerance.json.  Deterministic, about 2 min.
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from scipy import ndimage

from nameplate_slim.config import RELEASE
from nameplate_slim.design import DEG, build_design
from nameplate_slim.evaluate import simulate, targets
from nameplate_slim.metrics import confusion, plate_roi
from nameplate_slim.optics import Eye, eye_position
from nameplate_slim.stack import Stack
from nameplate_slim.structure import prune_loose

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "slim" / "metrics" / "study_tolerance.json"
SAMPLES = [(a, e, 700.0) for a in (-10.0, -5.0, 0.0, 5.0, 10.0) for e in (-8.0, 0.0, 8.0)] + [(0.0, 0.0, 450.0), (0.0, 0.0, 1000.0), (0.0, 0.0, 1200.0)]
GROW = (0.0, 0.1, 0.2, -0.1)  # mm by which every opening grows (negative: shrinks)
SLIVER = (0.5, 0.7)  # mm: solid narrower than this is removed from every print layer (it would not print)


def study(label: str, p, perturb: bool = True) -> dict:
    d = build_design(p)
    st0 = simulate(d, px=0.1, dy=0.5)
    st0, _ = prune_loose(st0, 0.4)
    grid = st0.grid
    roi = plate_roi(grid, p.length, p.height, z_lo=p.foot_h_back)
    tg = targets(d, grid)
    se = ndimage.generate_binary_structure(2, 1)
    rows = []
    cases = [("grow", g) for g in GROW] + [("sliver", t) for t in SLIVER] if perturb else [("grow", 0.0)]
    for kind, val in cases:
        solid = st0.solid.copy()
        removed = 0.0
        for i, y in enumerate(st0.ys):
            if not (0.0 <= y <= p.depth):
                continue
            if kind == "grow" and val:
                k = int(round(abs(val) / grid.px))
                op = ndimage.binary_erosion if val > 0 else ndimage.binary_dilation
                solid[i] = op(solid[i], se, iterations=k).astype(solid.dtype)
            elif kind == "sliver":
                # each slice is one print layer (the part prints lying on its back); a disc of the given
                # diameter removes every solid feature narrower than it - and rounds sharp corners
                k = int(round(val / grid.px)) | 1
                ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
                opened = cv2.morphologyEx(solid[i].astype(np.uint8), cv2.MORPH_OPEN, ker)
                removed += float(np.count_nonzero(solid[i] & ~opened.astype(bool)))
                solid[i] = opened.astype(solid.dtype)
        st = Stack(grid, st0.ys, solid, st0.body)
        grow = val if kind == "grow" else 0.0
        rec = {"openings_grown_mm": grow, "slivers_removed_under_mm": val if kind == "sliver" else None}
        if kind == "sliver":
            dy = float(np.median(np.diff(st0.ys)))
            rec["removed_volume_mm3"] = removed * grid.px * grid.px * dy
        for word, eye0 in (("front", p.eye_front()), ("side", p.eye_side())):
            r = {}
            for daz, d_el, dist in SAMPLES:
                eye = Eye(eye0.az + daz * DEG, (p.el_nom + d_el) * DEG, dist)
                c = confusion(st.view(eye_position(eye, p.ref)), tg[word], roi)
                r[(daz, d_el, dist)] = (c["precision"], c["recall"])
            nom = r[(0.0, 0.0, 700.0)]
            rec[word] = {
                "nominal_precision": nom[0], "nominal_recall": nom[1],
                "recall_az_5": float(np.mean([r[(a, 0.0, 700.0)][1] for a in (-5.0, 5.0)])),
                "recall_az_10": float(np.mean([r[(a, 0.0, 700.0)][1] for a in (-10.0, 10.0)])),
                "recall_el_8": float(np.mean([r[(0.0, e, 700.0)][1] for e in (-8.0, 8.0)])),
                "recall_450mm": r[(0.0, 0.0, 450.0)][1], "recall_1200mm": r[(0.0, 0.0, 1200.0)][1],
                "mean_recall": float(np.mean([v[1] for v in r.values()])),
                "mean_precision": float(np.mean([v[0] for v in r.values()])),
                "min_precision": float(min(v[0] for v in r.values())),
            }
        rows.append(rec)
        print(label, kind, val, {w: {k: round(v, 3) for k, v in rec[w].items()} for w in ("front", "side")}, rec.get("removed_volume_mm3"), flush=True)
    from nameplate_slim.optimize import score

    sc = score(p)  # the optimiser's objective for this design (17 eye points per word, loose / thin / support penalties)
    return {"design": label, "depth_mm": p.depth, "blade_thickness_mm": [p.fin_t_front, p.fin_t_side],
            "blades": [len(d.fins_front), len(d.fins_side)], "eye_points_per_word": len(SAMPLES), "cases": rows,
            "objective": {k: sc[k] for k in ("J", "loss", "loss_front", "loss_side", "loose_mm3", "volume_cm3")}}


def main():
    out = [
        study("release", RELEASE),
        study("12 mm plate", RELEASE.with_(depth=12.0, kern_front=None, kern_side=None, side_shift_x=-3.0)),
        # thicker blades (the brief asks for >= 1.2 mm local detail where feasible, ~1.6-2.0 mm structure)
        study("blades 1.2 mm", RELEASE.with_(fin_t_front=1.2, fin_t_side=1.2), perturb=False),
        study("blades 1.6 mm", RELEASE.with_(fin_t_front=1.6, fin_t_side=1.6), perturb=False),
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
