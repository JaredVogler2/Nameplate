"""Score a candidate with the slice-stack model over a set of real eye points."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .design import DEG, Design, DesignParams, build_design
from .metrics import confusion, plate_roi
from .optics import Eye, eye_position
from .raster import fill_polygons
from .stack import Stack, build_stack, plate_grid

# eye samples used by the optimiser: (d_az deg, d_el deg from the design elevation, dist mm, weight)
DEFAULT_SAMPLES = (
    [(0.0, 0.0, 700.0, 3.0)]
    + [(a, e, 700.0, 1.0) for a in (-8.0, -4.0, 0.0, 4.0, 8.0) for e in (-8.0, 0.0, 8.0) if not (a == 0 and e == 0)]
    + [(0.0, 0.0, 450.0, 1.0), (0.0, 0.0, 1000.0, 1.0)]
)


@dataclass
class Evaluation:
    design: Design
    stack: Stack
    rows: list  # per-eye records
    summary: dict
    images: dict


def guard_eyes(p: DesignParams) -> list[list[np.ndarray]]:
    out = []
    for eye0 in (p.eye_front(), p.eye_side()):
        out.append([eye_position(Eye(eye0.az + a * DEG, eye0.el + e * DEG, eye0.dist), p.ref) for a, e in p.guard])
    return out


def simulate(design: Design, px: float = 0.1, dy: float = 0.5, model: str = "tools") -> Stack:
    """model="tools": slice the real cutters (what CAD builds).
    model="swept": the idealised eye-box sweep with the leak guard (analysis reference)."""
    from .stack import build_stack_from_tools, guard_leaks

    grid = plate_grid(design.body, px=px)
    if model == "tools" and design.tools:
        return build_stack_from_tools(design.body, design.tools, grid, dy=dy)
    st = build_stack(design.body, design.families, grid, dy=dy)
    if design.params.guard:
        st = guard_leaks(st, design.families, guard_eyes(design.params))
    return st


def targets(design: Design, grid):
    from .fins import fins_shape

    lay = design.layout
    tf = fill_polygons(grid, lay.front_shape) > 0
    ts = fill_polygons(grid, lay.side_shape) > 0
    sf = tf.copy()
    ss = ts.copy()
    if design.fins_front:
        sf &= ~(fill_polygons(grid, fins_shape(design.fins_front)) > 0)
    if design.fins_side:
        ss &= ~(fill_polygons(grid, fins_shape(design.fins_side)) > 0)
    return {"front": tf, "side": ts, "front_stencil": sf, "side_stencil": ss}


def evaluate(p: DesignParams | Design, samples=DEFAULT_SAMPLES, px: float = 0.1, dy: float = 0.5,
             w_fp: float = 2.0, keep_images: bool = False, model: str = "tools",
             prune: bool = True, min_neck: float = 0.4) -> Evaluation:
    """Score a design.  With ``prune`` the optics are computed for what would
    really be left after printing: solid bits that are not attached to the
    body (or only by a neck thinner than ``min_neck``) are removed first."""
    from .structure import prune_loose

    design = p if isinstance(p, Design) else build_design(p, with_tools=(model == "tools"))
    p = design.params
    stack = simulate(design, px, dy, model=model)
    frags = []
    if prune:
        stack, frags = prune_loose(stack, min_neck)
    grid = stack.grid
    roi = plate_roi(grid, p.length, p.height, z_lo=p.foot_h_back if p.foot_depth > 0 else 0.0)
    tg = targets(design, grid)
    rows, images = [], {}
    loss = {"front": 0.0, "side": 0.0}
    wsum = 0.0
    for word, eye0 in (("front", p.eye_front()), ("side", p.eye_side())):
        a_t = np.count_nonzero(tg[word] & roi)
        for daz, d_el, dist, w in samples:
            el = p.el_nom + d_el
            eye = Eye(eye0.az + daz * DEG, el * DEG, dist)
            img = stack.view(eye_position(eye, p.ref))
            c = confusion(img, tg[word], roi)
            cs = confusion(img, tg[word + "_stencil"], roi)
            rows.append({
                "word": word, "daz": daz, "el": el, "dist": dist, "weight": w,
                "precision": c["precision"], "recall": c["recall"], "iou": c["iou"],
                "recall_stencil": cs["recall"], "iou_stencil": cs["iou"],
                "fp_frac": c["fp"] / a_t, "fn_frac": c["fn"] / a_t,
            })
            loss[word] += w * (c["fn"] + w_fp * c["fp"]) / a_t
            if keep_images and ((daz, d_el, dist) == (0.0, 0.0, 700.0) or keep_images == "all"):
                images[(word, daz, el, dist)] = img
        wsum = sum(s[3] for s in samples)
    nom = {r["word"]: r for r in rows if (r["daz"], r["el"], r["dist"]) == (0.0, p.el_nom, 700.0)}
    summary = {
        "loss_front": loss["front"] / wsum,
        "loss_side": loss["side"] / wsum,
        "loss": (loss["front"] + loss["side"]) / (2 * wsum),
        "nominal": {k: {m: v[m] for m in ("precision", "recall", "iou", "recall_stencil", "iou_stencil")} for k, v in nom.items()},
        "n_fins_front": len(design.fins_front),
        "n_fins_side": len(design.fins_side),
        "volume_cm3": stack.volume() / 1000.0,
        "loose_mm3": float(sum(f.volume for f in frags)),
        "loose_big": [(round(f.volume, 1), [round(v, 1) for v in f.bbox]) for f in frags if f.volume > 1.0],
    }
    return Evaluation(design, stack, rows, summary, images)


def table(ev: Evaluation, word: str, metric: str = "recall", dist: float = 700.0) -> str:
    rows = [r for r in ev.rows if r["word"] == word and r["dist"] == dist]
    azs = sorted({r["daz"] for r in rows})
    els = sorted({r["el"] for r in rows})
    out = ["      " + " ".join(f"{a:+6.0f}" for a in azs)]
    for e in els:
        vals = []
        for a in azs:
            m = [r[metric] for r in rows if r["daz"] == a and r["el"] == e]
            vals.append(f"{m[0]:6.2f}" if m else "   -  ")
        out.append(f"el{e:3.0f} " + " ".join(vals))
    return "\n".join(out)
