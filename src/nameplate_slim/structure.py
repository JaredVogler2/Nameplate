"""Structural checks on the slice-stack model: connectivity, loose fragments.

These are analysis aids used while designing.  The release numbers for the
part itself (solid count, volume, centre of mass) come from the CadQuery BRep.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from scipy import ndimage

from .stack import Stack


@dataclass
class Fragment:
    label: int
    volume: float  # mm^3
    bbox: tuple  # (x0, x1, y0, y1, z0, z1) mm
    touches_back: bool
    touches_front: bool


def robust_solid(stack: Stack, min_neck: float = 0.0) -> np.ndarray:
    """Solid voxels, optionally with necks thinner than ``min_neck`` (in x/z) removed."""
    solid = stack.solid.astype(bool)
    if min_neck > 0:
        k = max(1, int(round(min_neck / stack.grid.px)))
        ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        solid = np.stack([cv2.morphologyEx(s.astype(np.uint8), cv2.MORPH_OPEN, ker) > 0 for s in solid])
    return solid


def components(stack: Stack, min_neck: float = 0.0):
    """Label 6-connected solid components.  Returns (labels, main_label, fragments)."""
    solid = robust_solid(stack, min_neck)
    lab, n = ndimage.label(solid)
    if n == 0:
        return lab, 0, []
    g = stack.grid
    dy = np.gradient(stack.ys) if len(stack.ys) > 1 else np.array([1.0])
    counts = np.zeros(n + 1)
    for k in range(lab.shape[0]):
        counts += np.bincount(lab[k].ravel(), minlength=n + 1) * g.px**2 * dy[k]
    counts[0] = 0
    main = int(np.argmax(counts))
    frags = []
    objs = ndimage.find_objects(lab)
    plate = np.flatnonzero((stack.ys >= 0) & (stack.ys <= stack.body.depth))
    for i, sl in enumerate(objs, start=1):
        if i == main or sl is None:
            continue
        ky, kz, kx = sl
        frags.append(Fragment(
            i, float(counts[i]),
            (g.x0 + kx.start * g.px, g.x0 + kx.stop * g.px, float(stack.ys[ky.start]), float(stack.ys[ky.stop - 1]),
             g.z0 + kz.start * g.px, g.z0 + kz.stop * g.px),
            touches_back=bool(ky.stop - 1 >= plate[-1]), touches_front=bool(ky.start <= plate[0]),
        ))
    frags.sort(key=lambda f: -f.volume)
    return lab, main, frags


def prune_loose(stack: Stack, min_neck: float = 0.0) -> tuple[Stack, list[Fragment]]:
    """Delete every solid component that is not part of the main body (in place)."""
    lab, main, frags = components(stack, min_neck)
    if frags:
        stack.solid[(lab != main) & (lab != 0)] = 0
    return stack, frags


# --------------------------------------------------------------------------
# layer-by-layer printability (support-free FDM)
# --------------------------------------------------------------------------
@dataclass
class PrintReport:
    orientation: str
    unsupported_volume: float  # mm^3 of layer islands that start in mid-air
    unsupported_islands: list  # (y, area mm^2, x, z) of each island start
    overhang_volume: float  # mm^3 printed beyond the allowed overhang but attached in-layer
    max_bridge: float  # mm, longest in-layer distance from an overhanging pixel to supported material
    bridges: list  # (y, x, z, span mm) for the worst bridges


def print_report(stack: Stack, orientation: str = "back_down", overhang_deg: float = 50.0,
                 min_island: float = 0.15) -> PrintReport:
    """Support check for printing flat, layers stacked along Y.

    orientation "back_down": the BACK face (y = depth) lies on the bed and the
    front face is printed last; "front_down" is the reverse.  A layer island
    is material with nothing under it and no in-layer attachment to supported
    material; an overhang/bridge is attached in-layer but reaches further than
    tan(overhang_deg) per layer over the layer below.
    """
    g = stack.grid
    body = stack.body
    idx = [k for k, y in enumerate(stack.ys) if 0.0 <= y <= body.depth]
    foot = [k for k, y in enumerate(stack.ys) if y < 0.0]
    order = idx[::-1] + foot[::-1] if orientation == "back_down" else idx
    dy = abs(float(np.median(np.diff(stack.ys[idx])))) if len(idx) > 1 else 0.25
    r = max(1, int(round(dy * np.tan(np.radians(overhang_deg)) / g.px)))
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    unsup_vol = over_vol = 0.0
    islands, bridges = [], []
    max_bridge = 0.0
    prev = None
    for k in order:
        cur = stack.solid[k]
        if prev is None:
            prev = cur
            continue
        reach = cv2.dilate(prev, ker)
        over = (cur > 0) & (reach == 0)
        if over.any():
            n, lab, stats, cent = cv2.connectedComponentsWithStats(cur, connectivity=4)
            sup = np.zeros(n, bool)
            sup[np.unique(lab[(cur > 0) & (reach > 0)])] = True
            for i in range(1, n):
                if not sup[i]:
                    a = stats[i, cv2.CC_STAT_AREA] * g.px**2
                    if a >= min_island:
                        unsup_vol += a * dy
                        islands.append((float(stack.ys[k]), float(a), g.x0 + cent[i][0] * g.px, g.z0 + cent[i][1] * g.px))
            attached = over & sup[lab]
            if attached.any():
                over_vol += np.count_nonzero(attached) * g.px**2 * dy
                # in-layer distance from supported material ~ half the bridge span
                dist = cv2.distanceTransform((~((cur > 0) & (reach > 0))).astype(np.uint8), cv2.DIST_L2, 3)
                d = dist * attached
                m = float(d.max()) * g.px
                if m > 1.0:
                    j, i = np.unravel_index(int(np.argmax(d)), d.shape)
                    bridges.append((float(stack.ys[k]), g.x0 + i * g.px, g.z0 + j * g.px, 2 * m))
                max_bridge = max(max_bridge, 2 * m)
        prev = cur
    bridges.sort(key=lambda b: -b[3])
    return PrintReport(orientation, unsup_vol, islands, over_vol, max_bridge, bridges[:20])


# --------------------------------------------------------------------------
# overhang profile of a mesh (exact, from the triangles)
# --------------------------------------------------------------------------
OVERHANG_BINS = (0.0, 30.0, 40.0, 45.0, 50.0, 55.0, 60.0, 70.0, 80.0, 90.0)


def overhang_profile(mesh, up=(0.0, 0.0, 1.0), bed_tol: float = 0.02) -> dict:
    """Downward-facing surface area of a mesh by its lean from the build direction.

    ``up`` is the build direction in the mesh's own frame.  A face counts when
    its normal points downwards (against ``up``) and it is not on the bed
    plane.  Lean = 0 for a vertical wall, 90 for a flat ceiling, so the
    classic "45 degree rule" is the 45-degree bin edge.
    """
    up = np.asarray(up, float) / np.linalg.norm(up)
    n = mesh.face_normals
    a = mesh.area_faces
    h = mesh.triangles_center @ up
    down = (n @ up < -1e-6) & (h > h.min() + bed_tol)
    lean = np.degrees(np.arcsin(np.clip(-(n[down] @ up), 0.0, 1.0)))
    hist, _ = np.histogram(lean, bins=OVERHANG_BINS, weights=a[down])
    return {
        "build_direction": up.tolist(),
        "area_mm2_by_lean_deg": {f"{OVERHANG_BINS[i]:g}-{OVERHANG_BINS[i + 1]:g}": float(v) for i, v in enumerate(hist)},
        "area_mm2_leaning_more_than": {f"{t:g}": float(a[down][lean > t].sum()) for t in (45.0, 50.0, 55.0, 60.0, 70.0)},
        "downward_facing_area_mm2": float(a[down].sum()),
    }
