"""Fast slice-stack visibility model (analysis only, never the printable part).

The opaque body is sampled on N planes Y = y_k.  On each plane the *free*
(through-cut) region of an aperture family is the family's front-plane mask
projected from its nominal eye and, when the family has an eye box, swept over
that box.  A pixel of a view is BRIGHT only if the straight ray from the eye
through that pixel crosses free space on every plane and then leaves the body:
the background is the ordinary surroundings, never a modelled light source.

The model is exact for the polyhedral channels it describes up to the raster
pitch (default 0.1 mm) and the slice spacing; final numbers quoted for release
come from ray casting the exported CAD mesh (verify.py), not from this module.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

from .optics import Eye, eye_position
from .raster import Grid, fill_polygons


# --------------------------------------------------------------------------
# body envelope
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Body:
    """Outer envelope of the part before any aperture is cut.

    Plate: x in [-length/2, length/2], y in [0, depth], z in [0, height].
    Foot : in FRONT of the plate, y in [-foot_depth, 0], a wedge whose top
           falls from foot_h_back (at the plate) to foot_h_front (nose).
    ``layers`` (optional) restricts opaque material to the listed y-intervals;
    between them only a perimeter frame of ``frame`` mm remains (used for the
    two-mask parallax-barrier candidate).
    """

    length: float = 203.2
    depth: float = 12.0
    height: float = 46.0
    foot_depth: float = 0.0
    foot_h_back: float = 0.0
    foot_h_front: float = 0.0
    layers: tuple[tuple[float, float], ...] | None = None
    frame: float = 3.0

    def envelope(self, grid: Grid, y: float) -> np.ndarray:
        m = np.zeros((grid.nz, grid.nx), np.uint8)
        x, z = grid.x, grid.z
        inx = (x >= -self.length / 2) & (x <= self.length / 2)
        if 0.0 <= y <= self.depth:
            inz = (z >= 0.0) & (z <= self.height)
            if self.layers is not None and not any(a <= y <= b for a, b in self.layers):
                f = self.frame
                inner_x = (x >= -self.length / 2 + f) & (x <= self.length / 2 - f)
                inner_z = (z >= f) & (z <= self.height - f)
                m[np.ix_(inz, inx)] = 1
                m[np.ix_(inner_z, inner_x)] = 0
            else:
                m[np.ix_(inz, inx)] = 1
        elif -self.foot_depth <= y < 0.0 and self.foot_depth > 0:
            t = (y + self.foot_depth) / self.foot_depth  # 0 at nose, 1 at plate
            h = self.foot_h_front + t * (self.foot_h_back - self.foot_h_front)
            inz = (z >= 0.0) & (z <= h)
            m[np.ix_(inz, inx)] = 1
        return m


# --------------------------------------------------------------------------
# aperture family
# --------------------------------------------------------------------------
@dataclass
class Family:
    """One set of through-cuts that share a nominal eye (one word).

    letters : shapely geometry on the front plane (x, z) -- the bright target.
    fins    : shapely geometry on the front plane, thin blades left standing
              inside the cuts; aligned to the nominal eye and NOT flared.
    eye     : nominal eye (az, el, dist) about ``ref``.
    box     : eye box as lateral eye displacements in mm at the nominal eye,
              (dx_min, dx_max, dz_min, dz_max), parallel to the plate plane.
              Cut walls are tangent to this box, so every eye inside it sees
              the full aperture (flat-top viewing zone).
    y_ref   : plane on which ``letters`` is defined (0 = front face).
    """

    name: str
    letters: object
    fins: object | None
    eye: Eye
    ref: tuple[float, float, float]
    box: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    y_ref: float = 0.0
    y_range: tuple[float, float] | None = None  # depth range where this family cuts
    # Relief (flare) volume is NOT cut where a dark ray of this family's own
    # eye could reach it through another family's aperture.  ``protect`` is the
    # set of eyes guarded that way, as a fraction of the eye box (0 = nominal
    # eye only, 1 = whole box); None disables the guard (plain flare).
    protect: float | None = 0.0

    _cache: dict = field(default_factory=dict, repr=False)

    def eye_pos(self) -> np.ndarray:
        return eye_position(self.eye, self.ref)

    def masks(self, grid: Grid):
        key = (grid.x0, grid.z0, grid.nx, grid.nz, grid.px)
        if key not in self._cache:
            lm = fill_polygons(grid, self.letters)
            fm = fill_polygons(grid, self.fins) if self.fins is not None and not self.fins.is_empty else None
            self._cache[key] = (lm, fm)
        return self._cache[key]

    def aperture_mask(self, grid: Grid) -> np.ndarray:
        """Front-plane openings of this family (letters minus blades), uint8."""
        lm, fm = self.masks(grid)
        if fm is None:
            return lm
        return (lm & (1 - fm)).astype(np.uint8)

    def nominal(self, grid: Grid, y: float) -> np.ndarray:
        """Mandatory free space on plane Y = y: the nominal eye's own bright rays."""
        if self.y_range is not None and not (self.y_range[0] - 1e-9 <= y <= self.y_range[1] + 1e-9):
            return np.zeros((grid.nz, grid.nx), np.uint8)
        e = self.eye_pos()
        s = (y - e[1]) / (self.y_ref - e[1])
        M = _affine_dst_to_src(grid, 1.0 / s, e[0], e[2])
        return cv2.warpAffine(self.aperture_mask(grid), M, (grid.nx, grid.nz),
                              flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP, borderValue=0)

    def free(self, grid: Grid, y: float, exposed: np.ndarray | None = None) -> np.ndarray:
        """Free-space mask of this family on plane Y = y (uint8).

        ``exposed`` is the front-plane mask of OTHER families' openings that
        are dark for this family; relief volume on this family's sight lines
        through those openings is left solid (see ``protect``).
        """
        if self.y_range is not None and not (self.y_range[0] - 1e-9 <= y <= self.y_range[1] + 1e-9):
            return np.zeros((grid.nz, grid.nx), np.uint8)
        lm, fm = self.masks(grid)
        e = self.eye_pos()
        s = (y - e[1]) / (self.y_ref - e[1])
        M = _affine_dst_to_src(grid, 1.0 / s, e[0], e[2])
        nominal = cv2.warpAffine(lm, M, (grid.nx, grid.nz), flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP, borderValue=0)
        k = (y - self.y_ref) / (self.y_ref - e[1])  # (y/|ey|): offset = k * eye displacement
        ox = sorted((k * self.box[0] / grid.px, k * self.box[1] / grid.px))
        oz = sorted((k * self.box[2] / grid.px, k * self.box[3] / grid.px))
        out = _dilate_offsets(nominal, ox, oz)
        if exposed is not None and self.protect is not None and out is not nominal:
            x = cv2.warpAffine(exposed, M, (grid.nx, grid.nz), flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP, borderValue=0)
            if self.protect > 0:
                x = _dilate_offsets(x, [self.protect * v for v in ox], [self.protect * v for v in oz])
            out = out.copy()
            out[(x > 0) & (nominal == 0)] = 0
        if fm is not None:
            f = cv2.warpAffine(fm, M, (grid.nx, grid.nz), flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP, borderValue=0)
            f = _dilate_offsets(f, (0.0, 0.0), oz)
            out[f > 0] = 0
        return out


def _affine_dst_to_src(grid: Grid, a: float, cx: float, cz: float) -> np.ndarray:
    """Pixel matrix for src_mm = c + a (dst_mm - c)  (scaling by ``a`` about c)."""
    tx = (1.0 - a) * (cx - grid.x0 - 0.5 * grid.px) / grid.px
    tz = (1.0 - a) * (cz - grid.z0 - 0.5 * grid.px) / grid.px
    return np.array([[a, 0.0, tx], [0.0, a, tz]], np.float64)


def _dilate_offsets(img: np.ndarray, ox, oz) -> np.ndarray:
    """dst(r) = max over integer offsets o in [ox] x [oz] of img(r + o)."""
    x_lo, x_hi = int(np.floor(min(ox[0], 0.0))), int(np.ceil(max(ox[1], 0.0)))
    z_lo, z_hi = int(np.floor(min(oz[0], 0.0))), int(np.ceil(max(oz[1], 0.0)))
    kx, kz = x_hi - x_lo + 1, z_hi - z_lo + 1
    if kx == 1 and kz == 1:
        return img
    kernel = np.ones((kz, kx), np.uint8)
    return cv2.dilate(img, kernel, anchor=(-x_lo, -z_lo), borderType=cv2.BORDER_CONSTANT, borderValue=0)


# --------------------------------------------------------------------------
# stack
# --------------------------------------------------------------------------
@dataclass
class Stack:
    grid: Grid
    ys: np.ndarray
    solid: np.ndarray  # (N, nz, nx) uint8, 1 = opaque black material
    body: Body
    mandatory: np.ndarray | None = None  # (N, nz, nx) uint8, 1 = on a nominal bright ray
    plugs: np.ndarray | None = None  # (N, nz, nx) uint8, relief volume re-filled by the leak guard

    @property
    def dy(self) -> float:
        return float(np.median(np.diff(self.ys))) if len(self.ys) > 1 else 0.0

    def volume(self) -> float:
        """Opaque volume in mm^3 (trapezoid rule over the slices)."""
        a = self.solid.reshape(len(self.ys), -1).sum(1) * self.grid.px**2
        return float(np.trapezoid(a, self.ys))

    def view(self, eye_pos: np.ndarray, out: Grid | None = None, y_img: float = 0.0) -> np.ndarray:
        """Boolean image on plane Y = y_img: True where the eye sees background."""
        g = self.grid
        out = out or g
        blocked = np.zeros((out.nz, out.nx), np.uint8)
        for y, sl in zip(self.ys, self.solid):
            s = (y - eye_pos[1]) / (y_img - eye_pos[1])
            # src pixel (in g) for each dst pixel (in out)
            ax = s * out.px / g.px
            tx = ((1 - s) * eye_pos[0] + s * (out.x0 + 0.5 * out.px) - g.x0 - 0.5 * g.px) / g.px
            tz = ((1 - s) * eye_pos[2] + s * (out.z0 + 0.5 * out.px) - g.z0 - 0.5 * g.px) / g.px
            M = np.array([[ax, 0, tx], [0, ax, tz]], np.float64)
            w = cv2.warpAffine(sl, M, (out.nx, out.nz), flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP, borderValue=0)
            np.maximum(blocked, w, out=blocked)
        return blocked == 0


def default_slices(body: Body, dy: float = 0.5) -> np.ndarray:
    n = max(2, int(round(body.depth / dy)) + 1)
    ys = list(np.linspace(0.0, body.depth, n))
    if body.foot_depth > 0:
        nf = max(2, int(round(body.foot_depth / (2 * dy))) + 1)
        ys = list(np.linspace(-body.foot_depth, -1e-6, nf)) + ys
    return np.asarray(ys, float)


def build_stack(body: Body, families: list[Family], grid: Grid, ys: np.ndarray | None = None, dy: float = 0.5) -> Stack:
    ys = default_slices(body, dy) if ys is None else np.asarray(ys, float)
    solid = np.zeros((len(ys), grid.nz, grid.nx), np.uint8)
    # openings of the other families that are dark for each family
    exposed = []
    for fam in families:
        lm, _ = fam.masks(grid)
        other = np.zeros_like(lm)
        for g in families:
            if g is not fam:
                other |= g.aperture_mask(grid)
        exposed.append((other & (1 - lm)).astype(np.uint8))
    mandatory = np.zeros_like(solid)
    for k, y in enumerate(ys):
        env = body.envelope(grid, float(y))
        if 0.0 <= y <= body.depth:
            for fam, ex in zip(families, exposed):
                env[fam.free(grid, float(y), ex) > 0] = 0
                mandatory[k] |= fam.nominal(grid, float(y))
        solid[k] = env
    return Stack(grid, ys, solid, body, mandatory)


def guard_leaks(stack: Stack, families: list[Family], eyes_per_family: list[list[np.ndarray]],
                rounds: int = 2, min_px: int = 2) -> Stack:
    """Inverse-visibility step: re-fill relief volume on leaking dark rays.

    For every guarded eye of every family, each ray that should be dark but
    reaches the background is traced back through the stack and every voxel
    on it that is NOT on a nominal bright ray of some family is made solid
    again.  Mandatory free space is never touched, so no intended bright ray
    of a nominal eye is ever blocked; only optional eye-box relief is given up
    and only where it would let the other word leak through.
    """
    g = stack.grid
    body = stack.body
    plugs = np.zeros_like(stack.solid) if stack.plugs is None else stack.plugs
    x, z = g.x, g.z
    face = np.zeros((g.nz, g.nx), bool)
    face[np.ix_((z > 0) & (z < body.height), (x > -body.length / 2) & (x < body.length / 2))] = True
    kern = np.ones((min_px, min_px), np.uint8)
    for _ in range(rounds):
        changed = 0
        for fam, eyes in zip(families, eyes_per_family):
            lm, _ = fam.masks(g)
            for e in eyes:
                seen = stack.view(e)
                leak = (seen & (lm == 0) & face).astype(np.uint8)
                # every dark ray that enters through the plate's front face;
                # single-pixel raster noise is ignored
                leak = cv2.morphologyEx(leak, cv2.MORPH_OPEN, kern)
                if not leak.any():
                    continue
                for k, y in enumerate(stack.ys):
                    if not (0.0 <= y <= body.depth):
                        continue
                    s = (y - e[1]) / (0.0 - e[1])
                    M = _affine_dst_to_src(g, 1.0 / s, e[0], e[2])
                    w = cv2.warpAffine(leak, M, (g.nx, g.nz), flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP, borderValue=0)
                    w = cv2.dilate(w, kern)
                    add = (w > 0) & (stack.mandatory[k] == 0) & (stack.solid[k] == 0) & (body.envelope(g, float(y)) > 0)
                    n = int(np.count_nonzero(add))
                    if n:
                        stack.solid[k][add] = 1
                        plugs[k][add] = 1
                        changed += n
        if not changed:
            break
    stack.plugs = plugs
    return stack


def plate_grid(body: Body, px: float = 0.1, pad_x=(18.0, 14.0), pad_z=(5.0, 7.0)) -> Grid:
    """Front-plane grid covering the plate plus room for oblique parallax."""
    return Grid.from_extent(
        (-body.length / 2 - pad_x[0], body.length / 2 + pad_x[1]),
        (-pad_z[0], body.height + pad_z[1]),
        px,
    )


def build_stack_from_tools(body: Body, pieces, grid: Grid, ys: np.ndarray | None = None, dy: float = 0.5) -> Stack:
    """Slice the real cutters: every plane gets the exact cutter cross-sections."""
    ys = default_slices(body, dy) if ys is None else np.asarray(ys, float)
    solid = np.zeros((len(ys), grid.nz, grid.nx), np.uint8)
    mandatory = np.zeros_like(solid)
    sh = 6
    for k, y in enumerate(ys):
        env = body.envelope(grid, float(y))
        if 0.0 <= y <= body.depth:
            free = np.zeros_like(env)
            for pc in pieces:
                pts = np.round(grid.to_px(pc.section(float(y))) * (1 << sh)).astype(np.int32)
                cv2.fillPoly(free, [pts], 1, lineType=cv2.LINE_8, shift=sh)
                ptn = np.round(grid.to_px(pc.nominal(float(y))) * (1 << sh)).astype(np.int32)
                cv2.fillPoly(mandatory[k], [ptn], 1, lineType=cv2.LINE_8, shift=sh)
            env[free > 0] = 0
        solid[k] = env
    return Stack(grid, ys, solid, body, mandatory)
