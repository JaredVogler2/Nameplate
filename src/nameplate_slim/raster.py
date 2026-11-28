"""Small raster helpers shared by the analysis code.

Rasters are numpy arrays indexed [row, col] = [z, x] with row 0 at the LOWEST
z (so z increases with the row index).  They are analysis artefacts only; the
printable geometry is always built from vectors in CadQuery.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .typography import iter_polygons


@dataclass(frozen=True)
class Grid:
    """Regular sampling grid on a plane; pixel centres at x0 + (i + 0.5) px."""

    x0: float
    z0: float
    nx: int
    nz: int
    px: float

    @classmethod
    def from_extent(cls, xr, zr, px: float) -> "Grid":
        nx = int(round((xr[1] - xr[0]) / px))
        nz = int(round((zr[1] - zr[0]) / px))
        return cls(float(xr[0]), float(zr[0]), nx, nz, float(px))

    @property
    def x(self) -> np.ndarray:
        return self.x0 + (np.arange(self.nx) + 0.5) * self.px

    @property
    def z(self) -> np.ndarray:
        return self.z0 + (np.arange(self.nz) + 0.5) * self.px

    @property
    def extent(self):
        return (self.x0, self.x0 + self.nx * self.px, self.z0, self.z0 + self.nz * self.px)

    def to_px(self, pts: np.ndarray) -> np.ndarray:
        """mm -> continuous pixel coordinates (pixel centre i at i)."""
        p = np.empty_like(np.asarray(pts, float))
        p[..., 0] = (pts[..., 0] - self.x0) / self.px - 0.5
        p[..., 1] = (pts[..., 1] - self.z0) / self.px - 0.5
        return p


_SHIFT = 6  # cv2 sub-pixel fixed point bits


def fill_polygons(grid: Grid, shape, value: int = 1, out: np.ndarray | None = None) -> np.ndarray:
    """Rasterise a shapely (Multi)Polygon with holes onto ``grid`` (uint8)."""
    if out is None:
        out = np.zeros((grid.nz, grid.nx), np.uint8)
    for poly in iter_polygons(shape):
        rings = [np.asarray(poly.exterior.coords)[:-1]]
        rings += [np.asarray(r.coords)[:-1] for r in poly.interiors]
        pts = [np.round(grid.to_px(r) * (1 << _SHIFT)).astype(np.int32) for r in rings]
        # even-odd fill of exterior + holes in one call
        cv2.fillPoly(out, pts, int(value), lineType=cv2.LINE_8, shift=_SHIFT)
    return out


def rasterize(shape, xr, zr, px: float) -> np.ndarray:
    grid = Grid.from_extent(xr, zr, px)
    return fill_polygons(grid, shape).astype(bool)
