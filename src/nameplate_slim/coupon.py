"""Full-scale optical / print-quality coupon (Stage 03).

Same depth, height, foot, fonts, blade and relief rules, eye distance and
print orientation as the nameplate -- nothing is scaled.  62 mm wide:

  letter block  front view reads "R" (stem, bowl with a tied counter, diagonal
                leg, bars with blades); the +45 deg view reads "A" (two
                diagonals, tied counter, crossbar).  The two cuts cross, so all
                four visibility cases occur (front only / side only / both /
                neither).
  ladder block  row 1  straight slots 1.0 / 1.5 / 2.0 / 3.0 mm with walls of
                       1.6 / 1.2 / 0.8 mm between them        (front view)
                row 2  oblique slots 1.0 / 1.5 / 2.5 mm as seen, walls 1.2 /
                       0.8 mm as seen                           (45 deg view)
                row 3  one straight bar split by 0.6 and 0.8 mm blades
                       (the nameplate itself uses 1.0 mm)      (front view)
"""
from __future__ import annotations


import numpy as np
from shapely.geometry import box

from .design import Design, DesignParams, build_design, build_tools

WIDTH = 62.0
LADDER_X0 = 16.5  # left edge of the ladder block on the front face
ROW1_Z = (33.0, 41.0)
ROW2_Z = (21.5, 29.5)
ROW3_Z = (10.0, 16.0)
ROW1 = {"slots": (1.0, 1.5, 2.0, 3.0), "walls": (1.6, 1.2, 0.8)}
ROW2 = {"slots_as_seen": (1.0, 1.5, 2.5), "walls_as_seen": (1.2, 0.8)}
ROW3 = {"slots": (3.0, 3.0, 3.0), "blades": (0.6, 0.8)}


def coupon_params(base: DesignParams) -> DesignParams:
    return base.with_(
        length=WIDTH, text_front="R", text_side="A",
        # positions chosen by a 5 x 4 grid search with the nameplate's own objective
        # (loose material under 1 mm3, clean nominal views; see coupon_report.py for the measured scores)
        front_shift_x=-13.5,  # the R sits left of centre
        side_right_x=7.0, side_shift_x=0.0, side_fill=1.0, side_width_s=None,
        kern_front=None, kern_side=None,
    )


def _row(x0: float, z: tuple[float, float], widths, gaps):
    cells, x = [], x0
    for i, w in enumerate(widths):
        cells.append(box(x, z[0], x + w, z[1]))
        x += w + (gaps[i] if i < len(gaps) else 0.0)
    return cells


def build_coupon(base: DesignParams) -> tuple[Design, dict]:
    p = coupon_params(base)
    d = build_design(p, with_tools=False)
    # as-seen -> plate stretch at the ladder position
    k = float(d.layout.omap.stretch(np.array([LADDER_X0 + 5.0]))[0])
    row1 = _row(LADDER_X0, ROW1_Z, ROW1["slots"], ROW1["walls"])
    row2 = _row(LADDER_X0, ROW2_Z, [w * k for w in ROW2["slots_as_seen"]], [w * k for w in ROW2["walls_as_seen"]])
    row3 = _row(LADDER_X0, ROW3_Z, ROW3["slots"], ROW3["blades"])
    extra_front = [("ladder1", 100 + i, c) for i, c in enumerate(row1)] + [("ladder3", 300 + i, c) for i, c in enumerate(row3)]
    extra_side = [("ladder2", 200 + i, c) for i, c in enumerate(row2)]
    d.tools = build_tools(d, extra_front, extra_side)
    d.label = "coupon C1"
    info = {
        "width": WIDTH, "stretch_at_ladder": k,
        "row1_front_slots_mm": ROW1, "row2_side_slots_as_seen_mm": ROW2, "row3_front_blades_mm": ROW3,
        "row1_x": [c.bounds[0] for c in row1], "row2_x": [c.bounds[0] for c in row2], "row3_x": [c.bounds[0] for c in row3],
        "rows_z": {"row1": ROW1_Z, "row2": ROW2_Z, "row3": ROW3_Z},
        "ladder_front": row1 + row3, "ladder_side": row2,
    }
    return d, info
