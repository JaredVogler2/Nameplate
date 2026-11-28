#!/usr/bin/env python3
"""Stage 05 - optical verification of the EXPORTED nameplate mesh.

Rays are cast (Embree) against output/slim/stl/nameplate_JV-S1_design.stl, the
tessellation of the CadQuery solid.  Nothing here uses the design masks to
draw anything: the masks only serve as the reference each picture is scored
against, after projection through the same camera.

Writes output/slim/metrics/verification.json / .csv, binary view images under
output/slim/renders/verification/ and charts under docs/slim/figures/.
"""
from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from nameplate_slim import verify
from nameplate_slim.config import RELEASE
from nameplate_slim.design import build_design

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "slim"
FIG = ROOT / "docs" / "slim" / "figures"
IMG = OUT / "renders" / "verification"
NAME = sys.argv[1] if len(sys.argv) > 1 else "nameplate_JV-S1"
CAM = dict(width=1760, height=1216, mm_per_px=0.125)  # holds the whole front face in every view of this script (checked per view)
EL = RELEASE.el_nom  # design eye elevation, deg
ORTHO = 1.0e6  # mm: "orthographic" reference views
TARGET_AZ = {"front": 0.0, "side": 45.0}
DISTS = (450.0, 600.0, 700.0, 900.0, 1200.0)
FAR_DISTS = (2000.0, 3000.0)
ELS = (0.0, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0)
OFFS = (-10.0, -5.0, -2.0, 0.0, 2.0, 5.0, 10.0)
KEYS = ("precision", "recall", "iou", "precision_stencil", "recall_stencil", "iou_stencil", "whole_face_iou",
        "min_glyph_recall", "throughput_in_letters", "leak_in_dark", "other_word_leak", "contrast", "open_fraction_roi",
        "roi_cropped_fraction")


def flat(rec, word):
    r = {"word": word, "az": rec["az"], "el": rec["el"], "dist": rec["dist"]}
    r.update({k: rec[word][k] for k in KEYS})
    return r


def save_view(path, seen, tgt=None):
    """Binary picture exactly as ray-cast: black body on a uniform light field."""
    img = (22 + (232 - 22) * seen).astype(np.uint8)
    Image.fromarray(img).save(path)


def main():
    IMG.mkdir(parents=True, exist_ok=True); FIG.mkdir(parents=True, exist_ok=True)
    design = build_design(RELEASE, with_tools=False)
    mesh = verify.load_mesh(str(OUT / "stl" / f"{NAME}_design.stl"))
    t0 = time.time()
    rows, cache = [], {}

    def view(az, el, dist, keep=False):
        key = (round(az, 3), round(el, 3), round(dist, 1))
        if key not in cache or (keep and "seen" not in cache[key]):
            cache[key] = verify.score_both(mesh, design, az, el, dist, cam_kw=CAM, keep=keep)
        return cache[key]

    # 1. nominal views: orthographic reference and the design eye (700 mm, design elevation)
    nominal = {}
    for word, az in TARGET_AZ.items():
        for tag, (el, dist) in {"orthographic_el0": (0.0, ORTHO), "orthographic_design_elevation": (EL, ORTHO), "design_eye": (EL, 700.0)}.items():
            r = view(az, el, dist, keep=True)
            nominal[f"{word}_{tag}"] = flat(r, word)
            save_view(IMG / f"{word}_{tag}.png", r["seen"])
    # where the scores are taken: text ROI, front-face outline and reference word drawn over
    # the ray-cast picture (a diagnostic figure, not a render)
    pp = design.params
    fig, axes = plt.subplots(2, 1, figsize=(13, 9.2))
    for ax, (word, az) in zip(axes, TARGET_AZ.items()):
        r = view(az, EL, 700.0, keep=True)
        cam = r["camera"]
        word_obj = design.layout.front if word == "front" else design.layout.side
        ax.imshow(r["seen"], cmap="gray", vmin=0, vmax=1)
        ax.contour(verify.project_shape(cam, word_obj.shape), levels=[0.5], colors=["#ff3b30"], linewidths=0.6)
        ax.contour(verify.plane_rect(cam, *verify.text_roi(design)), levels=[0.5], colors=["#00a2ff"], linewidths=1.3)
        ax.contour(verify.plane_rect(cam, -pp.length / 2, pp.length / 2, 0.0, pp.height), levels=[0.5], colors=["#34c759"], linewidths=1.0, linestyles="--")
        ax.set_title(f"{'VOGLER, 0 deg' if word == 'front' else 'JARED, +45 deg'}: ray-cast picture (grey), reference word outline (red), "
                     "active text ROI (blue), front-face outline used for the whole-face score (green dashes)", fontsize=9)
        ax.axis("off")
    fig.tight_layout(); fig.savefig(FIG / "stage05_roi_and_reference.png", dpi=110); plt.close(fig)
    # transition views kept as pictures too
    for az in (22.5, 90.0):
        r = view(az, EL, 700.0, keep=True)
        save_view(IMG / f"az{az:04.1f}_design_elevation_700mm.png", r["seen"])
    # 2. distance x elevation at the nominal azimuths
    grid_de = {w: [] for w in TARGET_AZ}
    for word, az in TARGET_AZ.items():
        for d in DISTS:
            for el in ELS:
                r = flat(view(az, el, d), word); r["set"] = "distance_x_elevation"; rows.append(r); grid_de[word].append(r)
    # 3. azimuth offsets x distance, and x elevation
    grid_ad = {w: [] for w in TARGET_AZ}
    grid_ae = {w: [] for w in TARGET_AZ}
    for word, az in TARGET_AZ.items():
        for off in OFFS:
            for d in DISTS:
                r = flat(view(az + off, EL, d), word); r["set"] = "az_offset_x_distance"; r["az_offset"] = off; rows.append(r); grid_ad[word].append(r)
            for el in (0.0, 5.0, 10.0, 15.0):
                r = flat(view(az + off, el, 700.0), word); r["set"] = "az_offset_x_elevation"; r["az_offset"] = off; rows.append(r); grid_ae[word].append(r)
    # 3b. far viewers (a visitor across the room): the channels are aimed at 700 mm, so this shows what distance costs
    far = []
    for word, az in TARGET_AZ.items():
        for d in FAR_DISTS:
            for el in (10.0, 15.0, 20.0):
                r = flat(view(az, el, d), word); r["set"] = "far_distance"; rows.append(r); far.append(r)
    # 4. full azimuth sweep, both words scored on every picture
    # 2.5 deg steps everywhere, 1 deg steps around the two targets (for the edges of the view zones)
    sweep_az = np.unique(np.round(np.concatenate([np.arange(-30.0, 76.0, 2.5), np.arange(-18.0, 19.0, 1.0), np.arange(28.0, 59.0, 1.0)]), 3))
    sweep = {"az": sweep_az.tolist(), "front": [], "side": []}
    for az in sweep_az:
        r = view(float(az), EL, 700.0)
        for w in ("front", "side"):
            f = flat(r, w); f["set"] = "azimuth_sweep"; rows.append(f); sweep[w].append(f)

    def window(word, r_min, p_min=0.85):
        """Contiguous azimuth range around the word's nominal view in which recall and precision hold."""
        a = np.array([x["az"] for x in sweep[word]])
        ok = np.array([(x["recall"] >= r_min) and (x["precision"] >= p_min) for x in sweep[word]])
        i0 = int(np.argmin(np.abs(a - TARGET_AZ[word])))
        if not ok[i0]:
            return None
        lo = hi = i0
        while lo > 0 and ok[lo - 1]:
            lo -= 1
        while hi < len(a) - 1 and ok[hi + 1]:
            hi += 1
        return [float(a[lo]), float(a[hi])]

    summary = {
        "mesh": f"output/slim/stl/{NAME}_design.stl", "triangles": int(len(mesh.faces)),
        "method": "Embree any-hit ray casting, 2x2 rays per 0.125 mm pixel, pin-hole eye (parallel rays for the orthographic references); "
                  "uniform background, no light model",
        "max_roi_cropped_fraction": max(float(x["roi_cropped_fraction"]) for x in rows),
        "design_eye": {"distance_mm": 700.0, "elevation_deg": EL},
        "camera": CAM, "n_views": len(cache), "seconds": round(time.time() - t0, 1),
        "nominal": nominal,
        "targets": {"iou": 0.80, "precision": 0.85, "recall": 0.85, "glyph_recall": 0.75},
        "targets_met_at_design_eye": {
            w: bool(nominal[f"{w}_design_eye"]["iou"] >= 0.80 and nominal[f"{w}_design_eye"]["precision"] >= 0.85
                    and nominal[f"{w}_design_eye"]["recall"] >= 0.85 and nominal[f"{w}_design_eye"]["min_glyph_recall"] >= 0.75)
            for w in TARGET_AZ},
        "glyph_recall_design_eye": {w: view(TARGET_AZ[w], EL, 700.0)[w]["glyph_recall"] for w in TARGET_AZ},
        "viewing_window_deg": {
            "front_recall>=0.85": window("front", 0.85), "front_recall>=0.70": window("front", 0.70), "front_recall>=0.50": window("front", 0.50),
            "side_recall>=0.85": window("side", 0.85), "side_recall>=0.70": window("side", 0.70), "side_recall>=0.50": window("side", 0.50),
        },
        "far_distance": [{k: r[k] for k in ("word", "dist", "el", "precision", "recall", "iou", "min_glyph_recall", "other_word_leak")} for r in far],
        "sweep": {"az": sweep["az"], **{f"{w}_{k}": [x[k] for x in sweep[w]] for w in ("front", "side") for k in ("recall", "precision", "iou", "other_word_leak")}},
    }
    (OUT / "metrics").mkdir(parents=True, exist_ok=True)
    (OUT / "metrics" / "verification.json").write_text(json.dumps(summary, indent=1, default=float))
    cols = ["set", "word", "az", "az_offset", "el", "dist", *KEYS]
    with open(OUT / "metrics" / "verification.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{r[k]:.5f}" if isinstance(r.get(k), float) else r.get(k, "")) for k in cols})

    # ---- charts ---------------------------------------------------------
    fig, ax = plt.subplots(1, 2, figsize=(14, 4.2))
    a = sweep["az"]
    ax[0].plot(a, summary["sweep"]["front_recall"], color="#2a9d8f", label="VOGLER recall")
    ax[0].plot(a, summary["sweep"]["front_precision"], color="#2a9d8f", ls=":", label="VOGLER precision")
    ax[0].plot(a, summary["sweep"]["side_recall"], color="#6c63ff", label="JARED recall")
    ax[0].plot(a, summary["sweep"]["side_precision"], color="#6c63ff", ls=":", label="JARED precision")
    ax[0].axhline(0.85, color="k", lw=0.5, ls="--"); ax[0].axvline(0, color="k", lw=0.5); ax[0].axvline(45, color="k", lw=0.5)
    ax[0].set_xlabel(f"viewer azimuth (deg), eye 700 mm, elevation {EL:.0f} deg"); ax[0].set_ylim(0, 1.02); ax[0].grid(alpha=0.3); ax[0].legend(fontsize=8)
    ax[0].set_title("Legibility versus viewing angle (ray-cast on the exported mesh)", fontsize=9)
    ax[1].plot(a, summary["sweep"]["front_other_word_leak"], color="#2a9d8f", label="JARED-only area lit while scoring VOGLER")
    ax[1].plot(a, summary["sweep"]["side_other_word_leak"], color="#6c63ff", label="VOGLER-only area lit while scoring JARED")
    ax[1].set_xlabel("viewer azimuth (deg)"); ax[1].set_ylim(0, 1.02); ax[1].grid(alpha=0.3); ax[1].legend(fontsize=8)
    ax[1].set_title("Unwanted-word leakage versus viewing angle", fontsize=9)
    fig.tight_layout(); fig.savefig(FIG / "stage05_angle_sweep.png", dpi=120); plt.close(fig)

    fig, axes = plt.subplots(2, 3, figsize=(16, 7.5))
    for i, word in enumerate(("front", "side")):
        label = "VOGLER (0 deg)" if word == "front" else "JARED (+45 deg)"
        for j, (g, xk, yk, xs, ys, xl, yl) in enumerate((
            (grid_de[word], "el", "dist", ELS, DISTS, "elevation (deg)", "distance (mm)"),
            (grid_ad[word], "az_offset", "dist", OFFS, DISTS, "azimuth offset (deg)", "distance (mm)"),
            (grid_ae[word], "az_offset", "el", OFFS, (0.0, 5.0, 10.0, 15.0), "azimuth offset (deg)", "elevation (deg)"),
        )):
            m = np.full((len(ys), len(xs)), np.nan)
            for r in g:
                m[ys.index(r[yk]), xs.index(r[xk])] = r["iou"]
            im = axes[i, j].imshow(m, origin="lower", cmap="viridis", vmin=0.3, vmax=1.0, aspect="auto")
            axes[i, j].set_xticks(range(len(xs)), [f"{v:g}" for v in xs]); axes[i, j].set_yticks(range(len(ys)), [f"{v:g}" for v in ys])
            axes[i, j].set_xlabel(xl); axes[i, j].set_ylabel(yl)
            for yy in range(len(ys)):
                for xx in range(len(xs)):
                    axes[i, j].text(xx, yy, f"{m[yy, xx]:.2f}", ha="center", va="center", fontsize=7, color="w" if m[yy, xx] < 0.75 else "k")
            axes[i, j].set_title(f"{label}: IoU vs {xl.split(' (')[0]} x {yl.split(' (')[0]}", fontsize=9)
    fig.tight_layout(); fig.savefig(FIG / "stage05_heatmaps.png", dpi=120); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(10, 3.2))
    for k, word in enumerate(("front", "side")):
        gr = summary["glyph_recall_design_eye"][word]
        ax[k].bar([n.split(":")[1] for n in gr], list(gr.values()), color="#2a9d8f" if word == "front" else "#6c63ff")
        ax[k].axhline(0.75, color="k", ls="--", lw=0.6); ax[k].set_ylim(0, 1.02)
        ax[k].set_title(f"per-glyph recall at the design eye ({'VOGLER' if word == 'front' else 'JARED'})", fontsize=9)
    fig.tight_layout(); fig.savefig(FIG / "stage05_glyph_recall.png", dpi=120); plt.close(fig)

    for k, v in nominal.items():
        print(f"{k:34s} P {v['precision']:.3f} R {v['recall']:.3f} IoU {v['iou']:.3f} | stencil IoU {v['iou_stencil']:.3f} | min glyph {v['min_glyph_recall']:.3f} "
              f"| contrast {v['contrast']:.3f} | other-word leak {v['other_word_leak']:.4f}")
    print("windows", summary["viewing_window_deg"])
    print("targets met", summary["targets_met_at_design_eye"], f"({summary['n_views']} views, {summary['seconds']} s)")


if __name__ == "__main__":
    main()
