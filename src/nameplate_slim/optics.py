"""Viewing geometry: eye points, perspective maps and the anamorphic layout law.

Frame: X length, Y depth (front face y = 0, viewer at -Y), Z up, right-handed.
Azimuth is measured from the front normal towards +X (the viewer's own right
when facing the plate), elevation upward from the horizontal.  Radians inside.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Eye:
    """A pin-hole eye/camera position expressed relative to a reference point."""

    az: float  # rad, 0 = straight ahead, + = viewer moved to plate's +X side
    el: float  # rad, + = eye above the reference point
    dist: float  # mm, straight-line distance eye -> reference point (inf = orthographic)

    def position(self, ref) -> np.ndarray:
        ref = np.asarray(ref, float)
        if not np.isfinite(self.dist):
            raise ValueError("orthographic eye has no finite position")
        d = self.direction_to_eye()
        return ref + self.dist * d

    def direction_to_eye(self) -> np.ndarray:
        """Unit vector from the plate towards the eye."""
        ce = np.cos(self.el)
        return np.array([np.sin(self.az) * ce, -np.cos(self.az) * ce, np.sin(self.el)])

    def view_dir(self) -> np.ndarray:
        """Unit vector along the line of sight (eye -> plate)."""
        return -self.direction_to_eye()

    def right_axis(self) -> np.ndarray:
        """Viewer's right-hand image axis (horizontal)."""
        return np.array([np.cos(self.az), np.sin(self.az), 0.0])

    def up_axis(self) -> np.ndarray:
        return np.cross(self.right_axis(), self.view_dir())

    def with_(self, **kw) -> "Eye":
        d = dict(az=self.az, el=self.el, dist=self.dist)
        d.update(kw)
        return Eye(**d)


ORTHO_DIST = 1.0e7  # mm; numerically "at infinity" for the affine maps below


def eye_position(eye: Eye, ref) -> np.ndarray:
    dist = eye.dist if np.isfinite(eye.dist) else ORTHO_DIST
    return np.asarray(ref, float) + dist * eye.direction_to_eye()


def project_to_plane(e: np.ndarray, p: np.ndarray, y: float) -> np.ndarray:
    """Intersect the ray from eye ``e`` through point(s) ``p`` with plane Y = y.

    ``p`` is (..., 3).  Returns (..., 3).
    """
    p = np.asarray(p, float)
    t = (y - e[1]) / (p[..., 1] - e[1])
    return e + t[..., None] * (p - e)


# --------------------------------------------------------------------------
# anamorphic layout of the oblique word on the front plane
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class ObliqueMap:
    """Maps an "as-seen" word coordinate s (mm) to front-plane x (mm).

    A plate element dx at x is seen from the oblique eye foreshortened by
    cos(phi(x)), phi being the local angle between the sight line and the plate
    normal.  Laying the word out so that ds = cos(phi) dx keeps every glyph's
    apparent width-to-height ratio equal to the drawn one even though phi
    varies from about 39 to 50 degrees along the plate at 700 mm.

        s(x) = Y0 [asinh((X0 - x_ref)/Y0) - asinh((X0 - x)/Y0)]
        x(s) = X0 - Y0 sinh(asinh((X0 - x_ref)/Y0) - s/Y0)

    (X0, -Y0) is the eye's horizontal position.  For an orthographic eye this
    reduces to x = x_ref + s / cos(theta).
    """

    X0: float
    Y0: float
    x_ref: float
    ortho_cos: float | None = None  # set => orthographic law

    @classmethod
    def for_eye(cls, eye: Eye, ref, x_ref: float) -> "ObliqueMap":
        if not np.isfinite(eye.dist) or eye.dist >= ORTHO_DIST:
            return cls(0.0, 1.0, x_ref, ortho_cos=float(np.cos(eye.az)))
        e = eye_position(eye, ref)
        return cls(float(e[0]), float(-e[1]), float(x_ref))

    def x_of_s(self, s):
        s = np.asarray(s, float)
        if self.ortho_cos is not None:
            return self.x_ref + s / self.ortho_cos
        a = np.arcsinh((self.X0 - self.x_ref) / self.Y0)
        return self.X0 - self.Y0 * np.sinh(a - s / self.Y0)

    def s_of_x(self, x):
        x = np.asarray(x, float)
        if self.ortho_cos is not None:
            return (x - self.x_ref) * self.ortho_cos
        a = np.arcsinh((self.X0 - self.x_ref) / self.Y0)
        return self.Y0 * (a - np.arcsinh((self.X0 - x) / self.Y0))

    def stretch(self, x):
        """dx/ds at x, i.e. the local anamorphic stretch 1/cos(phi)."""
        x = np.asarray(x, float)
        if self.ortho_cos is not None:
            return np.full_like(x, 1.0 / self.ortho_cos)
        return np.sqrt(1.0 + ((self.X0 - x) / self.Y0) ** 2)


def map_shape_x(shape, fn, max_seg: float = 0.75):
    """Apply x -> fn(x) to a shapely geometry after densifying its edges."""
    from shapely import segmentize, transform

    dense = segmentize(shape, max_seg)

    def _f(pts):
        out = np.array(pts, float)
        out[:, 0] = fn(out[:, 0])
        return out

    return transform(dense, _f)


# --------------------------------------------------------------------------
# closed-form channel budget used in docs and tests
# --------------------------------------------------------------------------
def channel_transmission(width: float, depth: float, tan_view: float, tan_axis: float = 0.0) -> float:
    """Fraction of a straight-walled slot of ``width`` that stays clear.

    The slot's walls follow a ray whose tangent is ``tan_axis``; it is viewed
    along a ray with tangent ``tan_view`` (tangents measured from the plate
    normal in the horizontal plane).  Over ``depth`` the view ray walks
    depth * |tan_view - tan_axis| sideways relative to the walls.
    """
    return float(max(0.0, 1.0 - depth * abs(tan_view - tan_axis) / width))
