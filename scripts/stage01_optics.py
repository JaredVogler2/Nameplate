#!/usr/bin/env python3
"""Stage 01 - optical feasibility numbers and figures.

Everything written here is computed, nothing is asserted:
  * parallax walk between the two sight lines along the plate (perspective);
  * exact dual-mask intersection ("visual hull") conflict rate versus depth,
    for bright-letter and dark-letter polarity, orthographic and at 700 mm;
  * closed-form channel acceptance versus the simulated acceptance;
  * usable as-seen width for the oblique word versus depth;
  * comparison of candidate open fonts under identical optical rules.

Outputs: output/slim/metrics/stage01_*.json and docs/slim/figures/stage01_*.png
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from nameplate_slim.design import DEG, DesignParams, build_design, side_span_limits
from nameplate_slim.evaluate import evaluate
from nameplate_slim.metrics import plate_roi
from nameplate_slim.optics import channel_transmission, eye_position
from nameplate_slim.raster import fill_polygons
from nameplate_slim.stack import Stack, build_stack, plate_grid
from nameplate_slim.typography import CANDIDATE_FONTS, FontSpec, iter_polygons, stroke_stats

ROOT = Path(__file__).resolve().parents[1]
MET = ROOT / "output" / "slim" / "metrics"
FIG = ROOT / "docs" / "slim" / "figures"
NOMINAL = [(0.0, 0.0, 700.0, 1.0)]  # (d_az, d_el from the design elevation, distance, weight)


def archivo(wght, wdth):
    return FontSpec(f"Archivo {wght:.0f}/{wdth:.0f}", "assets/fonts/Archivo-VF.ttf", (("wght", float(wght)), ("wdth", float(wdth))))


from nameplate_slim.config import RELEASE  # noqa: E402

PLAIN = dict(fins=False, box_az_front=(0.0, 0.0), box_az_side=(0.0, 0.0), box_el=(RELEASE.el_nom, RELEASE.el_nom), guard=(), foot_depth=0.0,
             font_front=RELEASE.font_front, font_side=RELEASE.font_side, side_fill=RELEASE.side_fill,
             side_shift_x=RELEASE.side_shift_x, kern_front=RELEASE.kern_front, kern_side=RELEASE.kern_side)


# --------------------------------------------------------------------------
def hull_vs_depth():
    """Plain two-direction cut (no blades, no relief): conflict rate against depth."""
    rows = []
    for ortho in (False, True):
        for depth in (4.0, 6.0, 8.0, 10.0, 12.0, 16.0, 20.0, 24.0, 28.0, 32.0, 38.1):
            p = DesignParams(depth=depth, ortho=ortho, **PLAIN)
            ev = evaluate(p, samples=NOMINAL, model="swept", prune=False)
            r = {x["word"]: x for x in ev.rows}
            lim = side_span_limits(p)
            # dark-letter polarity: material may only sit where BOTH words are ink
            d = ev.design
            grid = plate_grid(d.body, px=0.1)
            st = build_stack(d.body, d.families, grid, dy=0.5)
            roi = plate_roi(grid, p.length, p.height)
            solid = np.zeros_like(st.solid)
            for k, y in enumerate(st.ys):
                if 0 <= y <= depth:
                    solid[k] = d.families[0].nominal(grid, float(y)) & d.families[1].nominal(grid, float(y))
            st2 = Stack(grid, st.ys, solid, d.body)
            from scipy import ndimage

            _, n_dark_parts = ndimage.label(solid[::2, ::4, ::4])  # separate lumps of the dark-letter solid
            dark = {}
            for word, fam in (("front", d.families[0]), ("side", d.families[1])):
                seen_bright = st2.view(fam.eye_pos())
                ink = fill_polygons(grid, fam.letters) > 0
                dark[word] = float(np.count_nonzero(~seen_bright & ink & roi) / np.count_nonzero(ink & roi))
            rows.append({
                "depth": depth, "ortho": ortho,
                "front_false_bright": r["front"]["fp_frac"], "side_false_bright": r["side"]["fp_frac"],
                "front_precision": r["front"]["precision"], "side_precision": r["side"]["precision"],
                "side_width_available_as_seen": lim["s_avail"],
                "dark_polarity_front_ink_realised": dark["front"], "dark_polarity_side_ink_realised": dark["side"],
                "dark_polarity_separate_lumps": int(n_dark_parts),
            })
            print(rows[-1], flush=True)
    return rows


def release_widths() -> dict:
    """Typical opening widths of the release layout (mm): thin strokes and the widest clear cell allowed between blades."""
    p = RELEASE
    d = build_design(p, with_tools=False)
    gap_front, gap_side_seen = p.gap_limits()
    return {
        "front_stem": stroke_stats(d.layout.front.shape)["h_run_p10"],
        "front_cell": gap_front,
        "side_stem_plate": stroke_stats(d.layout.side.shape)["h_run_p10"],
        "side_stem_seen": stroke_stats(d.layout.side_seen.shape)["h_run_p10"],
        "side_cell_plate": gap_side_seen * np.sqrt(2.0),  # at the plate centre, where the sight line is at 45 deg
        "side_cell_seen": gap_side_seen,
    }


def acceptance():
    """Closed form T = 1 - depth*|dtan|/w for typical cells versus view azimuth."""
    p = RELEASE
    w = release_widths()
    az = np.linspace(-45, 75, 241)
    t = np.tan(az * DEG)
    out = {"az_deg": az.tolist(), "depth_mm": p.depth, "widths_mm": w, "curves": {}, "half_clear_deg": {}, "fully_blocked_deg": {}}
    for name, (width, axis) in {
        f"front stem {w['front_stem']:.1f} mm": (w["front_stem"], 0.0),
        f"front cell {w['front_cell']:.1f} mm (widest between blades)": (w["front_cell"], 0.0),
        f"side stem {w['side_stem_plate']:.1f} mm on plate ({w['side_stem_seen']:.1f} as seen)": (w["side_stem_plate"], 1.0),
        f"side cell {w['side_cell_plate']:.1f} mm on plate ({w['side_cell_seen']:.1f} as seen, widest)": (w["side_cell_plate"], 1.0),
    }.items():
        out["curves"][name] = [channel_transmission(width, p.depth, float(v), axis) for v in t]
        out["half_clear_deg"][name] = [float(np.degrees(np.arctan(axis - 0.5 * width / p.depth))), float(np.degrees(np.arctan(axis + 0.5 * width / p.depth)))]
        out["fully_blocked_deg"][name] = [float(np.degrees(np.arctan(axis - width / p.depth))), float(np.degrees(np.arctan(axis + width / p.depth)))]
    return out


def font_table():
    """Same optical rules for every face; widths fitted the same way."""
    faces = {
        "Archivo 700/92 + 600/75 (selected)": (archivo(700, 92), archivo(600, 75)),
        "Archivo 700/100 + 600/80": (archivo(700, 100), archivo(600, 80)),
        "Inter Bold + Inter Bold": (CANDIDATE_FONTS["Inter Bold"], CANDIDATE_FONTS["Inter Bold"]),
        "Barlow Bold + Barlow SemiCondensed Bold": (CANDIDATE_FONTS["Barlow Bold"], CANDIDATE_FONTS["Barlow SemiCondensed Bold"]),
        "Montserrat 700 + Montserrat 700": (CANDIDATE_FONTS["Montserrat 700"], CANDIDATE_FONTS["Montserrat 700"]),
        "Saira 700/100 + Saira 700/100": (CANDIDATE_FONTS["Saira 700/100"], CANDIDATE_FONTS["Saira 700/100"]),
        "Mona Sans 700/100 + Mona Sans 700/100": (CANDIDATE_FONTS["Mona Sans 700/100"], CANDIDATE_FONTS["Mona Sans 700/100"]),
        "Liberation Sans Bold + same": (CANDIDATE_FONTS["Liberation Sans Bold"], CANDIDATE_FONTS["Liberation Sans Bold"]),
    }
    rows = []
    for name, (ff, fs) in faces.items():
        if not ff.resolved().exists() or not fs.resolved().exists():
            rows.append({"fonts": name, "skipped": "font file not present (run scripts/fetch_fonts.py)"})
            continue
        # identical rules for every face; the side word is tried at 5 positions and the best is kept
        best = None
        for shift in (-6.0, -4.5, -3.0, -1.5, 0.0):
            p = RELEASE.with_(font_front=ff, font_side=fs, side_shift_x=shift, kern_front=None, kern_side=None, foot_depth=0.0)
            try:
                e = evaluate(p)
            except Exception as exc:  # noqa: BLE001
                continue
            key = e.summary["loss"] + 0.5 * e.summary["loose_mm3"] / 100.0
            if best is None or key < best[0]:
                best = (key, e, shift)
        if best is None:
            rows.append({"fonts": name, "error": "no valid layout"})
            continue
        ev, shift = best[1], best[2]
        p = ev.design.params
        d = ev.design
        sf, ss = stroke_stats(d.layout.front.shape), stroke_stats(d.layout.side_seen.shape)
        j = [g for g in d.layout.side_seen.glyphs if g.char == "J"][0]
        n = ev.summary["nominal"]
        rows.append({
            "fonts": name, "license_front": ff.license, "license_side": fs.license,
            "front_natural_width": d.layout.front.notes.get("natural_width"),
            "side_natural_width": d.layout.side_seen.notes.get("natural_width"),
            "side_width_target": d.layout.side_seen.width,
            "front_stem_mm": sf["h_run_p10"], "side_stem_mm_as_seen": ss["h_run_p10"],
            "front_longest_bar_mm": sf["h_run_max"], "side_longest_bar_mm_as_seen": ss["h_run_max"],
            "J_descends_below_baseline_mm": float(d.params.z_base + 0.5 * (d.params.cap_front - d.params.cap_side) - j.shape.bounds[1]),
            "blades_front": len(d.fins_front), "blades_side": len(d.fins_side),
            "nominal_front": n["front"], "nominal_side": n["side"],
            "loss": ev.summary["loss"], "loose_mm3": ev.summary["loose_mm3"], "best_side_shift": shift,
        })
        print(rows[-1]["fonts"], "blades", rows[-1]["blades_front"], rows[-1]["blades_side"], "loss", round(rows[-1]["loss"], 3), flush=True)
    return rows


def collimated_vs_aimed():
    """Channels aimed at the 700 mm design eye versus collimated (parallel) channels.

    Both designs follow identical rules; each is scored against its own target
    from the real eye at 700 mm and from an eye at infinity (orthographic).
    """
    rows = []
    samples = [(0.0, 0.0, 700.0, 1.0), (0.0, 0.0, np.inf, 1.0)]
    for name, p in (("aimed at the eye at 700 mm (selected)", RELEASE), ("collimated (parallel channels)", RELEASE.with_(ortho=True))):
        ev = evaluate(p, samples=samples)
        rec = {"channels": name, "blades": [len(ev.design.fins_front), len(ev.design.fins_side)], "loose_mm3": ev.summary["loose_mm3"]}
        for r in ev.rows:
            eye = "eye_700mm" if np.isfinite(r["dist"]) else "eye_at_infinity"
            rec[f"{r['word']}_{eye}"] = {k: r[k] for k in ("precision", "recall", "iou")}
        rows.append(rec)
        print(rec, flush=True)
    return rows


# --------------------------------------------------------------------------
def fig_top_view(path: Path):
    """Top view (X-Y) of the ray logic: one slice through the plate."""
    p = RELEASE
    D = p.depth
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.2))
    ax = axes[0]
    ax.add_patch(plt.Rectangle((-48, 0), 96, D, fc="#1b1b1b", ec="k"))
    ax.axhspan(D + 6, D + 9, color="#e8e8e8")
    ax.text(0, D + 7.5, "ordinary light surroundings (wall / desk)", ha="center", va="center", fontsize=8)
    walk = 1.0
    wd = release_widths()
    wf, ws = wd["front_stem"], wd["side_stem_plate"]
    # front-only straight slot
    def slot(x0, w, axis_tan, color):
        xs = [x0, x0 + w, x0 + w - axis_tan * D, x0 - axis_tan * D]
        ax.add_patch(plt.Polygon(list(zip(xs, [0, 0, D, D])), fc="#f2f2f2", ec=color, lw=1.2))
    slot(-36, wf, 0.0, "#2a9d8f")
    slot(-8, ws, walk, "#6c63ff")
    slot(22, wf, 0.0, "#2a9d8f"); slot(22 + 0.0, ws, walk, "#6c63ff")
    for x in (-33, 25):
        ax.annotate("", xy=(x, D + 5), xytext=(x, -9), arrowprops=dict(arrowstyle="->", color="#2a9d8f", lw=1.6))
    for x in (-4.5, 26):
        ax.annotate("", xy=(x - (D + 5) * walk, D + 5), xytext=(x + 9 * walk, -9), arrowprops=dict(arrowstyle="->", color="#6c63ff", lw=1.6))
    # blocked rays
    ax.annotate("", xy=(-33 - 3.5, 3.5), xytext=(-33 + 7.5, -7.5), arrowprops=dict(arrowstyle="-|>", color="#6c63ff", lw=1.2, ls="--"))
    ax.annotate("", xy=(-2.0, 6.0), xytext=(-2.0, -9), arrowprops=dict(arrowstyle="-|>", color="#2a9d8f", lw=1.2, ls="--"))
    ax.text(-33, -11.5, "front only", ha="center", fontsize=8); ax.text(-3, -11.5, "side only", ha="center", fontsize=8)
    ax.text(28, -11.5, "both", ha="center", fontsize=8); ax.text(8, 6, "neither\n(solid)", ha="center", va="center", color="w", fontsize=8)
    ax.text(-47, D / 2, f"depth {D:g} mm", color="w", fontsize=8, va="center")
    ax.set_xlim(-50, 50); ax.set_ylim(-14, D + 10); ax.set_aspect("equal"); ax.axis("off")
    ax.set_title("One horizontal slice: the same black material gives all four visibility cases", fontsize=9)

    ax = axes[1]
    az = np.linspace(-40, 70, 221)
    acc = acceptance()
    for name, vals in acc["curves"].items():
        ax.plot(acc["az_deg"], vals, label=name, lw=1.5, ls="-" if "front" in name else "--")
    ax.axvline(0, color="#2a9d8f", lw=0.8); ax.axvline(45, color="#6c63ff", lw=0.8)
    ax.set_xlabel("viewer azimuth (deg)"); ax.set_ylabel("clear fraction of the opening")
    ax.set_title(f"Straight-walled opening, depth {D:g} mm:  T = 1 - depth*|tan(az) - tan(axis)| / width", fontsize=9)
    ax.legend(fontsize=7, loc="upper right"); ax.set_ylim(0, 1.05); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)


def fig_hull(rows, path: Path):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4))
    for ortho, ls in ((False, "-"), (True, "--")):
        r = [x for x in rows if x["ortho"] == ortho]
        d = [x["depth"] for x in r]
        lab = "orthographic" if ortho else "eye at 700 mm"
        axes[0].plot(d, [100 * x["front_false_bright"] for x in r], "o" + ls, color="#2a9d8f", label=f"VOGLER view, {lab}")
        axes[0].plot(d, [100 * x["side_false_bright"] for x in r], "s" + ls, color="#6c63ff", label=f"JARED view, {lab}")
        axes[1].plot(d, [100 * x["dark_polarity_front_ink_realised"] for x in r], "o" + ls, color="#2a9d8f", label=f"VOGLER, {lab}")
        axes[1].plot(d, [100 * x["dark_polarity_side_ink_realised"] for x in r], "s" + ls, color="#6c63ff", label=f"JARED, {lab}")
    r = [x for x in rows if not x["ortho"]]
    axes[2].plot([x["depth"] for x in r], [x["side_width_available_as_seen"] for x in r], "k-o")
    axes[0].set_title("Bright letters cut through a solid slab (no blades):\nfalse-bright area as % of letter area", fontsize=9)
    axes[1].set_title("Dark letters on open background (classic intersection solid):\n% of each word's ink that can exist", fontsize=9)
    axes[2].set_title("As-seen width left for JARED inside the frame (mm)", fontsize=9)
    for ax in axes:
        ax.set_xlabel("plate depth (mm)"); ax.grid(alpha=0.3)
    axes[0].legend(fontsize=7); axes[1].legend(fontsize=7)
    for ax in axes[:2]:
        ax.axvspan(24, 30, color="#ffd166", alpha=0.25); ax.axvline(38.1, color="r", lw=0.8)
    fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)


def fig_masks(path: Path):
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path as MPath

    p = RELEASE.with_(foot_depth=0.0)
    d = build_design(p, with_tools=False)

    def draw(ax, shape, fins, color="w"):
        for poly in iter_polygons(shape):
            verts, codes = [], []
            for ring in [poly.exterior, *poly.interiors]:
                c = np.asarray(ring.coords)
                verts += list(map(tuple, c)); codes += [MPath.MOVETO] + [MPath.LINETO] * (len(c) - 2) + [MPath.CLOSEPOLY]
            ax.add_patch(PathPatch(MPath(verts, codes), fc=color, ec="none"))
        for f in fins:
            b = f.shape.bounds
            ax.add_patch(plt.Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fc="#111", ec="none"))

    fig, axes = plt.subplots(3, 1, figsize=(12, 8.2))
    draw(axes[0], d.layout.front.shape, d.fins_front)
    axes[0].set_title("VOGLER target on the front face (plate x, mm); dark hair lines = blades", fontsize=9)
    draw(axes[1], d.layout.side_seen.shape, d.fins_side_seen)
    axes[1].set_title("JARED target AS SEEN from +45 deg (as-seen s, mm)", fontsize=9)
    draw(axes[2], d.layout.side.shape, d.fins_side, color="#c9c5ff")
    draw(axes[2], d.layout.front.shape, [], color="#ffffff55")
    es = eye_position(p.eye_side(), p.ref)
    sb = d.layout.side.bounds
    k_near, k_far = (float(np.hypot(es[0] - x, es[1]) / -es[1]) for x in (sb[2], sb[0]))
    axes[2].set_title(f"JARED laid on the front face by x(s) (anamorphic stretch 1/cos(phi) = {k_near:.2f} ... {k_far:.2f}), VOGLER ghosted", fontsize=9)
    for ax, xr in zip(axes, ((-102, 102), (-5, 140), (-102, 102))):
        ax.set_xlim(*xr); ax.set_ylim(p.z_base - 4, p.z_base + p.cap_front + 4); ax.set_aspect("equal"); ax.set_facecolor("#1b1b1b")
    fig.tight_layout(); fig.savefig(path, dpi=120); plt.close(fig)


def main():
    MET.mkdir(parents=True, exist_ok=True); FIG.mkdir(parents=True, exist_ok=True)
    p = RELEASE
    par = p.parallax(9)
    budget = {
        "parallax_walk_per_mm_depth": {"x_mm": par["x"].tolist(), "tan_front": par["tan_front"].tolist(),
                                       "tan_side": par["tan_side"].tolist(), "walk": par["walk"].tolist()},
        "walk_min": par["walk_min"], "walk_max": par["walk_max"],
        "as_seen_walk_min": par["seen_walk_min"], "as_seen_walk_max": par["seen_walk_max"],
        "eye_front_mm": eye_position(p.eye_front(), p.ref).tolist(), "eye_side_mm": eye_position(p.eye_side(), p.ref).tolist(),
        "edge_ray_azimuth_front_deg": [float(np.degrees(np.arctan(v))) for v in (par["tan_front"][0], par["tan_front"][-1])],
        "edge_ray_azimuth_side_deg": [float(np.degrees(np.arctan(v))) for v in (par["tan_side"][0], par["tan_side"][-1])],
    }
    (MET / "stage01_budget.json").write_text(json.dumps(budget, indent=1))
    rows = hull_vs_depth()
    (MET / "stage01_hull_vs_depth.json").write_text(json.dumps(rows, indent=1))
    (MET / "stage01_acceptance.json").write_text(json.dumps(acceptance(), indent=1))
    (MET / "stage01_collimated.json").write_text(json.dumps(collimated_vs_aimed(), indent=1, default=float))
    fonts = font_table()
    (MET / "stage01_fonts.json").write_text(json.dumps(fonts, indent=1, default=float))
    fig_top_view(FIG / "stage01_top_view_and_acceptance.png")
    fig_hull(rows, FIG / "stage01_hull_vs_depth.png")
    fig_masks(FIG / "stage01_target_masks.png")
    print("stage 01 outputs written")


if __name__ == "__main__":
    main()
