"""Optical verification by ray casting the EXPORTED geometry.

Input is the tessellated CadQuery solid (STL written by export.py, or any
trimesh-loadable mesh of it).  For every image pixel one or more rays are cast
from a pin-hole eye; a ray is BRIGHT when it reaches the surroundings without
touching the black body (Embree any-hit through trimesh).  The body is the only
occluder; the background is uniform and neutral -- no light source, no screen,
no second material.

Targets are the planar letter layouts on the front face, projected through the
SAME camera (a documented planar reference; no per-letter warping, no cropping
to hide errors).  Scores are therefore pure geometry-versus-intent numbers.
"""
from __future__ import annotations


import cv2
import numpy as np
import trimesh

from .camera import Camera
from .design import DEG, Design
from .optics import Eye
from .typography import iter_polygons


# --------------------------------------------------------------------------
# ray casting
# --------------------------------------------------------------------------
def load_mesh(path: str) -> trimesh.Trimesh:
    m = trimesh.load(path, force="mesh")
    if not isinstance(m, trimesh.Trimesh):  # pragma: no cover
        raise TypeError("expected a single mesh")
    return m


ORTHO_MIN_DIST = 1.0e5  # mm: eyes at least this far away are treated as orthographic (parallel rays)
ORTHO_START = 2000.0  # mm: parallel rays start this far in front of the target plane


def camera_rays(cam: Camera, ss: int = 2):
    """Ray origins/directions for every sub-pixel sample; shape (H*ss, W*ss, 3).

    For an eye at least ORTHO_MIN_DIST away the rays are cast PARALLEL, from
    points 2 m in front of the target plane: casting from the far eye itself
    loses precision in Embree's single-precision arithmetic and produces false
    hits.  The parallel rays pass through the same target-plane points as the
    perspective rays of that eye (scale mm_per_px at the target), so they match
    ``Camera.project`` to within about 0.02 px (the far eye's residual perspective).
    """
    r, u, f, dist = cam.axes()
    w, h = cam.width * ss, cam.height * ss
    cols = (np.arange(w) + 0.5) / ss
    rows = (np.arange(h) + 0.5) / ss
    cc, rr = np.meshgrid(cols, rows)
    if dist >= ORTHO_MIN_DIST:
        pts = (cam.target[None, None, :] + r[None, None, :] * ((cc - cam.width / 2) * cam.mm_per_px)[..., None]
               - u[None, None, :] * ((rr - cam.height / 2) * cam.mm_per_px)[..., None])
        o = pts - f[None, None, :] * ORTHO_START
        return o, np.broadcast_to(f, o.shape)
    focal = dist / cam.mm_per_px
    d = (f[None, None, :] * focal + r[None, None, :] * (cc - cam.width / 2)[..., None]
         - u[None, None, :] * (rr - cam.height / 2)[..., None])
    d /= np.linalg.norm(d, axis=2, keepdims=True)
    return np.broadcast_to(cam.eye, d.shape), d


def projected_area_px(cam: Camera, x0: float, x1: float, z0: float, z1: float, y: float = 0.0) -> float:
    """Exact image area (px^2) of a front-plane rectangle, inside the frame or not."""
    q = cam.project(np.array([[x0, y, z0], [x1, y, z0], [x1, y, z1], [x0, y, z1]], float))
    xs, ys = q[:, 0], q[:, 1]
    return float(0.5 * abs(np.dot(xs, np.roll(ys, -1)) - np.dot(ys, np.roll(xs, -1))))


def seen_from_mesh(mesh: trimesh.Trimesh, cam: Camera, ss: int = 2, chunk: int = 2_000_000) -> np.ndarray:
    """Fraction of each pixel through which the background is visible (float image, row 0 = top)."""
    o, d = camera_rays(cam, ss)
    o = o.reshape(-1, 3)
    d = d.reshape(-1, 3)
    hit = np.empty(len(d), bool)
    for i in range(0, len(d), chunk):
        hit[i : i + chunk] = mesh.ray.intersects_any(o[i : i + chunk], d[i : i + chunk])
    bright = (~hit).reshape(cam.height, ss, cam.width, ss).mean(axis=(1, 3))
    return bright.astype(np.float32)


# --------------------------------------------------------------------------
# targets in image space
# --------------------------------------------------------------------------
def project_shape(cam: Camera, shape, y: float = 0.0, ss: int = 2) -> np.ndarray:
    """Rasterise a front-plane (x, z) shapely geometry as seen by ``cam`` (float coverage)."""
    w, h = cam.width * ss, cam.height * ss
    img = np.zeros((h, w), np.uint8)
    sh = 4
    for poly in iter_polygons(shape):
        rings = [np.asarray(poly.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in poly.interiors]
        pts = []
        for ring in rings:
            xyz = np.stack([ring[:, 0], np.full(len(ring), y), ring[:, 1]], 1)
            uv = cam.project(xyz) * ss - 0.5
            pts.append(np.round(uv * (1 << sh)).astype(np.int32))
        cv2.fillPoly(img, pts, 1, lineType=cv2.LINE_8, shift=sh)
    return img.reshape(cam.height, ss, cam.width, ss).mean(axis=(1, 3)).astype(np.float32)


def plane_rect(cam: Camera, x0, x1, z0, z1, y: float = 0.0, ss: int = 2) -> np.ndarray:
    from shapely.geometry import box

    return project_shape(cam, box(x0, z0, x1, z1), y, ss)


# --------------------------------------------------------------------------
# scores
# --------------------------------------------------------------------------
def soft_confusion(seen: np.ndarray, target: np.ndarray, roi: np.ndarray | None = None) -> dict:
    """Area-weighted confusion of two coverage images in [0, 1]."""
    w = np.ones_like(seen) if roi is None else roi
    tp = float((np.minimum(seen, target) * w).sum())
    fp = float((np.clip(seen - target, 0, 1) * w).sum())
    fn = float((np.clip(target - seen, 0, 1) * w).sum())
    prec = tp / (tp + fp) if tp + fp > 0 else 0.0
    rec = tp / (tp + fn) if tp + fn > 0 else 0.0
    iou = tp / (tp + fp + fn) if tp + fp + fn > 0 else 0.0
    return {"precision": prec, "recall": rec, "iou": iou, "tp": tp, "fp": fp, "fn": fn,
            "open_fraction": float((seen * w).sum() / max(w.sum(), 1e-9))}


def text_roi(design: Design, margin: float = 1.5):
    """Active text ROI on the front face: the letter band inside the frame."""
    p = design.params
    return (-p.length / 2 + p.side_margin - margin, p.length / 2 - p.side_margin + margin,
            p.z_base - margin, p.z_base + max(p.cap_front, p.cap_side) + margin)


def score_both(mesh, design: Design, az_deg: float, el_deg: float, dist: float,
               cam_kw: dict | None = None, ss: int = 2, keep: bool = False) -> dict:
    """Cast the rays of one eye point once and score BOTH words against it."""
    p = design.params
    cam = Camera.looking_at(Eye(az_deg * DEG, el_deg * DEG, dist), p.ref, **(cam_kw or {}))
    seen = seen_from_mesh(mesh, cam, ss)
    out = {"az": az_deg, "el": el_deg, "dist": dist}
    for word in ("front", "side"):
        out[word] = _score(seen, cam, design, word)
    if keep:
        out["seen"] = seen
        out["camera"] = cam
    return out


def _score(seen: np.ndarray, cam: Camera, design: Design, word: str) -> dict:
    from .fins import fins_shape

    p = design.params
    lay = design.layout
    word_obj = lay.front if word == "front" else lay.side
    other_obj = lay.side if word == "front" else lay.front
    fins = design.fins_front if word == "front" else design.fins_side
    tgt = project_shape(cam, word_obj.shape)
    roi = plane_rect(cam, *text_roi(design))
    face = plane_rect(cam, -p.length / 2, p.length / 2, 0.0, p.height)
    sc = soft_confusion(seen, tgt, roi)
    whole = soft_confusion(seen * face, tgt, None)
    stencil = word_obj.shape.difference(fins_shape(fins)) if fins else word_obj.shape
    st = soft_confusion(seen, project_shape(cam, stencil), roi)
    oo = project_shape(cam, other_obj.shape.difference(word_obj.shape))
    leak_other = float((np.minimum(seen, oo) * roi).sum() / max((oo * roi).sum(), 1e-9))
    glyphs = {}
    for i, g in enumerate(word_obj.glyphs):
        gt = project_shape(cam, g.shape)
        glyphs[f"{i}:{g.char}"] = float((np.minimum(seen, gt)).sum() / max(gt.sum(), 1e-9))
    roi_box = text_roi(design)
    roi_crop = max(0.0, 1.0 - float(roi.sum()) / max(projected_area_px(cam, *roi_box), 1e-9))
    dark = roi * (1 - tgt)
    t = float((seen * tgt * roi).sum() / max((tgt * roi).sum(), 1e-9))
    l = float((seen * dark).sum() / max(dark.sum(), 1e-9))
    return {
        "precision": sc["precision"], "recall": sc["recall"], "iou": sc["iou"],
        "precision_stencil": st["precision"], "recall_stencil": st["recall"], "iou_stencil": st["iou"],
        "whole_face_precision": whole["precision"], "whole_face_recall": whole["recall"], "whole_face_iou": whole["iou"],
        "glyph_recall": glyphs, "min_glyph_recall": min(glyphs.values()),
        "throughput_in_letters": t, "leak_in_dark": l, "other_word_leak": leak_other,
        "open_fraction_roi": sc["open_fraction"], "contrast": (t - l) / (t + l) if t + l > 0 else 0.0,
        "roi_cropped_fraction": roi_crop,
    }
