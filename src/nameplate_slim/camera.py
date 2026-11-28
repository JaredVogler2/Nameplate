"""Pin-hole camera images of the slice-stack model.

Every sight line of an eye in front of the plate crosses the front plane
Y = 0 exactly once, so the boolean "sees background" image computed on that
plane is a complete description of the view; a homography turns it into the
perspective picture the eye actually gets.  Image axes: +u = viewer's right,
+v = up (row 0 is the TOP of the returned array, like an ordinary picture).
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .optics import Eye, eye_position
from .raster import Grid


@dataclass(frozen=True)
class Camera:
    eye: np.ndarray  # position, mm
    target: np.ndarray  # look-at point, mm
    width: int = 1600
    height: int = 500
    mm_per_px: float = 0.15  # scale at the target distance

    @classmethod
    def looking_at(cls, eye: Eye, ref, **kw) -> "Camera":
        return cls(eye_position(eye, ref), np.asarray(ref, float), **kw)

    def axes(self):
        f = self.target - self.eye
        dist = float(np.linalg.norm(f))
        f = f / dist
        r = np.cross(f, [0.0, 0.0, 1.0])
        r /= np.linalg.norm(r)
        u = np.cross(r, f)
        return r, u, f, dist

    def project(self, pts: np.ndarray) -> np.ndarray:
        """World points (..., 3) -> pixel coordinates (..., 2) (col, row)."""
        r, u, f, dist = self.axes()
        d = np.asarray(pts, float) - self.eye
        w = d @ f
        focal = dist / self.mm_per_px
        col = self.width / 2 + focal * (d @ r) / w
        row = self.height / 2 - focal * (d @ u) / w
        return np.stack([col, row], -1)

    def plane_homography(self, grid: Grid, y: float = 0.0) -> np.ndarray:
        """3x3 map from raster pixel (col i, row j) on plane Y=y to image pixels."""
        # four well-separated plane points are enough to fix the homography
        ij = np.array([[0, 0], [grid.nx - 1, 0], [grid.nx - 1, grid.nz - 1], [0, grid.nz - 1]], np.float64)
        xyz = np.stack([grid.x0 + (ij[:, 0] + 0.5) * grid.px, np.full(4, y), grid.z0 + (ij[:, 1] + 0.5) * grid.px], 1)
        return cv2.getPerspectiveTransform(ij.astype(np.float32), self.project(xyz).astype(np.float32))

    def render_plane(self, img: np.ndarray, grid: Grid, y: float = 0.0, fill: float = 1.0) -> np.ndarray:
        """Warp a plane raster (float or bool, row 0 = lowest z) into the camera image."""
        H = self.plane_homography(grid, y)
        src = img.astype(np.float32)
        return cv2.warpPerspective(src, H, (self.width, self.height), flags=cv2.INTER_AREA,
                                   borderMode=cv2.BORDER_CONSTANT, borderValue=float(fill))
