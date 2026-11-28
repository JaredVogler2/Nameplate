#!/usr/bin/env python3
"""Stage-03 global studies with the release rule set (slice-stack model).

1. depth x letter widths: every combination at its best side-word position
   -> output/slim/metrics/study_global.json, docs/slim/figures/stage03_pareto.png
   (python scripts/study_global.py --replot redraws the figure from the stored results)
2. design eye elevation x actual eye elevation
   -> output/slim/metrics/study_elevation.json

Everything except the studied variables is the release configuration; the
per-letter kerning of the release is switched off so that no combination is
favoured by an optimisation done for another one.  Deterministic.
"""
from __future__ import annotations

import itertools
import json
import time
from multiprocessing import Pool
from pathlib import Path

from nameplate_slim.config import RELEASE
from nameplate_slim.evaluate import evaluate
from nameplate_slim.optimize import score
from nameplate_slim.typography import FontSpec

ROOT = Path(__file__).resolve().parents[1]
MET = ROOT / "output" / "slim" / "metrics"
BASE = RELEASE.with_(kern_front=None, kern_side=None)


def archivo(wght, wdth):
    return FontSpec(f"Archivo {wght:.0f}/{wdth:.0f}", "assets/fonts/Archivo-VF.ttf", (("wght", float(wght)), ("wdth", float(wdth))))


def job(args):
    depth, wv, wj, shift = args
    p = BASE.with_(depth=depth, font_front=archivo(700, wv), font_side=archivo(600, wj), side_shift_x=shift)
    try:
        r = score(p)
    except Exception as exc:  # noqa: BLE001
        r = {"J": 9.9, "error": repr(exc)[:160]}
    r.update(depth=depth, wdth_front=wv, wdth_side=wj, shift=shift)
    return r


def elevation_job(el_design):
    """A design made for eye elevation ``el_design`` (same eye-box width as the release), seen from 0..30 deg."""
    lo, hi = RELEASE.box_el[0] - RELEASE.el_nom, RELEASE.box_el[1] - RELEASE.el_nom
    p = BASE.with_(el_nom=el_design, box_el=(max(0.0, el_design + lo), el_design + hi))
    els = (0.0, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0)
    ev = evaluate(p, samples=[(0.0, e - el_design, 700.0, 1.0) for e in els])
    out = {"design_elevation_deg": el_design, "relief_box_deg": list(p.box_el), "eye_elevations_deg": list(els), "loose_mm3": ev.summary["loose_mm3"]}
    for word in ("front", "side"):
        rows = sorted((r for r in ev.rows if r["word"] == word), key=lambda r: r["el"])
        out[word] = {k: [r[k] for r in rows] for k in ("iou", "recall", "precision")}
    return out


def pareto_figure(res, release, path):
    """Trade-offs over all evaluated combinations: the two words against each other, and optics against material."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ok = [r for r in res if "error" not in r]
    depths = sorted({r["depth"] for r in ok})
    cmap = plt.get_cmap("viridis")
    fig, ax = plt.subplots(1, 2, figsize=(13.5, 5.2))
    for i, d in enumerate(depths):
        rr = [r for r in ok if r["depth"] == d]
        col = cmap(i / max(1, len(depths) - 1))
        size = [14 + 2.0 * min(r["loose_mm3"], 60.0) for r in rr]
        ax[0].scatter([r["loss_front"] for r in rr], [r["loss_side"] for r in rr], s=size, color=col, alpha=0.75, label=f"{d:g} mm", edgecolor="none")
        ax[1].scatter([r["volume_cm3"] for r in rr], [r["loss"] for r in rr], s=size, color=col, alpha=0.75, edgecolor="none")
    # non-dominated set in (optical loss, material volume) among combinations that leave at most 1 mm3 loose
    clean = [r for r in ok if r["loose_mm3"] <= 1.0]

    def dominated(a):
        return any(b is not a and b["loss"] <= a["loss"] and b["volume_cm3"] <= a["volume_cm3"]
                   and (b["loss"] < a["loss"] or b["volume_cm3"] < a["volume_cm3"]) for b in clean)
    front = [r for r in clean if not dominated(r)]
    ax[1].scatter([r["volume_cm3"] for r in front], [r["loss"] for r in front], s=70, facecolor="none", edgecolor="k", lw=0.9,
                  label="non-dominated in (loss, volume), loose <= 1 mm3")
    ax[0].scatter([release["loss_front"]], [release["loss_side"]], marker="*", s=260, color="#ff3b30", edgecolor="k", zorder=5, label="release")
    ax[1].scatter([release["volume_cm3"]], [release["loss"]], marker="*", s=260, color="#ff3b30", edgecolor="k", zorder=5, label="release")
    ax[0].set_xlabel("optical loss, VOGLER view"); ax[0].set_ylabel("optical loss, JARED view")
    ax[1].set_xlabel("material volume of the model (cm3)"); ax[1].set_ylabel("optical loss (mean of both words)")
    ax[0].set_title("All evaluated combinations: one word against the other (marker size = loose volume)", fontsize=9)
    ax[1].set_title("Optics against material", fontsize=9)
    for a in ax:
        a.grid(alpha=0.3); a.legend(fontsize=7, title="plate depth" if a is ax[0] else None)
    fig.tight_layout(); fig.savefig(path, dpi=120); plt.close(fig)
    return front


def replot():
    """Redraw the trade-off figure and the non-dominated list from the stored evaluations (no new evaluation)."""
    data = json.loads((MET / "study_global.json").read_text())
    front = pareto_figure(data["results"], data["release"], ROOT / "docs" / "slim" / "figures" / "stage03_pareto.png")
    data["non_dominated"] = [{k: r[k] for k in ("depth", "wdth_front", "wdth_side", "shift", "loss", "loose_mm3", "volume_cm3", "J")}
                             for r in sorted(front, key=lambda r: r["volume_cm3"])]
    (MET / "study_global.json").write_text(json.dumps(data, indent=1, default=float))
    print("replotted;", len(front), "non-dominated combinations")


def main():
    import sys

    if "--replot" in sys.argv:
        replot()
        return
    MET.mkdir(parents=True, exist_ok=True)
    depths = (8.0, 9.0, 10.0, 10.4, 11.0, 12.0, 14.0, 16.0)
    wvs = (85, 92, 100)
    wjs = (68, 75, 82)
    shifts = (-6.0, -4.5, -3.0, -1.5, 0.0)
    grid = list(itertools.product(depths, wvs, wjs, shifts))
    t = time.time()
    with Pool(4) as pool:
        res = pool.map(job, grid, chunksize=2)
        elev = pool.map(elevation_job, (5.0, 10.0, 15.0, 20.0))
    best = {}
    for r in res:
        k = (r["depth"], r["wdth_front"], r["wdth_side"])
        if k not in best or r["J"] < best[k]["J"]:
            best[k] = r
    release = score(RELEASE)
    front = pareto_figure(res, release, ROOT / "docs" / "slim" / "figures" / "stage03_pareto.png")
    (MET / "study_global.json").write_text(json.dumps({
        "seconds": round(time.time() - t, 1), "evaluations": len(res),
        "release": {k: release[k] for k in ("J", "loss", "loss_front", "loss_side", "loose_mm3", "thin_mm3", "unsupported_mm3", "max_bridge", "volume_cm3", "n_fins", "nominal")},
        "non_dominated": [{k: r[k] for k in ("depth", "wdth_front", "wdth_side", "shift", "loss", "loose_mm3", "volume_cm3", "J")} for r in sorted(front, key=lambda r: r["volume_cm3"])],
        "variables": {"depth_mm": depths, "wdth_front": wvs, "wdth_side": wjs, "side_shift_x_mm": shifts},
        "best_per_combination": sorted(best.values(), key=lambda r: (r["depth"], r["wdth_front"], r["wdth_side"])),
        "results": res}, indent=1, default=float))
    (MET / "study_elevation.json").write_text(json.dumps(elev, indent=1, default=float))
    print(f"{len(res)} evaluations in {time.time() - t:.0f} s")
    for k, r in sorted(best.items(), key=lambda kv: kv[1]["J"]):
        if "error" in r:
            print(k, r["error"])
            continue
        n = r["nominal"]
        print(f"D={k[0]:4.1f} wV={k[1]:3d} wJ={k[2]:3d} shift={r['shift']:+.1f} | J {r['J']:.3f} loss {r['loss']:.3f} (F {r['loss_front']:.3f} S {r['loss_side']:.3f}) "
              f"| V P{n['front']['precision']:.3f} R{n['front']['recall']:.3f} | J P{n['side']['precision']:.3f} R{n['side']['recall']:.3f} "
              f"| fins {r['n_fins']} loose {r['loose_mm3']:.1f} thin {r['thin_mm3']:.0f} unsup {r['unsupported_mm3']:.2f} bridge {r['max_bridge']:.1f} vol {r['volume_cm3']:.0f}")
    for e in elev:
        print("design el", e["design_elevation_deg"], "JARED IoU", [round(v, 2) for v in e["side"]["iou"]], "VOGLER IoU", [round(v, 2) for v in e["front"]["iou"]])


if __name__ == "__main__":
    main()
