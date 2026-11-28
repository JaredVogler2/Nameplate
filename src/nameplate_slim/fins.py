"""Stencil fins: thin blades left standing inside the letter cuts.

Why they exist
--------------
A through-cut that is clear over a horizontal run longer than about
depth * (tan(phi_side) - tan(phi_front)) is see-through from BOTH views, so
long bars (E, L, R, D ...) would leak into the other word.  A blade aligned
with the cut's own sight line is seen edge-on by the intended viewer (a
hair line) but broadside by the other viewer, whom it blocks.  The same blades
tie letter counters (O, A, R, D) to the body, so there are no floating islands.

Placement rule (deterministic, per glyph)
-----------------------------------------
For every raster row, every clear run [a, b] longer than ``gap`` contributes
the window-start interval [a, b - gap].  The union S of those intervals is
clustered; a cluster [s_lo, s_hi] needs the smallest N for which N blades of
thickness t can be spaced so that no clear window of length ``gap`` survives:

    slack m = (N (gap + t) - (s_hi - s_lo)) / (N + 1)  >=  m_min
    c_1 = s_lo + gap - m + t/2,   c_{i+1} = c_i + gap + t - m

which divides the longest run of the cluster into equal parts.  A blade is
applied only to those vertical crossings of the glyph where it is needed and
always spans a crossing completely, so it is attached at both ends.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from .raster import Grid, fill_polygons
from .typography import Glyph, Word, iter_polygons


@dataclass
class Fin:
    glyph: str
    index: int  # glyph index in the word
    centre: float  # layout x (plate mm for the front word, as-seen mm for the side word)
    thickness: float
    z0: float
    z1: float
    reason: str  # "run" or "island"
    shape: object  # shapely polygon in layout coordinates


def _row_runs(row: np.ndarray):
    d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
    return np.flatnonzero(d == 1), np.flatnonzero(d == -1)


def _long_run_windows(mask: np.ndarray, grid: Grid, gap: float):
    """Union S of window-start intervals and, per row, the long runs."""
    ivs = []
    for r in range(mask.shape[0]):
        a, b = _row_runs(mask[r])
        for i0, i1 in zip(a, b):
            la, lb = grid.x0 + i0 * grid.px, grid.x0 + i1 * grid.px
            if lb - la > gap:
                ivs.append((la, lb - gap))
    if not ivs:
        return []
    ivs.sort()
    merged = [list(ivs[0])]
    for a, b in ivs[1:]:
        if a <= merged[-1][1] + 1e-9:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return [tuple(m) for m in merged]


def _fin_centres(s_lo: float, s_hi: float, gap: float, t: float, m_min: float):
    ext = s_hi - s_lo
    n = 1
    while (n * (gap + t) - ext) / (n + 1) < m_min:
        n += 1
        if n > 50:  # pragma: no cover
            raise RuntimeError("fin placement did not converge")
    m = (n * (gap + t) - ext) / (n + 1)
    c1 = s_lo + gap - m + t / 2
    return [c1 + i * (gap + t - m) for i in range(n)]


def _max_run_through(mask: np.ndarray, grid: Grid, x_lo: float, x_hi: float, z_lo: float, z_hi: float) -> float:
    """Longest clear run (mm) that passes through the strip [x_lo, x_hi] within rows z_lo..z_hi."""
    r0 = max(0, int(np.floor((z_lo - grid.z0) / grid.px)))
    r1 = min(mask.shape[0], int(np.ceil((z_hi - grid.z0) / grid.px)))
    c0 = int(np.floor((x_lo - grid.x0) / grid.px))
    c1 = int(np.ceil((x_hi - grid.x0) / grid.px))
    best = 0.0
    for r in range(r0, r1):
        a, b = _row_runs(mask[r])
        for i0, i1 in zip(a, b):
            if i0 < c1 and i1 > c0:
                best = max(best, (i1 - i0) * grid.px)
    return best


def _needed_rows(mask: np.ndarray, grid: Grid, x_lo: float, x_hi: float, z_lo: float, z_hi: float, gap: float,
                 join: float = 0.3) -> list[tuple[float, float]]:
    """Contiguous z-intervals inside [z_lo, z_hi] where the clear run through the strip exceeds ``gap``."""
    r0 = max(0, int(np.floor((z_lo - grid.z0) / grid.px)))
    r1 = min(mask.shape[0], int(np.ceil((z_hi - grid.z0) / grid.px)))
    c0 = int(np.floor((x_lo - grid.x0) / grid.px))
    c1 = int(np.ceil((x_hi - grid.x0) / grid.px))
    need = []
    for r in range(r0, r1):
        a, b = _row_runs(mask[r])
        hit = any(i0 < c1 and i1 > c0 and (i1 - i0) * grid.px > gap for i0, i1 in zip(a, b))
        need.append(hit)
    out, start, last = [], None, None
    for k, h in enumerate(need):
        if h:
            if start is None:
                start = k
            last = k
        elif start is not None and (k - last) * grid.px > join:
            out.append((grid.z0 + (r0 + start) * grid.px, grid.z0 + (r0 + last + 1) * grid.px))
            start = None
    if start is not None:
        out.append((grid.z0 + (r0 + start) * grid.px, grid.z0 + (r0 + last + 1) * grid.px))
    return out


def glyph_fins(
    glyph: Glyph,
    index: int,
    gap: float,
    t: float,
    m_min: float = 0.25,
    px: float = 0.05,
    overlap: float = 0.4,
    max_cross: float | None = None,
) -> list[Fin]:
    """Blades for one glyph.

    Pass 1 solves all rows together, so blades line up across the arms of a
    letter, and only places blades that cross a stroke completely.  Pass 2
    looks at what is still too long, band by band in height, and adds blades
    there -- clipped to the band when the strip would otherwise run lengthwise
    along a stem or diagonal (e.g. the crossbar of the A beside a leg).
    """
    shape = glyph.shape
    b = shape.bounds
    grid = Grid.from_extent((b[0] - 1.0, b[2] + 1.0), (b[1] - 1.0, b[3] + 1.0), px)
    mask = fill_polygons(grid, shape) > 0
    fins: list[Fin] = []

    def place(centres, band=None, clip=False):
        for c in sorted(centres):
            strip = box(c - t / 2, b[1] - 2.0, c + t / 2, b[3] + 2.0)
            for piece in iter_polygons(shape.intersection(strip)):
                pb = piece.bounds
                if pb[2] - pb[0] < 0.6 * t:
                    continue  # the strip only grazes this stroke
                if band is not None and (pb[3] < band[0] or pb[1] > band[1]):
                    continue
                cur = _current_mask(mask, grid, fins)
                if _max_run_through(cur, grid, c - t / 2, c + t / 2, pb[1], pb[3]) <= gap + 1e-6:
                    continue
                if max_cross is None or pb[3] - pb[1] <= max_cross:
                    fins.append(_make_fin(glyph, index, c, t, pb[1], pb[3], "run", overlap))
                elif clip:
                    lo, hi = (max(pb[1], band[0]), min(pb[3], band[1])) if band is not None else (pb[1], pb[3])
                    for z_a, z_b in _needed_rows(cur, grid, c - t / 2, c + t / 2, lo, hi, gap):
                        z_a, z_b, ends = _anchor(mask, grid, c, z_a, z_b, pb[1], pb[3])
                        if ends >= 1 and z_b - z_a <= max_cross:
                            fins.append(_make_fin(glyph, index, c, t, z_a, z_b, "run-clipped", overlap))

    centres: list[float] = []
    for s_lo, s_hi in _long_run_windows(mask, grid, gap):
        centres += _fin_centres(s_lo, s_hi, gap, t, m_min)
    place(centres)
    for _ in range(2):
        cur = _current_mask(mask, grid, fins)
        bands = _long_bands(cur, grid, gap)
        if not bands:
            break
        for z0, z1 in bands:
            r0, r1 = int((z0 - grid.z0) / grid.px), int(np.ceil((z1 - grid.z0) / grid.px))
            sub = np.zeros_like(cur)
            sub[r0:r1] = cur[r0:r1]
            cs: list[float] = []
            for s_lo, s_hi in _long_run_windows(sub, grid, gap):
                cs += _fin_centres(s_lo, s_hi, gap, t, m_min)
            place(cs, band=(z0, z1), clip=True)
    # counters that are still islands get tied with one extra blade above and below them
    fins += _tie_islands(glyph, index, fins, t, overlap)
    return fins


def _current_mask(mask: np.ndarray, grid: Grid, fins: list[Fin]) -> np.ndarray:
    cur = mask.copy()
    for f in fins:
        fb = f.shape.bounds
        c0, c1 = int(round((fb[0] - grid.x0) / grid.px)), int(round((fb[2] - grid.x0) / grid.px))
        r0, r1 = int(np.floor((fb[1] - grid.z0) / grid.px)), int(np.ceil((fb[3] - grid.z0) / grid.px))
        cur[max(r0, 0):r1, max(c0, 0):c1] = False
    return cur


def _long_bands(mask: np.ndarray, grid: Grid, gap: float, join: float = 0.3) -> list[tuple[float, float]]:
    """Height bands whose rows still contain a clear run longer than ``gap``."""
    rows = []
    for r in range(mask.shape[0]):
        a, e = _row_runs(mask[r])
        rows.append(len(a) > 0 and (e - a).max() * grid.px > gap)
    out, start, last = [], None, None
    for k, h in enumerate(rows):
        if h:
            start = k if start is None else start
            last = k
        elif start is not None and (k - last) * grid.px > join:
            out.append((grid.z0 + start * grid.px, grid.z0 + (last + 1) * grid.px))
            start = None
    if start is not None:
        out.append((grid.z0 + start * grid.px, grid.z0 + (last + 1) * grid.px))
    return out


def _anchor(mask: np.ndarray, grid: Grid, c: float, z_a: float, z_b: float, z_lo: float, z_hi: float, reach: float = 3.0):
    """Grow a clipped blade to the nearest solid above/below (within ``reach``); count anchored ends."""
    col = int(round((c - grid.x0) / grid.px))
    ends = 0

    def solid(z):
        r = int((z - grid.z0) / grid.px)
        return r < 0 or r >= mask.shape[0] or not mask[r, col]

    z = z_a
    while z > z_a - reach and not solid(z - grid.px):
        z -= grid.px
    if solid(z - grid.px):
        z_a, ends = z, ends + 1
    z = z_b
    while z < z_b + reach and not solid(z + grid.px):
        z += grid.px
    if solid(z + grid.px):
        z_b, ends = z, ends + 1
    return z_a, z_b, ends


def _make_fin(glyph: Glyph, index: int, c: float, t: float, z0: float, z1: float, reason: str, overlap: float) -> Fin:
    shp = box(c - t / 2, z0 - overlap, c + t / 2, z1 + overlap)
    return Fin(glyph.char, index, float(c), float(t), float(z0), float(z1), reason, shp)


def _tie_islands(glyph: Glyph, index: int, fins: list[Fin], t: float, overlap: float) -> list[Fin]:
    extra: list[Fin] = []
    for _ in range(4):
        cut = unary_union([f.shape for f in fins + extra]) if (fins or extra) else None
        rem = glyph.shape.difference(cut) if cut is not None else glyph.shape
        holes = [Polygon(r) for p in iter_polygons(rem) for r in p.interiors]
        holes = [h for h in holes if h.area > 0.5]
        if not holes:
            break
        for h in holes:
            cx = h.centroid.x
            hb = h.bounds
            gb = glyph.shape.bounds
            # blade through the stroke directly above the counter and the one below it
            for z_a, z_b in ((hb[3], gb[3] + 1.0), (gb[1] - 1.0, hb[1])):
                seg = LineString([(cx, z_a), (cx, z_b)]).intersection(glyph.shape)
                parts = [g for g in getattr(seg, "geoms", [seg]) if not g.is_empty and g.length > 0.2]
                if not parts:
                    continue
                # nearest stroke crossing to the counter
                key = (lambda g: g.bounds[1]) if z_a == hb[3] else (lambda g: -g.bounds[3])
                part = min(parts, key=key)
                extra.append(_make_fin(glyph, index, cx, t, part.bounds[1], part.bounds[3], "island", overlap))
    return extra


def word_fins(word: Word, gap: float, t: float, **kw) -> list[Fin]:
    out: list[Fin] = []
    for i, g in enumerate(word.glyphs):
        out += glyph_fins(g, i, gap, t, **kw)
    return out


def fins_shape(fins: list[Fin]):
    return unary_union([f.shape for f in fins]) if fins else None


def map_fins_x(fins: list[Fin], x_of_s, t_normal_to_x):
    """Map as-seen blades onto the plate.  ``x_of_s`` maps s -> front-plane x.

    The blade keeps its as-seen thickness: its two faces are the images of the
    two as-seen edges, so on the plate it is wider by the local stretch.
    """
    out = []
    for f in fins:
        xa = float(x_of_s(np.array([f.centre - f.thickness / 2]))[0])
        xb = float(x_of_s(np.array([f.centre + f.thickness / 2]))[0])
        b = f.shape.bounds
        shp = box(xa, b[1], xb, b[3])
        out.append(Fin(f.glyph, f.index, 0.5 * (xa + xb), xb - xa, f.z0, f.z1, f.reason, shp))
    return out


def max_clear_run(shape, fins, px: float = 0.05) -> float:
    """Longest horizontal clear run of ``shape`` minus the blades, in mm."""
    rem = shape.difference(fins_shape(fins)) if fins else shape
    b = rem.bounds
    grid = Grid.from_extent((b[0] - 1.0, b[2] + 1.0), (b[1] - 1.0, b[3] + 1.0), px)
    m = fill_polygons(grid, rem) > 0
    best = 0
    for r in range(m.shape[0]):
        a, e = _row_runs(m[r])
        if len(a):
            best = max(best, int((e - a).max()))
    return best * px
