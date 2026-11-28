#!/usr/bin/env python3
"""Stage 02 - build, measure and render every candidate mechanism.

For each candidate: slice-stack ray metrics over an azimuth sweep, a real
CadQuery solid (full length, same body), an STL, and path-traced renders of
that STL with ONE black material against the same neutral surroundings.

Outputs
  output/slim/metrics/stage02_candidates.json
  output/slim/stl/candidates/<name>.stl
  output/slim/renders/stage02/<name>_az<angle>.png
  docs/slim/figures/stage02_comparison.png, stage02_acceptance.png
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import cadquery as cq
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from nameplate_slim import cad, candidates
from nameplate_slim import render as R
from nameplate_slim.config import RELEASE
from nameplate_slim.design import DEG
from nameplate_slim.evaluate import evaluate, targets
from nameplate_slim.metrics import confusion, plate_roi
from nameplate_slim.optics import Eye, eye_position
from nameplate_slim.raster import fill_polygons
from nameplate_slim.structure import print_report
from nameplate_slim.typography import iter_polygons

ROOT = Path(__file__).resolve().parents[1]
MET = ROOT / "output" / "slim" / "metrics"
STL = ROOT / "output" / "slim" / "stl" / "candidates"
REN = ROOT / "output" / "slim" / "renders" / "stage02"
FIG = ROOT / "docs" / "slim" / "figures"
AZ = np.arange(-20.0, 66.0, 2.5)
NOTES = {
    "A_two_mask": "lightest and airy, but ghost openings appear wherever a front hole lines up with the wrong back hole",
    "B_interleaved": "regular grille texture, no ghosts; letters are built from sparse stripes and lose two thirds of their light",
    "C0_plain": "cleanest idea, but every letter counter is a floating island and long bars are see-through from both views",
    "C0_plain_28": "depth alone blocks most leaks at the exact eye point, but the block is heavy, counters still float and the view zone is narrow",
    "C_hull": "bold stencil letters with hair-line blades; solid monolithic look, both words clean at their eye points",
    "D_relief": "pure black-on-black relief: elegant object, but no directional selectivity and almost no luminance contrast",
}


def sweep(design, ev):
    """Recall / precision of both words against view azimuth (design elevation, 700 mm)."""
    p = design.params
    st = ev.stack
    grid = st.grid
    roi = plate_roi(grid, p.length, p.height)
    tg = targets(design, grid)
    out = {"az": AZ.tolist(), "front_recall": [], "front_precision": [], "side_recall": [], "side_precision": []}
    for az in AZ:
        seen = st.view(eye_position(Eye(az * DEG, p.el_nom * DEG, p.view_dist), p.ref))
        for w in ("front", "side"):
            c = confusion(seen, tg[w], roi)
            out[w + "_recall"].append(c["recall"]); out[w + "_precision"].append(c["precision"])
    return out


def sampled_reference_scores(design, ev) -> dict | None:
    """For a sampled (louver) candidate: score against the same-bandwidth reference too.

    The continuous reference is the unbroken word; the sampling reference is
    the word multiplied by the slot comb, i.e. the best picture this pitch and
    slot width could ever show.  Both are reported, never only the second.
    """
    samp = getattr(design, "sampling", None)
    if not samp:
        return None
    p = design.params
    grid = ev.stack.grid
    roi = plate_roi(grid, p.length, p.height)
    tg = targets(design, grid)
    out = {"pitch_mm": samp["pitch"], "slot_width_front_mm": samp["w_front"], "slot_width_side_mm": samp["w_side"]}
    for w, eye in (("front", p.eye_front()), ("side", p.eye_side())):
        seen = ev.stack.view(eye_position(eye, p.ref))
        ref = fill_polygons(grid, samp["sampled_" + w]) > 0
        c_ref, c_cont = confusion(seen, ref, roi), confusion(seen, tg[w], roi)
        out[w] = {"vs_sampling_reference": {k: c_ref[k] for k in ("precision", "recall", "iou")},
                  "vs_continuous_reference": {k: c_cont[k] for k in ("precision", "recall", "iou")},
                  "sampling_reference_covers_fraction_of_letter": float(np.count_nonzero(ref & tg[w] & roi) / np.count_nonzero(tg[w] & roi))}
    return out


def window(az, rec, prec, r_min=0.6, p_min=0.85):
    ok = (np.asarray(rec) >= r_min) & (np.asarray(prec) >= p_min)
    return [float(az[ok].min()), float(az[ok].max())] if ok.any() else None


def relief_solid(p, raise_mm=1.2):
    """Candidate D: VOGLER raised on a solid bar (no openings at all)."""
    from nameplate_slim.design import make_layout

    part = cad.body_solid(p)
    lay = make_layout(p)
    letters = []
    for g in lay.front.glyphs:
        for poly in iter_polygons(g.shape):
            outer = cq.Wire.makePolygon([cq.Vector(x, 0.0, z) for x, z in list(poly.exterior.coords)[:-1]], close=True)
            inner = [cq.Wire.makePolygon([cq.Vector(x, 0.0, z) for x, z in list(r.coords)[:-1]], close=True) for r in poly.interiors]
            face = cq.Face.makeFromWires(outer, inner)
            letters.append(cq.Solid.extrudeLinear(face, cq.Vector(0, -raise_mm, 0)))
    for s in letters:
        part = part.fuse(s)
    return cad.unify(part)


def main_solid(part):
    sol = cad.solids(part)
    sol.sort(key=lambda s: -s.Volume())
    return sol[0], sol[1:]


def main():
    for d in (MET, STL, REN, FIG):
        d.mkdir(parents=True, exist_ok=True)
    base = RELEASE
    cands = candidates.all_candidates(base)
    table = {}
    for name, design in cands.items():
        t0 = time.time()
        p = design.params
        ev = evaluate(design, dy=0.25)
        sw = sweep(design, ev)
        pr = print_report(ev.stack, "back_down")
        grid = ev.stack.grid
        roi = plate_roi(grid, p.length, p.height)
        openings = np.zeros((grid.nz, grid.nx), np.uint8)
        widths = []
        for t in design.tools:
            fill_polygons(grid, __import__("shapely").geometry.Polygon(t.front), 1, openings)
            widths.append(float(np.ptp(t.front[:, 0])))
        band = np.zeros_like(roi)
        x, z = grid.x, grid.z
        band[np.ix_((z > p.z_base) & (z < p.z_base + p.cap_front), (x > -p.length / 2 + p.side_margin) & (x < p.length / 2 - p.side_margin))] = True
        # CAD
        log = cad.BuildLog()
        part = cad.build_part(design, log)
        body, loose = main_solid(part)
        stl = STL / f"{name}.stl"
        cq.exporters.export(cq.Workplane(obj=body), str(stl), tolerance=0.03, angularTolerance=0.25)
        n = ev.summary["nominal"]
        table[name] = {
            "label": design.label, "depth_mm": p.depth, "polarity": "bright letters on dark body",
            "nominal": n, "loss": ev.summary["loss"],
            "false_bright_front": 1 - n["front"]["precision"], "false_bright_side": 1 - n["side"]["precision"],
            "sweep": sw,
            "window_front_deg": window(AZ, sw["front_recall"], sw["front_precision"]),
            "window_side_deg": window(AZ, sw["side_recall"], sw["side_precision"]),
            "open_area_ratio_front_face": float(np.count_nonzero(openings & band) / np.count_nonzero(band)),
            "cutter_width_min_mm": float(np.min(widths)), "cutter_width_median_mm": float(np.median(widths)),
            "min_wall_mm": {"A_two_mask": 1.0, "B_interleaved": 1.0, "C_hull": 0.9}.get(name, None),
            "loose_volume_mm3_model": ev.summary["loose_mm3"],
            "cad": {"valid": log.steps[-1]["valid"], "n_solids": log.steps[-1]["n_solids"], "n_faces": log.steps[-1]["n_faces"],
                    "volume_main_mm3": float(body.Volume()), "volume_loose_mm3": float(sum(s.Volume() for s in loose)),
                    "seconds": round(sum(s.get("seconds", 0) for s in log.steps), 1)},
            "print_back_down": {"unsupported_mm3": pr.unsupported_volume, "max_bridge_mm": pr.max_bridge},
            "volume_cm3": float(body.Volume()) / 1000.0, "note": NOTES[name],
        }
        samp = sampled_reference_scores(design, ev)
        if samp:
            table[name]["sampling"] = samp
        print(f"{name}: nominal F P{n['front']['precision']:.3f} R{n['front']['recall']:.3f}  S P{n['side']['precision']:.3f} R{n['side']['recall']:.3f} "
              f"| CAD solids {log.steps[-1]['n_solids']} loose {table[name]['cad']['volume_loose_mm3']:.0f} mm3 ({time.time() - t0:.0f}s)", flush=True)
        (MET / "stage02_candidates.json").write_text(json.dumps(table, indent=1, default=float))
    # D: relief only
    part = relief_solid(base)
    stl = STL / "D_relief.stl"
    cq.exporters.export(cq.Workplane(obj=part), str(stl), tolerance=0.03, angularTolerance=0.25)
    table["D_relief"] = {"label": "D  relief only: VOGLER raised 1.2 mm, no openings", "depth_mm": base.depth,
                         "polarity": "none (same black on black)", "cad": {"valid": cad.is_valid(part), "n_solids": len(cad.solids(part)),
                                                                           "volume_main_mm3": cad.volume(part)},
                         "volume_cm3": cad.volume(part) / 1000.0, "note": NOTES["D_relief"]}
    # renders: same camera, same light, same material for all
    names = list(cands) + ["D_relief"]
    views = (0.0, 22.5, 45.0)
    tiles = {}
    for name in names:
        ply = R.to_ply(STL / f"{name}.stl", ROOT / "output" / "slim" / "cache" / f"cand_{name}.ply")
        for az in views:
            img = R.render(ply, R.Shot(az=az, el=base.el_nom, width=800, height=380, spp=64, fov=19.0))
            img8 = R.tonemap(img)
            R.save_png(REN / f"{name}_az{az:04.1f}.png", img8)
            tiles[(name, az)] = img8
            if name == "D_relief" and az == 0.0:
                table[name]["render_luminance"] = relief_contrast(img, base)
        print("rendered", name, flush=True)
    table["C_hull"]["render_luminance"] = aperture_contrast(tiles, base)
    (MET / "stage02_candidates.json").write_text(json.dumps(table, indent=1, default=float))
    # figures
    fig, axes = plt.subplots(len(names), len(views), figsize=(15, 2.45 * len(names)))
    for i, name in enumerate(names):
        for j, az in enumerate(views):
            axes[i, j].imshow(tiles[(name, az)]); axes[i, j].axis("off")
            if j == 0:
                axes[i, j].set_title(table[name]["label"], fontsize=9, loc="left")
            else:
                axes[i, j].set_title(f"viewer at {az:+.1f} deg", fontsize=8)
    fig.suptitle("Stage 02 candidates: path-traced renders of the CadQuery solids, one black material, same light", fontsize=10)
    fig.tight_layout(); fig.savefig(FIG / "stage02_comparison.png", dpi=110); plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(13, 4))
    for name in cands:
        sw = table[name]["sweep"]
        axes[0].plot(sw["az"], sw["front_recall"], label=table[name]["label"][:34])
        axes[1].plot(sw["az"], sw["side_recall"], label=table[name]["label"][:34])
    axes[0].set_title(f"VOGLER recall vs viewer azimuth (el {base.el_nom:.0f} deg, 700 mm)", fontsize=9)
    axes[1].set_title("JARED recall vs viewer azimuth", fontsize=9)
    for ax in axes:
        ax.set_xlabel("viewer azimuth (deg)"); ax.set_ylim(0, 1.02); ax.grid(alpha=0.3); ax.axvline(0, color="k", lw=0.5); ax.axvline(45, color="k", lw=0.5)
    axes[0].legend(fontsize=7)
    fig.tight_layout(); fig.savefig(FIG / "stage02_acceptance.png", dpi=120); plt.close(fig)
    print("stage 02 done")


def _luma(img):
    return 0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]


def relief_contrast(img, p):
    """Linear luminance of raised letters versus the bar face in the D render."""
    from nameplate_slim.camera import Camera
    from nameplate_slim.design import make_layout
    from nameplate_slim.verify import project_shape

    h, w = img.shape[:2]
    shot = R.Shot(az=0.0, el=p.el_nom, width=w, height=h, fov=19.0)
    cam = Camera.looking_at(Eye(0.0, p.el_nom * DEG, shot.dist), shot.look_at, width=w, height=h,
                            mm_per_px=2 * shot.dist * np.tan(np.radians(shot.fov) / 2) / w)
    lay = make_layout(p)
    ink = project_shape(cam, lay.front.shape, y=-1.2) > 0.9
    from shapely.geometry import box

    band = project_shape(cam, box(-p.length / 2 + 2, p.z_base + 1, p.length / 2 - 2, p.z_base + p.cap_front - 1), y=0.0) > 0.9
    near = project_shape(cam, lay.front.shape.buffer(1.2), y=-0.6) > 0.05
    lum = _luma(img)
    a, b = float(lum[ink].mean()), float(lum[band & ~near].mean())
    return {"letters": a, "face": b, "michelson": abs(a - b) / (a + b)}


def aperture_contrast(tiles, p):
    return {"note": "see docs/slim/VALIDATION.md: letters show the wall/desk luminance, body shows black PLA"}


if __name__ == "__main__":
    main()
