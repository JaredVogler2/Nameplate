#!/usr/bin/env python3
"""Stage 03 - coupon evidence: ray results on its exported mesh, renders, dimensioned drawing.

Run after  python scripts/build_release.py --coupon
Writes output/slim/metrics/coupon_<rev>.json, calibration/slim/*.png
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import PathPatch, Polygon as MplPoly, Rectangle
from matplotlib.path import Path as MPath
from PIL import Image
from shapely.geometry import Polygon
from shapely.ops import unary_union

from nameplate_slim import render as R
from nameplate_slim import verify
from nameplate_slim.camera import Camera
from nameplate_slim.config import RELEASE
from nameplate_slim.coupon import ROW1, ROW2, build_coupon
from nameplate_slim.design import DEG
from nameplate_slim.optics import Eye
from nameplate_slim.typography import iter_polygons

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "slim"
CAL = ROOT / "calibration" / "slim"
from nameplate_slim.config import COUPON_REVISION  # noqa: E402

NAME = f"coupon_{COUPON_REVISION}"
CAM = dict(width=900, height=720, mm_per_px=0.1)
EDGE = 1.0  # mm: scored area = front face minus this margin at the ends and the top (edge chamfers are 0.8 mm)


def main():
    CAL.mkdir(parents=True, exist_ok=True)
    design, info = build_coupon(RELEASE)
    p = design.params
    mesh = verify.load_mesh(str(OUT / "stl" / f"{NAME}_design.stl"))
    el = p.el_nom
    rep = {"name": NAME, "design_eye": {"distance_mm": 700.0, "elevation_deg": el}, "views": [], "ladder": {}}
    # letters: the reference for each view is its letter PLUS the ladder slots meant for that view,
    # scored over the whole flat front face (only the chamfered edge strip is left out)
    from shapely.ops import unary_union

    from nameplate_slim.fins import fins_shape

    # row 4 is a print test aimed at no viewer: its cells (plus 1 mm) are left out of the scored area
    row4_zone = unary_union(info["ladder"]["row4"]).buffer(1.0)
    refs = {
        "front": (design.layout.front.shape, info["ladder_front"], design.fins_front, design.layout.side.shape, "R"),
        "side": (design.layout.side.shape, info["ladder_side"], design.fins_side, design.layout.front.shape, "A"),
    }
    for word, az0 in (("front", 0.0), ("side", 45.0)):
        letter, ladder, fins, other, ch = refs[word]
        full = unary_union([letter, *ladder])
        stencil = unary_union([letter.difference(fins_shape(fins)) if fins else letter, *ladder])
        for d_az in (-10.0, -5.0, 0.0, 5.0, 10.0):
            for dist in (450.0, 700.0, 1000.0):
                cam = Camera.looking_at(Eye((az0 + d_az) * DEG, el * DEG, dist), p.ref, **CAM)
                seen = verify.seen_from_mesh(mesh, cam, 2)
                # the flat front face inside its 0.8 mm edge chamfers (from 45 deg the chamfered far end
                # shows a sliver of background that is silhouette, not an opening)
                face = verify.plane_rect(cam, -p.length / 2 + EDGE, p.length / 2 - EDGE, 0.0, p.height - EDGE)
                face = face * (1.0 - np.clip(verify.project_shape(cam, row4_zone), 0.0, 1.0))
                c = verify.soft_confusion(seen * face, verify.project_shape(cam, full))
                cs = verify.soft_confusion(seen * face, verify.project_shape(cam, stencil))
                lt = verify.project_shape(cam, letter)
                oo = verify.project_shape(cam, other.difference(full))
                rep["views"].append({
                    "word": word, "letter": ch, "az": az0 + d_az, "dist": dist,
                    "precision": c["precision"], "recall": c["recall"], "iou": c["iou"], "iou_stencil": cs["iou"],
                    "letter_recall": float(np.minimum(seen, lt).sum() / max(lt.sum(), 1e-9)),
                    "other_word_leak": float((np.minimum(seen, oo) * face).sum() / max((oo * face).sum(), 1e-9)),
                })
    # ladder: clear fraction of every slot from the front and from 45 deg (rays through the exported mesh)
    lad = info["ladder"]
    leans = sorted(info["row4_overhang"]["lean_deg"])
    for name, cells, expect in (("row1_front_slots", lad["row1"], "front"), ("row3_front_bar_cells", lad["row3"], "front"),
                                ("row2_side_slots", lad["row2"], "side"), ("row4_overhang_slots", lad["row4"], "neither (print test)")):
        rows = []
        for i, cell in enumerate(cells):
            vals = {}
            for view, az in (("front", 0.0), ("side", 45.0)):
                cam = Camera.looking_at(Eye(az * DEG, el * DEG, 700.0), p.ref, **CAM)
                seen = verify.seen_from_mesh(mesh, cam, 2)
                m = verify.project_shape(cam, cell)
                vals[view] = float((seen * m).sum() / max(m.sum(), 1e-9))
            b = cell.bounds
            row = {"x0": b[0], "width_on_plate_mm": b[2] - b[0], "clear_from_front": vals["front"], "clear_from_45deg": vals["side"],
                   "expected_open_from": expect}
            tool = [t for t in design.tools if t.glyph.startswith("ladder") and Polygon(t.front).buffer(1e-6).contains(cell.centroid)]
            if tool:
                back = Polygon(tool[0].section(p.depth))
                row["width_at_back_face_mm"] = float(back.bounds[2] - back.bounds[0])
                row["x0_at_back_face_mm"] = float(back.bounds[0])
            if name == "row4_overhang_slots":
                row["lean_from_build_direction_deg"] = leans[i]
            rows.append(row)
        rep["ladder"][name] = rows
    # walls between the row-1 slots, front and back face
    t1 = sorted([t for t in design.tools if t.glyph == "ladder1"], key=lambda t: t.front[:, 0].min())
    rep["ladder"]["row1_walls"] = [{"front_mm": float(b.front[:, 0].min() - a.front[:, 0].max()),
                                    "back_mm": float(b.section(p.depth)[:, 0].min() - a.section(p.depth)[:, 0].max())} for a, b in zip(t1[:-1], t1[1:])]
    rep["row4_layout"] = info["row4_layout"]
    # exact overhang profile of the coupon in its print orientation, next to the nameplate's
    import trimesh

    from nameplate_slim.structure import overhang_profile

    rep["overhang_profile_print"] = overhang_profile(trimesh.load(OUT / "stl" / f"{NAME}_print.stl", force="mesh"))
    # pictures: binary ray-cast views and path-traced renders
    ply = R.to_ply(OUT / "stl" / f"{NAME}_design.stl", OUT / "cache" / f"{NAME}.ply")
    for tag, az in (("front_0deg", 0.0), ("right_45deg", 45.0), ("between_22deg", 22.5)):
        img = R.render(ply, R.Shot(az=az, el=el, dist=700.0, fov=9.0, width=900, height=720, spp=192, look_at=(0.0, 0.0, 22.0)))
        R.save_png(CAL / f"{NAME}_render_{tag}.png", R.tonemap(img))
        cam = Camera.looking_at(Eye(az * DEG, el * DEG, 700.0), p.ref, **CAM)
        seen = verify.seen_from_mesh(mesh, cam, 2)
        Image.fromarray((22 + 210 * seen).astype(np.uint8)).save(CAL / f"{NAME}_raycast_{tag}.png")
    drawing(design, info, CAL / f"{NAME}_drawing.png")
    (OUT / "metrics" / f"{NAME}.json").write_text(json.dumps(rep, indent=1, default=float))
    for v in rep["views"]:
        if v["dist"] == 700.0:
            print(f"{v['letter']} az {v['az']:5.1f}: P {v['precision']:.3f} R {v['recall']:.3f} IoU {v['iou']:.3f} stencil IoU {v['iou_stencil']:.3f} other leak {v['other_word_leak']:.3f}")
    for k, rows in rep["ladder"].items():
        if k == "row1_walls":
            print(k, [(round(r["front_mm"], 2), round(r["back_mm"], 2)) for r in rows])
            continue
        print(k, [(round(r["width_on_plate_mm"], 2), round(r.get("width_at_back_face_mm", float("nan")), 2), round(r["clear_from_front"], 2), round(r["clear_from_45deg"], 2)) for r in rows])
    print("overhang profile (mm2 leaning more than):", {k: round(v, 1) for k, v in rep["overhang_profile_print"]["area_mm2_leaning_more_than"].items()})


def _patch(ax, shape, **kw):
    for poly in iter_polygons(shape):
        verts, codes = [], []
        for ring in [poly.exterior, *poly.interiors]:
            c = np.asarray(ring.coords)
            verts += list(map(tuple, c)); codes += [MPath.MOVETO] + [MPath.LINETO] * (len(c) - 2) + [MPath.CLOSEPOLY]
        ax.add_patch(PathPatch(MPath(verts, codes), **kw))


def _dim(ax, x0, x1, y, text, above=True, fs=7):
    ax.annotate("", xy=(x0, y), xytext=(x1, y), arrowprops=dict(arrowstyle="<->", lw=0.7, color="k"))
    ax.text(0.5 * (x0 + x1), y + (0.6 if above else -0.6), text, ha="center", va="bottom" if above else "top", fontsize=fs)


def _vdim(ax, x, y0, y1, text, fs=7):
    ax.annotate("", xy=(x, y0), xytext=(x, y1), arrowprops=dict(arrowstyle="<->", lw=0.7, color="k"))
    ax.text(x + 0.6, 0.5 * (y0 + y1), text, ha="left", va="center", fontsize=fs, rotation=90)


def drawing(design, info, path):
    p = design.params
    fig, axes = plt.subplots(1, 2, figsize=(15, 8.2), gridspec_kw={"width_ratios": [2.3, 1]})
    ax = axes[0]
    ax.add_patch(Rectangle((-p.length / 2, 0), p.length, p.height, fc="#d9d9d9", ec="k", lw=1.0))
    ax.add_patch(Rectangle((-p.length / 2, 0), p.length, p.foot_h_back, fc="#bdbdbd", ec="k", lw=0.6))
    from shapely.ops import unary_union

    front_open = unary_union([__import__("shapely").geometry.Polygon(t.front) for t in design.tools if t.family == "front"])
    side_open = unary_union([__import__("shapely").geometry.Polygon(t.front) for t in design.tools if t.family == "side"])
    row4_open = unary_union([__import__("shapely").geometry.Polygon(t.front) for t in design.tools if t.glyph == "ladder4"])
    side_open = side_open.difference(row4_open)
    _patch(ax, side_open, fc="#b9b3ff", ec="#5b50d6", lw=0.5, alpha=0.9)
    _patch(ax, front_open, fc="#ffffff", ec="#1b7f72", lw=0.6, alpha=0.95)
    _patch(ax, row4_open, fc="#f6c79e", ec="#c0611a", lw=0.6, alpha=0.95)
    ax.text(-13.5, p.z_base + p.cap_front + 1.4, "front view: R", color="#1b7f72", fontsize=8, ha="center")
    ax.text(-4.0, p.z_base - 2.0, "45 deg view: A (violet openings are the oblique cuts as they appear on the front face)", color="#5b50d6", fontsize=7, ha="center")
    _dim(ax, -p.length / 2, p.length / 2, p.height + 3.2, f"{p.length:.1f}")
    _vdim(ax, p.length / 2 + 2.0, 0, p.height, f"{p.height:.1f}")
    _vdim(ax, -p.length / 2 - 4.5, p.z_base, p.z_base + p.cap_front, f"cap {p.cap_front:.0f}")
    _vdim(ax, -p.length / 2 - 8.0, 0, p.z_base, f"{p.z_base:.0f}")
    # ladder labels (to the right of the part, so that nothing covers the cuts)
    xr = p.length / 2 + 4.5
    x = info["row1_x"]
    for xi, w in zip(x, ROW1["slots"]):
        ax.text(xi + w / 2, info["rows_z"]["row1"][1] + 0.5, f"{w:g}", fontsize=6, ha="center")
    ax.text(xr, sum(info["rows_z"]["row1"]) / 2, "row 1: straight slots 1/1.5/2/3/3\nwalls 2.0/1.6/1.2/0.8", fontsize=6, ha="left", va="center")
    for xi, w in zip(info["row2_x"], ROW2["slots_as_seen"]):
        ax.text(xi + w * info["stretch_at_oblique_row"] / 2, info["rows_z"]["row2"][1] + 0.5, f"{w:g}*", fontsize=6, ha="center", color="#5b50d6")
    ax.text(xr, sum(info["rows_z"]["row2"]) / 2, "row 2: oblique slots 1/1.5/2.5*\nwalls 1.2/0.8* (* as seen at 45 deg)", fontsize=6, ha="left", va="center", color="#5b50d6")
    for xi, a in zip(info["row4_x"], sorted(info["row4_overhang"]["lean_deg"])):
        ax.text(xi + info["row4_overhang"]["slot_width"] / 2, info["rows_z"]["row4"][1] + 0.4, f"{a:g}\u00b0", fontsize=6, ha="center", color="#c0611a")
    ax.text(xr, sum(info["rows_z"]["row4"]) / 2, "row 4: print test, walls leaning\n50/55/60 deg in the print", fontsize=6, ha="left", va="center", color="#c0611a")
    ax.text(xr, sum(info["rows_z"]["row3"]) / 2, "row 3: 3 mm cells,\nblades 0.8/1.0/1.2", fontsize=6, ha="left", va="center")
    ax.set_xlim(-p.length / 2 - 12, p.length / 2 + 30); ax.set_ylim(-4, p.height + 7); ax.set_aspect("equal"); ax.axis("off")
    ax.set_title(f"Coupon {COUPON_REVISION} - front face (mm).  White: straight cuts (front view).  Violet: oblique cuts (+45 deg view).  "
                 "Orange: print test.", fontsize=9)
    # side profile
    ax = axes[1]
    prof = [(-p.foot_depth, 0), (p.depth, 0), (p.depth, p.height), (0, p.height), (0, p.foot_h_back), (-p.foot_depth, p.foot_h_front)]
    ax.add_patch(MplPoly(prof, closed=True, fc="#d9d9d9", ec="k", lw=1.0))
    _dim(ax, 0, p.depth, p.height + 2.5, f"plate {p.depth:g}")
    _dim(ax, -p.foot_depth, p.depth, -3.0, f"overall depth {p.depth + p.foot_depth:g}", above=False)
    _dim(ax, -p.foot_depth, 0, p.foot_h_back + 2.0, f"foot {p.foot_depth:g}")
    _vdim(ax, p.depth + 2.0, 0, p.height, f"{p.height:g}")
    ax.text(-p.foot_depth - 1.0, p.foot_h_front / 2, f"{p.foot_h_front:g}", fontsize=7, ha="right", va="center")
    ax.text(-0.8, p.foot_h_back + 0.3, f"{p.foot_h_back:g}", fontsize=7, ha="right", va="bottom")
    ax.annotate("viewer", xy=(-p.foot_depth - 2, 30), xytext=(-p.foot_depth - 22, 36), arrowprops=dict(arrowstyle="->"), fontsize=8)
    ax.annotate("BED (print with this back face down)", xy=(p.depth, 20), xytext=(p.depth + 5, 12), arrowprops=dict(arrowstyle="->"), fontsize=7, rotation=90)
    ax.set_xlim(-p.foot_depth - 26, p.depth + 14); ax.set_ylim(-8, p.height + 8); ax.set_aspect("equal"); ax.axis("off")
    ax.set_title("side profile (same as the nameplate)", fontsize=9)
    fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)


if __name__ == "__main__":
    main()
