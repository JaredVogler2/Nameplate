"""Full-scale optical / print-quality coupon (Stage 03), revision C2.

Same depth, height, foot, fonts, blade and relief rules, eye distance and
print orientation as the nameplate -- nothing is scaled.  62 mm wide:

  letter block  front view reads "R" (stem, bowl with a tied counter, diagonal
                leg, bars with blades); the +45 deg view reads "A" (two
                diagonals, tied counter, crossbar).  The two cuts cross, so all
                four visibility cases occur (front only / side only / both /
                neither), and the R's blades bridge over the A's channels in
                the print, as the nameplate's blades do over JARED's.
  ladder block  every rung is PRISMATIC (no eye-box relief), so a width
                measured on the print can be compared with one number:
                row 1  straight slots 1.0 / 1.5 / 2.0 / 3.0 / 3.0 mm with walls
                       of 2.0 / 1.6 / 1.2 / 0.8 mm between them   (front view)
                row 2  oblique slots 1.0 / 1.5 / 2.5 mm as seen, walls 1.2 /
                       0.8 mm as seen                              (45 deg view)
                row 3  a straight bar of four 3.0 mm cells split by blades of
                       0.8 / 1.0 / 1.2 mm (the nameplate uses 1.0 and 0.9 mm;
                       1.2 mm is the fall-back)                    (front view)
                row 4  print test only: three slots leaning 50 / 55 / 60 deg
                       from the build direction, like the steepest walls of the
                       nameplate's oblique channels; not aimed at any viewer.

Revision C1 (never printed) gave the ladder the same eye-box relief as the
letters, so its slots were wider at the back than at the front; it had no
2.0 mm wall, its blade row was 0.6 / 0.8 mm and it had no overhang rung.
"""
from __future__ import annotations

import numpy as np
from shapely.geometry import Polygon, box

from .design import Design, DesignParams, build_design, build_tools
from .tools import ToolPiece

WIDTH = 62.0
ROW1_X0 = 10.0  # straight rows may start close to the letters (straight channels do not travel in x)
ROW2_X0 = 16.5  # oblique row: far enough right that its back exits stay clear of the A
ROW1_Z = (33.0, 41.0)
ROW2_Z = (21.5, 29.5)
ROW3_Z = (10.0, 15.0)
ROW1 = {"slots": (1.0, 1.5, 2.0, 3.0, 3.0), "walls": (2.0, 1.6, 1.2, 0.8)}
ROW2 = {"slots_as_seen": (1.0, 1.5, 2.5), "walls_as_seen": (1.2, 0.8)}
ROW3 = {"cells": (3.0, 3.0, 3.0, 3.0), "blades": (0.8, 1.0, 1.2)}
ROW4 = {"lean_deg": (50.0, 55.0, 60.0), "slot_width": 2.5, "slot_height": 3.0}
MIN_CLEARANCE = 1.0  # mm, wall left between a row-4 slot and any other cut, at every depth (as thick as a blade)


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


def lean_piece(cell: Polygon, lean_deg: float, depth: float, index: int, descent: float = 0.0,
               label: str = "ladder4") -> ToolPiece:
    """A parallel channel through the plate (print test).

    It moves towards -X by depth * tan(lean) and down by depth * descent across
    the plate, so in the print (back face on the bed) its -X wall leans
    ``lean_deg`` from the build direction, like the oblique word channels.
    """
    front = np.asarray(cell.exterior.coords)[:-1]
    if not Polygon(front).exterior.is_ccw:
        front = front[::-1]
    far = 1.0e7  # a virtual eye this far away makes the channel parallel
    xc, zc = cell.centroid.x, cell.centroid.y
    eye = np.array([xc + far * np.tan(np.radians(lean_deg)), -far, zc + far * descent])
    return ToolPiece(family="side", glyph=label, glyph_index=400 + index, cell=400 + index, front=front,
                     shift=np.zeros_like(front), eye=eye, depth=depth, kind=np.full(len(front), 2, dtype=int))


def _clearance(a: ToolPiece, b: ToolPiece, depth: float, n: int = 14) -> float:
    d = np.inf
    for y in np.linspace(0.0, depth, n):
        d = min(d, a.polygon(y).distance(b.polygon(y)))
    return float(d)


def place_overhang_rung(others: list, p: DesignParams, eye_side: np.ndarray) -> tuple[list, list, dict]:
    """Positions for the row-4 slots.

    Searched over the horizontal position, the spacing, the height of the band
    between rows 3 and 2, and the descent through the plate (that of the oblique
    or of the straight channels): the slots must stay MIN_CLEARANCE from every
    other cut and from each other at every depth and keep inside the frame
    margins front and back; among the valid layouts the one with the largest
    clearance is taken.  The steepest slot goes furthest right (its exit
    travels furthest left)."""
    w = ROW4["slot_width"]
    leans = sorted(ROW4["lean_deg"])
    x_max_front = p.length / 2 - p.side_margin
    x_min_back = -p.length / 2 + p.back_margin
    z_lo, z_hi = ROW3_Z[1], ROW2_Z[0]
    h = ROW4["slot_height"]
    descents = {"oblique channels": float((eye_side[2] - 0.5 * (z_lo + z_hi)) / (-eye_side[1])), "straight channels": float(np.tan(np.radians(p.el_nom)))}
    best = None
    for dname, g in descents.items():
        for z0 in np.arange(z_lo + 0.6, z_hi - 0.6 - h + 1e-9, 0.2):
            for x_last in np.arange(x_max_front - w, x_max_front - w - 4.01, -0.5):
                for gap in np.arange(1.5, 8.01, 0.5):
                    xs = [x_last - (len(leans) - 1 - i) * (w + gap) for i in range(len(leans))]
                    pieces = [lean_piece(box(x, z0, x + w, z0 + h), a, p.depth, i, g) for i, (x, a) in enumerate(zip(xs, leans))]
                    if min(pc.section(p.depth)[:, 0].min() for pc in pieces) < x_min_back:
                        continue
                    c_self = min(_clearance(a, b, p.depth) for i, a in enumerate(pieces) for b in pieces[i + 1:])
                    if c_self < MIN_CLEARANCE:
                        continue
                    c = min(c_self, min(_clearance(pc, o, p.depth) for pc in pieces for o in others))
                    if c >= MIN_CLEARANCE and (best is None or c > best[0]):
                        best = (c, pieces, xs, {"descent_per_mm": g, "descent_like": dname, "z": [float(z0), float(z0 + h)],
                                                "min_clearance_mm": float(c)})
    if best is None:
        raise RuntimeError("no position for the overhang rung keeps the required clearance")
    return best[1], best[2], best[3]


def build_coupon(base: DesignParams) -> tuple[Design, dict]:
    p = coupon_params(base)
    d = build_design(p, with_tools=False)
    # as-seen -> plate stretch at the oblique row
    k = float(d.layout.omap.stretch(np.array([ROW2_X0 + 5.0]))[0])
    row1 = _row(ROW1_X0, ROW1_Z, ROW1["slots"], ROW1["walls"])
    row2 = _row(ROW2_X0, ROW2_Z, [w * k for w in ROW2["slots_as_seen"]], [w * k for w in ROW2["walls_as_seen"]])
    row3 = _row(ROW1_X0, ROW3_Z, ROW3["cells"], ROW3["blades"])
    extra_front = [("ladder1", 100 + i, c) for i, c in enumerate(row1)] + [("ladder3", 300 + i, c) for i, c in enumerate(row3)]
    extra_side = [("ladder2", 200 + i, c) for i, c in enumerate(row2)]
    tools = build_tools(d, extra_front, extra_side)
    for t in tools:  # the ladder is prismatic: nominal sight-line cut only, no eye-box relief
        if t.glyph.startswith("ladder"):
            t.shift = np.zeros_like(t.shift)
    row4_pieces, row4_x, row4_info = place_overhang_rung(tools, p, d.families[1].eye_pos())
    d.tools = tools + row4_pieces
    z4 = tuple(row4_info["z"])
    d.label = "coupon C2"
    info = {
        "width": WIDTH, "stretch_at_oblique_row": k,
        "row1_front_slots_mm": ROW1, "row2_side_slots_as_seen_mm": ROW2, "row3_front_blades_mm": ROW3, "row4_overhang": ROW4,
        "row1_x": [c.bounds[0] for c in row1], "row2_x": [c.bounds[0] for c in row2], "row3_x": [c.bounds[0] for c in row3],
        "row4_x": row4_x, "row4_layout": row4_info,
        "rows_z": {"row1": ROW1_Z, "row2": ROW2_Z, "row3": ROW3_Z, "row4": z4},
        "ladder": {"row1": row1, "row2": row2, "row3": row3, "row4": [box(x, z4[0], x + ROW4["slot_width"], z4[1]) for x in row4_x]},
        "ladder_front": row1 + row3, "ladder_side": row2,
    }
    return d, info
