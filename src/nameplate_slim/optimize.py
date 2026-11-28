"""Design objective and a deterministic pattern search.

Objective (lower is better)
---------------------------
    J = L_optical + w_loose * V_loose/100 + w_thin * V_thin/100
        + w_unsup * V_unsupported/10 + w_bridge * max(0, bridge - 12)/10

L_optical     mean over both words and a fixed set of 17 real eye points per
              word (nominal eye weighted 3x; azimuth -8..+8 deg; elevation 8 deg
              below, at and 8 deg above the design elevation; 450 and 1000 mm) of
                  (false-dark area + 2 * false-bright area) / letter area,
              scored against the UNBROKEN letter masks after every loose solid
              fragment has been removed from the model.
V_loose       mm^3 of solid not attached to the body (it would fall out).
V_thin        mm^3 of solid in features thinner than 0.8 mm (slivers).
V_unsupported mm^3 of layer islands when printed flat on the back.
bridge        longest unsupported in-layer span, mm.

The search is a plain coordinate pattern search: every variable is stepped up
and down, the best improving move is taken, steps halve when nothing improves.
No randomness is involved, so a run is exactly reproducible.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

from .design import DesignParams
from .evaluate import evaluate
from .structure import print_report

WEIGHTS = {"loose": 0.5, "thin": 0.02, "unsup": 0.5, "bridge": 0.2}


def thin_volume(stack, t: float = 0.8) -> float:
    """Volume (mm^3) of solid that an opening with a ``t`` mm disc removes."""
    g = stack.grid
    k = max(2, int(round(t / g.px)))
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    idx = [i for i, y in enumerate(stack.ys) if 0.0 <= y <= stack.body.depth]
    if len(idx) < 2:
        return 0.0
    dy = float(np.median(np.diff(stack.ys[idx])))
    vol = 0.0
    for i in idx:
        s = stack.solid[i]
        vol += np.count_nonzero(s & (1 - cv2.morphologyEx(s, cv2.MORPH_OPEN, ker))) * g.px**2 * dy
    return float(vol)


def score(p: DesignParams, px: float = 0.1, dy: float = 0.5, weights=WEIGHTS) -> dict:
    ev = evaluate(p, px=px, dy=dy)
    s = ev.summary
    pr = print_report(ev.stack, "back_down")
    thin = thin_volume(ev.stack)
    j = (s["loss"] + weights["loose"] * s["loose_mm3"] / 100.0 + weights["thin"] * thin / 100.0
         + weights["unsup"] * pr.unsupported_volume / 10.0 + weights["bridge"] * max(0.0, pr.max_bridge - 12.0) / 10.0)
    return {
        "J": float(j), "loss": s["loss"], "loss_front": s["loss_front"], "loss_side": s["loss_side"],
        "loose_mm3": s["loose_mm3"], "thin_mm3": thin, "unsupported_mm3": pr.unsupported_volume,
        "max_bridge": pr.max_bridge, "nominal": s["nominal"], "n_fins": [s["n_fins_front"], s["n_fins_side"]],
        "volume_cm3": s["volume_cm3"],
    }


# ---- variables ------------------------------------------------------------
@dataclass(frozen=True)
class Var:
    name: str  # DesignParams field, or "field[i]" for one element of a tuple field
    step: float
    lo: float
    hi: float


def get_var(p: DesignParams, name: str) -> float:
    if "[" in name:
        f, i = name[:-1].split("[")
        v = getattr(p, f)
        return float(v[int(i)]) if v is not None else 0.0
    return float(getattr(p, name))


def set_var(p: DesignParams, name: str, value: float) -> DesignParams:
    if "[" in name:
        f, i = name[:-1].split("[")
        n = {"kern_front": 6, "kern_side": 5}[f]
        cur = list(getattr(p, f) or (0.0,) * n)
        cur[int(i)] = float(value)
        return p.with_(**{f: tuple(cur)})
    return p.with_(**{name: float(value)})


def _job(args):
    p, px, dy = args
    try:
        return score(p, px, dy)
    except Exception as exc:  # noqa: BLE001 - a failed geometry is simply a bad candidate
        return {"J": 9.9, "error": repr(exc)[:200]}


def pattern_search(p0: DesignParams, variables: list[Var], max_iter: int = 12, min_step_frac: float = 0.2,
                   px: float = 0.1, dy: float = 0.5, workers: int = 4, log_path: str | None = None,
                   verbose: bool = True) -> tuple[DesignParams, list]:
    t0 = time.time()
    steps = {v.name: v.step for v in variables}
    best_p, best = p0, _job((p0, px, dy))
    history = [{"iter": 0, "move": "start", "J": best["J"], "detail": best, "elapsed": 0.0,
                "values": {v.name: get_var(p0, v.name) for v in variables}}]
    if verbose:
        print(f"start J={best['J']:.4f} loss={best.get('loss', 0):.4f} loose={best.get('loose_mm3', 0):.1f}", flush=True)
    with Pool(workers) as pool:
        for it in range(1, max_iter + 1):
            cands = []
            for v in variables:
                cur = get_var(best_p, v.name)
                for sgn in (-1.0, 1.0):
                    val = round(cur + sgn * steps[v.name], 4)
                    if v.lo - 1e-9 <= val <= v.hi + 1e-9:
                        cands.append((v.name, val, set_var(best_p, v.name, val)))
            res = pool.map(_job, [(c[2], px, dy) for c in cands])
            k = int(np.argmin([r["J"] for r in res]))
            if res[k]["J"] < best["J"] - 1e-5:
                best_p, best = cands[k][2], res[k]
                move = f"{cands[k][0]} -> {cands[k][1]:+.3f}"
            else:
                move = "halve steps"
                for n in steps:
                    steps[n] *= 0.5
            history.append({"iter": it, "move": move, "J": best["J"], "detail": best, "elapsed": round(time.time() - t0, 1),
                            "values": {v.name: get_var(best_p, v.name) for v in variables},
                            "n_candidates": len(cands)})
            if verbose:
                print(f"iter {it:2d} {move:28s} J={best['J']:.4f} loss={best['loss']:.4f} loose={best['loose_mm3']:.1f} "
                      f"thin={best['thin_mm3']:.1f} unsup={best['unsupported_mm3']:.2f} ({time.time() - t0:.0f}s)", flush=True)
            if log_path:
                Path(log_path).write_text(json.dumps(history, indent=1, default=float))
            if all(steps[v.name] < min_step_frac * v.step for v in variables):
                break
    return best_p, history
