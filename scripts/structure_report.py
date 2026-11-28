#!/usr/bin/env python3
"""Stage 04 - structure, stability and printability evidence for the nameplate.

Reads the build report written by build_release.py (BRep numbers) and
re-slices the cutters (0.1 mm x 0.25 mm) for section areas, connectivity and
the layer-by-layer support check.

Writes output/slim/metrics/structure.json and docs/slim/figures/stage04_*.png
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh

from nameplate_slim.config import RELEASE
from nameplate_slim.design import build_design
from nameplate_slim.evaluate import simulate
from nameplate_slim.optimize import thin_volume
from nameplate_slim.structure import components, overhang_profile, print_report

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "slim"
FIG = ROOT / "docs" / "slim" / "figures"
NAME = "nameplate_JV-S1"
BEDS = {"180 x 180 (e.g. Prusa MINI)": (180, 180), "220 x 220 (e.g. Ender 3)": (220, 220), "235 x 235": (235, 235),
        "250 x 210 (e.g. Prusa MK3/MK4)": (250, 210), "256 x 256 (e.g. Bambu X1/P1)": (256, 256), "300 x 300": (300, 300)}


def bed_fit(length, width, bed, margin=5.0):
    bx, by = bed
    straight = (length + 2 * margin <= bx and width + 2 * margin <= by) or (length + 2 * margin <= by and width + 2 * margin <= bx)
    best = None
    for th in np.radians(np.arange(0.0, 90.01, 0.25)):
        w = length * np.cos(th) + width * np.sin(th)
        h = length * np.sin(th) + width * np.cos(th)
        m = min((bx - w) / 2, (by - h) / 2)
        if best is None or m > best[0]:
            best = (float(m), float(np.degrees(th)))
    return {"fits_axis_aligned_with_5mm_margin": bool(straight), "best_rotation_deg": best[1], "margin_at_best_rotation_mm": best[0],
            "fits_rotated_with_5mm_margin": bool(best[0] >= margin)}


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    p = RELEASE
    design = build_design(p)
    st = simulate(design, px=0.1, dy=0.25)
    g = st.grid
    build = json.loads((OUT / "metrics" / f"build_{NAME}.json").read_text())
    lab, main_label, frags = components(st, 0.0)
    lab4, _, frags4 = components(st, 0.4)
    # ---- section area along the length (plane x = const) -----------------
    ys = st.ys
    dy = np.gradient(ys)
    area_x = np.einsum("kzx,k->x", st.solid.astype(np.float32), dy.astype(np.float32)) * g.px
    x = g.x
    inside = (x > -p.length / 2 + 0.5) & (x < p.length / 2 - 0.5)
    i_min = int(np.argmin(np.where(inside, area_x, np.inf)))
    plate = (ys >= 0) & (ys <= p.depth)
    # ---- material depth map on the front plane ---------------------------
    depth_map = np.einsum("kzx,k->zx", st.solid[plate].astype(np.float32), dy[plate].astype(np.float32))
    # ---- printability ----------------------------------------------------
    pr = {o: print_report(st, o) for o in ("back_down", "front_down")}
    rep = {
        "brep": {k: build[k] for k in ("valid", "n_solids_before_drop", "loose_solids_mm3", "n_faces", "bbox", "volume_mm3",
                                       "centre_of_mass_mm", "support_polygon_y_mm", "tip_angle_forward_deg", "tip_angle_backward_deg", "mass_solid_g")},
        "mesh": {k: build["files"]["stl_print"][k] for k in ("triangles", "watertight", "winding_consistent", "bodies", "degenerate_triangles", "volume_mm3", "extents_mm")},
        "voxel_model": {
            "pitch_mm": [g.px, float(np.median(np.diff(ys[plate])))],
            "volume_mm3": st.volume(),
            "loose_fragments": [{"volume_mm3": f.volume, "bbox": f.bbox} for f in frags if f.volume > 0.05],
            "loose_fragments_if_necks_under_0.4mm_break": [{"volume_mm3": f.volume, "bbox": f.bbox} for f in frags4 if f.volume > 0.05],
            "thin_feature_volume_under_0.8mm_mm3": thin_volume(st),
        },
        "section_area_along_length_mm2": {"min": float(area_x[i_min]), "at_x_mm": float(x[i_min]),
                                          "mean": float(area_x[inside].mean()), "solid_bar_reference": p.depth * p.height + 0.5 * p.foot_depth * (p.foot_h_back + p.foot_h_front)},
        "continuous_members": {
            "top_rail_mm": [p.height - (p.z_base + p.cap_front), p.depth], "bottom_rail_front_mm": p.z_base,
            "foot_mm": [p.foot_depth, p.foot_h_front, p.foot_h_back], "end_posts_front_mm": p.side_margin,
            "least_solid_at_back_face_edges_mm": p.rail_back_min,
        },
        "designed_minimum_features_mm": {
            "front_blades": p.fin_t_front, "side_blades_normal_thickness": p.fin_t_side,
            "side_blades_in_print_layer": [round(p.fin_t_side / np.cos(np.arctan(v)), 2) for v in (p.parallax()["tan_side"].min(), p.parallax()["tan_side"].max())],
            "clearance_kept_from_other_word_sight_lines": p.t_clear, "wall_between_reliefs": p.t_wall,
        },
        "printability": {o: {"unsupported_island_volume_mm3": r.unsupported_volume, "n_unsupported_islands": len(r.unsupported_islands),
                             "largest_island_mm2": max([i[1] for i in r.unsupported_islands], default=0.0),
                             "overhang_volume_mm3": r.overhang_volume, "longest_bridge_mm": r.max_bridge,
                             "worst_bridges": [{"y": b[0], "x": b[1], "z": b[2], "span_mm": b[3]} for b in r.bridges[:5]]} for o, r in pr.items()},
        "print_orientation": "flat on the back face (design -Y is up); footprint %.1f x %.1f mm, height %.1f mm" % (p.length, p.height, p.depth + p.foot_depth),
        # exact, from the exported triangles: downward-facing area by lean from the build direction
        "overhang_profile": {
            "back face down (release)": overhang_profile(trimesh.load(OUT / "stl" / f"{NAME}_print.stl", force="mesh")),
            "upright, as it stands": overhang_profile(trimesh.load(OUT / "stl" / f"{NAME}_design.stl", force="mesh"), up=(0.0, 0.0, 1.0)),
            "front face down": "not possible: the foot stands 15.6 mm proud of the front face",
        },
        "bed_fit": {k: bed_fit(p.length, p.height, v) for k, v in BEDS.items()},
        "overhang_angles_deg": {
            "side_channel_walls_from_vertical_in_print": [float(np.degrees(np.arctan(v))) for v in (p.parallax()["tan_side"].min(), p.parallax()["tan_side"].max())],
            "front_channel_walls": [float(np.degrees(np.arctan(abs(v)))) for v in (p.parallax()["tan_front"].min(), p.parallax()["tan_front"].max())],
        },
    }
    (OUT / "metrics" / "structure.json").write_text(json.dumps(rep, indent=1, default=float))

    # ---- figures ----------------------------------------------------------
    fig, axes = plt.subplots(2, 1, figsize=(14, 6.5), gridspec_kw={"height_ratios": [1, 1.25]})
    axes[0].plot(x[inside], area_x[inside], color="k", lw=0.9)
    axes[0].axhline(rep["section_area_along_length_mm2"]["solid_bar_reference"], color="gray", ls="--", lw=0.7)
    axes[0].scatter([x[i_min]], [area_x[i_min]], color="r", zorder=3)
    axes[0].set_ylabel("solid area in the plane x = const (mm^2)"); axes[0].set_xlim(-102, 102); axes[0].set_ylim(0, None); axes[0].grid(alpha=0.3)
    axes[0].set_title(f"Section area along the length: minimum {area_x[i_min]:.0f} mm^2 at x = {x[i_min]:.1f} mm (dashed: uncut body)", fontsize=9)
    im = axes[1].imshow(depth_map, origin="lower", extent=g.extent, cmap="magma", vmin=0, vmax=p.depth, aspect="equal")
    axes[1].set_xlim(-102, 102); axes[1].set_ylim(0, p.height); axes[1].set_xlabel("x (mm)"); axes[1].set_ylabel("z (mm)")
    axes[1].set_title(f"Depth of solid material behind each point of the front face (mm of the {p.depth:g} mm plate)", fontsize=9)
    fig.colorbar(im, ax=axes[1], fraction=0.02, pad=0.01)
    fig.tight_layout(); fig.savefig(FIG / "stage04_sections.png", dpi=120); plt.close(fig)

    # horizontal (top-view) cross-sections of the real cutters at three heights
    zs = (p.z_base + 4.0, p.z_base + 0.5 * p.cap_front, p.z_base + p.cap_front - 3.0)
    fig, axes = plt.subplots(len(zs), 1, figsize=(14, 5.4))
    k_plate = np.flatnonzero(plate)
    for ax, z in zip(axes, zs):
        r = int((z - g.z0) / g.px)
        sl = st.solid[k_plate][:, r, :]
        ax.imshow(sl, origin="lower", extent=(g.x0, g.x0 + g.nx * g.px, 0, p.depth), cmap="gray_r", vmin=0, vmax=1, aspect="equal")
        ax.set_xlim(-102, 102); ax.set_ylabel("y (mm)"); ax.set_title(f"top view of the plate at z = {z:.1f} mm  (front face at y = 0, viewer below)", fontsize=8)
    axes[-1].set_xlabel("x (mm)")
    fig.tight_layout(); fig.savefig(FIG / "stage04_top_view_slices.png", dpi=130); plt.close(fig)

    # vertical cross-sections (y-z) at a few x positions
    xs = (-83.9, -49.0, 0.0, 51.0, 84.0)
    fig, axes = plt.subplots(1, len(xs), figsize=(14, 4.2))
    for ax, xv in zip(axes, xs):
        c = int((xv - g.x0) / g.px)
        sl = st.solid[:, :, c].T  # (z, k)
        ax.pcolormesh(ys, g.z, sl, cmap="gray_r", vmin=0, vmax=1, shading="nearest")
        ax.set_aspect("equal"); ax.set_xlim(-p.foot_depth - 1, p.depth + 1); ax.set_ylim(0, p.height + 1)
        ax.set_title(f"x = {xv:.0f} mm", fontsize=8); ax.set_xlabel("y (mm)")
    axes[0].set_ylabel("z (mm)")
    fig.suptitle("Vertical cross-sections (viewer on the left): floors fall and ceilings rise towards the back - the elevation relief", fontsize=9)
    fig.tight_layout(); fig.savefig(FIG / "stage04_vertical_sections.png", dpi=130); plt.close(fig)

    b = rep["brep"]
    print(f"BRep valid {b['valid']}, loose solids dropped {b['loose_solids_mm3']}, volume {b['volume_mm3'] / 1000:.1f} cm3, CoM {np.round(b['centre_of_mass_mm'], 2).tolist()}, "
          f"tip fwd/back {b['tip_angle_forward_deg']:.1f}/{b['tip_angle_backward_deg']:.1f} deg")
    print("section area min", rep["section_area_along_length_mm2"], "| voxel loose", rep["voxel_model"]["loose_fragments"])
    for o, r in rep["printability"].items():
        print(o, {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items() if k != "worst_bridges"})
    for o, r in rep["overhang_profile"].items():
        print("overhang", o, r if isinstance(r, str) else {k: round(v, 1) for k, v in r["area_mm2_leaning_more_than"].items()})
    for k, v in rep["bed_fit"].items():
        print("bed", k, v)


if __name__ == "__main__":
    main()
