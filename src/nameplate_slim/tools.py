"""Channel cutters: the single geometric source for simulation AND CadQuery.

Each letter opening ("cell" = glyph minus its blades) is one simple polygon P
on the front face (y = 0).  Its cutter is the ruled solid between P and a back
polygon B with the same vertex order (one cutter per opening, so cutters of
one word never overlap each other):

    B_i = N(P_i) + lambda_i * S_i

N   projects the vertex from the family's nominal eye onto the back plane, so
    walls built from N alone are exactly tangent to the nominal sight lines.
S   is the eye-box relief.  A vertex whose edges face down is a FLOOR vertex
    and drops; one whose edges face up is a CEILING vertex and rises; so every
    eye in the elevation range sees the full opening.  Vertices on letter
    edges that face left / right open by the azimuth range.  Blade faces get
    no azimuth relief (they must stay full-depth to block the other view).
lambda in [0, 1] limits the relief by local clearance, measured on the front
    face in the family's own sight-line coordinates, so that
      * relief never reaches a sight line that enters through an opening of
        the OTHER word (that would let the other word's cut leak light), and
      * a wall of at least ``t_wall`` survives between neighbouring cuts and
        between two arms of the same cut (a letter counter keeps its body).
A final projection removes any part of a shift that points into an adjacent
edge, so relief can only ever move a wall outward.

Because the solid is ruled vertex-to-vertex, its cross-section at any depth y
is the polygon with linearly interpolated vertices; stack.py rasterises
exactly those polygons and cad.py lofts exactly those two polygons.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from shapely import STRtree, segmentize
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from .typography import iter_polygons


@dataclass
class ToolPiece:
    family: str
    glyph: str
    glyph_index: int
    cell: int
    front: np.ndarray  # (N, 2) x, z at y = 0, counter-clockwise
    shift: np.ndarray  # (N, 2) relief displacement at y = depth, mm
    eye: np.ndarray  # nominal eye position (3,)
    depth: float
    kind: np.ndarray = field(default=None)  # per-vertex: 0 floor chain, 1 ceiling chain
    lam: np.ndarray = field(default=None)  # (N, 2) clearance factors actually applied

    y_relief: float = 0.05  # relief starts this far behind the front face: the lip itself is exact

    def nominal(self, y: float) -> np.ndarray:
        s = (y - self.eye[1]) / (0.0 - self.eye[1])
        c = np.array([self.eye[0], self.eye[2]])
        return c + s * (self.front - c)

    def relief_factor(self, y: float) -> float:
        return max(0.0, (y - self.y_relief) / (self.depth - self.y_relief))

    def section(self, y: float) -> np.ndarray:
        """Cutter cross-section on plane Y = y.

        Ahead of ``y_relief`` the cutter is the nominal sight-line cone only;
        behind it the relief grows linearly and reaches ``shift`` at the back
        face (and keeps growing linearly just beyond it).
        """
        return self.nominal(y) + self.relief_factor(y) * self.shift

    def polygon(self, y: float) -> Polygon:
        return Polygon(self.section(y))


# --------------------------------------------------------------------------
# polygon conditioning
# --------------------------------------------------------------------------
def _ring(poly: Polygon) -> np.ndarray:
    p = orient(poly, 1.0)
    a = np.asarray(p.exterior.coords)[:-1]
    keep = np.ones(len(a), bool)
    d = np.linalg.norm(a - np.roll(a, 1, axis=0), axis=1)
    keep[d < 1e-6] = False
    return a[keep]


def _remove_holes(poly: Polygon, overlap: float = 0.05) -> list[Polygon]:
    """Split a polygon with holes into hole-free pieces by vertical cuts through the holes."""
    if not poly.interiors:
        return [poly]
    b = poly.bounds
    x = Polygon(poly.interiors[0]).centroid.x
    out = []
    for lo, hi in ((b[0] - 1.0, x + overlap), (x - overlap, b[2] + 1.0)):
        for part in iter_polygons(poly.intersection(box(lo, b[1] - 1.0, hi, b[3] + 1.0))):
            if part.area > 1e-4:
                out += _remove_holes(part, overlap)
    return out


def _normals(a: np.ndarray):
    """Outward unit normals of the edges (i -> i+1) of a CCW ring and per-vertex means."""
    d = np.roll(a, -1, axis=0) - a
    ln = np.linalg.norm(d, axis=1)
    ln[ln == 0] = 1.0
    ne = np.stack([d[:, 1], -d[:, 0]], 1) / ln[:, None]
    nv = ne + np.roll(ne, 1, axis=0)
    l2 = np.linalg.norm(nv, axis=1)
    l2[l2 == 0] = 1.0
    return ne, nv / l2[:, None]


# --------------------------------------------------------------------------
# relief and clearance
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Relief:
    """Relief magnitudes at the back plane, mm (all >= 0)."""

    floor: float
    ceil: float
    left: float
    right: float


def relief_from_box(eye: np.ndarray, depth: float, box4) -> Relief:
    """Eye box (dx_min, dx_max, dz_min, dz_max) of eye displacements -> wall relief."""
    k = depth / (0.0 - eye[1])
    return Relief(floor=k * max(box4[3], 0.0), ceil=k * max(-box4[2], 0.0),
                  left=k * max(box4[1], 0.0), right=k * max(-box4[0], 0.0))


def _first_hit(tree: STRtree, geoms: list, origin: np.ndarray, direction: np.ndarray, reach: float) -> float:
    """Distance from ``origin`` along ``direction`` to the first obstacle, capped at ``reach``."""
    if reach <= 0:
        return reach
    start = origin + 1e-4 * direction
    line = LineString([start, origin + reach * direction])
    best = reach
    for idx in tree.query(line):
        inter = geoms[idx].intersection(line)
        if inter.is_empty:
            continue
        d = Point(start).distance(inter)
        if d < best:
            best = d
    return best


def build_family_tools(
    name: str,
    glyph_cells: list[tuple[str, int, Polygon]],
    fins_union,
    eye: np.ndarray,
    depth: float,
    relief: Relief,
    other_openings,
    walk_budget=None,
    t_clear: float = 0.8,
    t_wall: float = 1.2,
    max_seg: float = 1.0,
    az_ramp: float = 0.35,
    taper: float = 1.0,
) -> list[ToolPiece]:
    """Cutters for one word.

    glyph_cells   (glyph char, glyph index, cell polygon on the front face)
    fins_union    union of this family's blades on the front face (or None)
    other_openings shapely geometry: openings of the other word on the front face
    walk_budget   optional callable x -> largest clear width (mm on plate) that
                  the other view's sight line still cannot cross within ``depth``;
                  azimuth relief on the leak side is trimmed to respect it.
    """
    cells = [c for _, _, c in glyph_cells]
    own_all = unary_union(cells) if cells else Polygon()
    # openings of the other word that are dark for this word
    foreign = other_openings.difference(own_all) if other_openings is not None and not other_openings.is_empty else Polygon()
    foreign_parts = iter_polygons(foreign)
    f_tree = STRtree(foreign_parts) if foreign_parts else None
    c_tree = STRtree(cells) if cells else None
    fin_bound = fins_union.boundary if fins_union is not None and not fins_union.is_empty else None

    pieces: list[ToolPiece] = []
    for ci, (gch, gi, cell) in enumerate(glyph_cells):
        cell_d = segmentize(cell.simplify(0.004), max_seg)
        for part in _remove_holes(cell_d):  # an opening that still encloses an island is cut open first
            a = _ring(part)
            if len(a) < 3:
                continue
            ne, nv = _normals(a)
            kind = _classify(ne)
            n = len(a)
            on_fin = np.zeros(n, bool)
            if fin_bound is not None:
                on_fin = np.array([fin_bound.distance(Point(p)) < 2e-3 for p in a])
            mag = np.zeros((n, 2))  # allowed relief magnitude (x, z)
            sgn = np.zeros((n, 2))
            want_v = np.zeros((n, 2))
            for i in range(n):
                p = a[i]
                # ---- vertical relief: floors drop, ceilings rise -------------
                if kind[i] == FLOOR:
                    want, dirz, opp = relief.floor, np.array([0.0, -1.0]), relief.ceil
                elif kind[i] == CEILING:
                    want, dirz, opp = relief.ceil, np.array([0.0, 1.0]), relief.floor
                else:
                    want, dirz, opp = 0.0, np.array([0.0, 0.0]), 0.0
                allow = want
                if want > 0:
                    reach = want + opp + t_wall + t_clear + 0.5
                    if f_tree is not None:
                        d = _first_hit(f_tree, foreign_parts, p, dirz, reach)
                        allow = min(allow, max(0.0, d - t_clear))
                    d = _hit_cells(c_tree, cells, p, dirz, reach)
                    if d < reach:
                        allow = min(allow, max(0.0, (d - t_wall) * want / (want + opp)))
                mag[i, 1], sgn[i, 1], want_v[i, 1] = allow, dirz[1], want
                # ---- azimuth relief: only on letter edges ---------------------
                nx = nv[i, 0]
                if on_fin[i] or abs(nx) < 1e-3:
                    continue
                w = min(1.0, abs(nx) / az_ramp)
                if nx < 0:
                    want, dirx, opp = relief.left * w, np.array([-1.0, 0.0]), relief.right
                else:
                    want, dirx, opp = relief.right * w, np.array([1.0, 0.0]), relief.left
                if want <= 0:
                    continue
                allow = want
                reach = want + opp + t_wall + t_clear + 0.5
                if f_tree is not None:
                    d = _first_hit(f_tree, foreign_parts, p, dirx, reach)
                    allow = min(allow, max(0.0, d - t_clear))
                d = _hit_cells(c_tree, cells, p, dirx, reach)
                if d < reach:
                    allow = min(allow, max(0.0, (d - t_wall) * want / (want + opp)))
                if walk_budget is not None:
                    side = walk_budget(name, p, cell)
                    if side is not None and np.sign(nx) == side[0]:
                        allow = min(allow, max(0.0, side[1]))
                mag[i, 0], sgn[i, 0], want_v[i, 0] = allow, dirx[0], want
            shift = feasible_relief(sgn * mag, a, ne, kind, taper)
            with np.errstate(divide="ignore", invalid="ignore"):
                lam = np.where(want_v > 0, np.abs(shift) / want_v, 1.0)
            piece = ToolPiece(name, gch, gi, ci, a, shift, np.asarray(eye, float), float(depth), kind, lam)
            _untangle(piece)
            pieces.append(piece)
    return pieces


FLOOR, CEILING, NEUTRAL = 0, 1, 2


def _classify(ne: np.ndarray, tol: float = 1e-6) -> np.ndarray:
    """Role of every vertex from the outward normals of its two edges.

    FLOOR    both edges face down (or one is vertical): the wall below the opening
    CEILING  both edges face up   (or one is vertical): the wall above it
    NEUTRAL  one edge faces down and the other up (the side tip of a round
             stroke) or both are vertical: no vertical relief there
    """
    nz_b = ne[:, 1]
    nz_a = np.roll(ne[:, 1], 1)
    down = (nz_a < -tol) | (nz_b < -tol)
    up = (nz_a > tol) | (nz_b > tol)
    kind = np.full(len(ne), NEUTRAL, int)
    kind[down & ~up] = FLOOR
    kind[up & ~down] = CEILING
    return kind


def _hit_cells(tree, cells, p, direction, reach) -> float:
    """Distance from boundary point ``p`` going OUT along ``direction`` to the next opening of this word.

    The opening the point belongs to counts too: a ray leaving one arm of a
    round letter re-enters the same opening across the counter, and the
    counter must keep a wall just like the material between two letters.
    """
    if tree is None:
        return reach
    start = p + 2e-3 * direction
    line = LineString([start, p + reach * direction])
    best = reach
    for idx in tree.query(line):
        inter = cells[idx].intersection(line)
        if inter.is_empty:
            continue
        d = Point(start).distance(inter)
        if d < best:
            best = d
    return best


def feasible_relief(shift: np.ndarray, pts: np.ndarray, ne: np.ndarray, kind: np.ndarray | None = None,
                    taper: float = 1.0, shorten: float = 0.45, rounds: int = 12) -> np.ndarray:
    """Make a per-vertex relief field safe to loft.  Every step only REDUCES relief.

    a. Smoothness: the size of the x-relief (and of the z-relief, among vertices
       of the same role) may change by at most ``taper`` mm per mm of outline,
       so relieved walls have no spikes.
    b. No collapsing edge: the two ends of an edge may approach each other by
       at most ``shorten`` of its length.  An edge that shrank to a point or
       reversed between front and back would make a pinched wall, which breaks
       boolean operations; stretching an edge is harmless.
    c. Outwardness: a shift component that points into either adjacent edge is
       removed, so a relieved wall never crosses inside the nominal sight
       lines that the un-relieved wall is tangent to.
    """
    s = shift.astype(float).copy()
    n = len(s)
    nxt = (np.arange(n) + 1) % n
    e = np.roll(pts, -1, axis=0) - pts  # edge i -> i+1
    seg = np.linalg.norm(e, axis=1)
    eh = e / np.maximum(seg, 1e-12)[:, None]
    n_prev = np.roll(ne, 1, axis=0)
    for _ in range(rounds):
        before = s.copy()
        # a. magnitude taper per Cartesian component
        for k in (0, 1):
            v = s[:, k]
            for _pass in range(3):
                changed = False
                for order in (range(n), range(n - 1, -1, -1)):
                    for i in order:
                        j = nxt[i]
                        if k == 1 and kind is not None and kind[i] != kind[j]:
                            continue
                        if v[i] * v[j] < 0:
                            continue  # opposite directions: handled by rule b
                        lim = taper * seg[i]
                        if abs(v[i]) > abs(v[j]) + lim:
                            v[i] = np.sign(v[i]) * (abs(v[j]) + lim); changed = True
                        elif abs(v[j]) > abs(v[i]) + lim:
                            v[j] = np.sign(v[j]) * (abs(v[i]) + lim); changed = True
                if not changed:
                    break
        # b. an edge may shorten by at most ``shorten`` of its length
        for _pass in range(3):
            changed = False
            for i in range(n):
                j = nxt[i]
                pi, pj = float(s[i] @ eh[i]), float(s[j] @ eh[i])
                approach = max(pi, 0.0) - min(pj, 0.0)
                if approach <= 0:
                    continue
                apart = max(pj, 0.0) - min(pi, 0.0)
                g = (apart + shorten * seg[i]) / approach
                if g < 1.0 - 1e-12:
                    if pi > 0:
                        s[i] *= g
                    if pj < 0:
                        s[j] *= g
                    changed = True
            if not changed:
                break
        # c. no inward component
        for nrm in (ne, n_prev):
            for k in (0, 1):
                comp = np.zeros_like(s)
                comp[:, k] = s[:, k]
                s[np.einsum("ij,ij->i", comp, nrm) < -1e-9, k] = 0.0
        if np.allclose(s, before, atol=1e-9):
            break
    return s


def edges_keep_direction(piece: "ToolPiece", min_fraction: float = 0.25) -> bool:
    """True if every outline edge keeps its direction (and >= 25 % of its length) from front to back."""
    f = piece.front
    ef = np.roll(f, -1, axis=0) - f
    for y in (piece.depth, piece.depth + 1.0):
        b = piece.section(y)
        eb = np.roll(b, -1, axis=0) - b
        if np.any(np.einsum("ij,ij->i", ef, eb) < min_fraction * np.einsum("ij,ij->i", ef, ef)):
            return False
    return True


def sections_valid(piece: ToolPiece, extra: float = 1.0) -> bool:
    """True if the cutter is a clean ruled solid: simple cross-sections from the lip to
    beyond the back face and no outline edge that collapses or reverses on the way."""
    for y in (0.25 * piece.depth, 0.5 * piece.depth, 0.75 * piece.depth, piece.depth, piece.depth + extra):
        poly = Polygon(piece.section(y))
        if not (poly.is_valid and poly.area > 0):
            return False
    return edges_keep_direction(piece)


def _untangle(piece: ToolPiece, tries: int = 6) -> None:
    """Reduce relief until every cross-section is a valid simple polygon."""
    for _ in range(tries):
        if sections_valid(piece):
            return
        piece.shift[:, 0] *= 0.5
        piece.lam[:, 0] *= 0.5
    piece.shift[:, 0] = 0.0
    piece.lam[:, 0] = 0.0
    for _ in range(tries):
        if sections_valid(piece):
            return
        piece.shift[:, 1] *= 0.5
        piece.lam[:, 1] *= 0.5
    piece.shift[:] = 0.0
    piece.lam[:] = 0.0


# --------------------------------------------------------------------------
# assembly for a design
# --------------------------------------------------------------------------
def glyph_cells(word, fins) -> list[tuple[str, int, Polygon]]:
    """Cells of every glyph of ``word`` after removing that glyph's blades."""
    out = []
    for gi, g in enumerate(word.glyphs):
        mine = [f.shape for f in fins if f.index == gi]
        shp = g.shape.difference(unary_union(mine)) if mine else g.shape
        for poly in iter_polygons(shp):
            if poly.area > 0.05:
                out.append((g.char, gi, poly))
    return out


def clamp_to_body(pieces: list[ToolPiece], length: float, height: float, back_margin: float,
                  z_min_back: float, z_max_back: float) -> None:
    """Keep the back openings inside the frame (minimum rail / post thickness)."""
    for pc in pieces:
        b = pc.section(pc.depth)
        nom = pc.nominal(pc.depth)
        # never pull a wall inside its nominal sight line: only relief is clamped
        lo_x = np.minimum(nom[:, 0], -length / 2 + back_margin)
        hi_x = np.maximum(nom[:, 0], length / 2 - back_margin)
        lo_z = np.minimum(nom[:, 1], z_min_back)
        hi_z = np.maximum(nom[:, 1], z_max_back)
        pc.shift[:, 0] = np.clip(b[:, 0], lo_x, hi_x) - nom[:, 0]
        pc.shift[:, 1] = np.clip(b[:, 1], lo_z, hi_z) - nom[:, 1]
        # clamping changes single components, so smoothness / outwardness are restored
        # afterwards (reduction only, so the clamp itself is never violated)
        ne, _ = _normals(pc.front)
        pc.shift[:] = feasible_relief(pc.shift, pc.front, ne, pc.kind)
        _untangle(pc)
