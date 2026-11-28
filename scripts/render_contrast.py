#!/usr/bin/env python3
"""Stage 05 - luminance contrast of the letters in the path-traced renders.

For the pictures rendered against the four surroundings (off-white, light
grey, mid grey, dark) this measures, in linear light, the mean luminance of

  letters  the word's openings as seen from that view (blades excluded,
           0.6 mm inside the outline, so the value is that of a fully open
           part of a letter), i.e. the surroundings seen through
  face     the black front face in the letter band, away from every opening

and reports their ratio and Michelson contrast.  The masks are the word
outlines projected through the render camera; the tone curve of
render.tonemap() is inverted exactly, so the numbers are scene luminances up
to one common scale factor.

Writes output/slim/metrics/render_contrast.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from shapely.geometry import box
from shapely.ops import unary_union

from nameplate_slim import render as R
from nameplate_slim.camera import Camera
from nameplate_slim.config import RELEASE
from nameplate_slim.design import DEG, build_design
from nameplate_slim.fins import fins_shape
from nameplate_slim.optics import Eye
from nameplate_slim.verify import project_shape

ROOT = Path(__file__).resolve().parents[1]
REN = ROOT / "output" / "slim" / "renders"
OUT = ROOT / "output" / "slim" / "metrics" / "render_contrast.json"


def linear(img8: np.ndarray, exposure: float = 0.5, gamma: float = 2.2) -> np.ndarray:
    """Inverse of render.tonemap(): 8-bit picture -> linear scene luminance (relative)."""
    y = (img8.astype(np.float64) / 255.0) ** gamma
    y = np.clip(y, 0.0, 0.999)
    x = y / (1.0 - 0.18 * y)
    rgb = x / exposure
    return 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]


def main():
    p = RELEASE
    d = build_design(p, with_tools=False)
    lay = d.layout
    rows = []
    for az, word, fins, title in ((0.0, lay.front, d.fins_front, "VOGLER"), (45.0, lay.side, d.fins_side, "JARED")):
        for bg in R.BACKGROUNDS:
            path = REN / f"background_{bg}_az{az:02.0f}.png"
            if not path.exists():
                continue
            img = np.asarray(Image.open(path).convert("RGB"))
            h, w = img.shape[:2]
            shot = R.Shot(width=w, height=h, az=az, el=p.el_nom, fov=20.0, background=bg)
            cam = Camera.looking_at(Eye(az * DEG, p.el_nom * DEG, shot.dist), shot.look_at, width=w, height=h,
                                    mm_per_px=2 * shot.dist * np.tan(np.radians(shot.fov) / 2) / w)
            stencil = word.shape.difference(fins_shape(fins)) if fins else word.shape
            letters = project_shape(cam, stencil.buffer(-0.6)) > 0.95
            band = box(-p.length / 2 + 2.0, p.z_base + 1.0, p.length / 2 - 2.0, p.z_base + p.cap_front - 1.0)
            openings = unary_union([lay.front.shape, lay.side.shape]).buffer(1.5)
            face = project_shape(cam, band.difference(openings)) > 0.95
            face = cv2.erode(face.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
            lum = linear(img)
            a, b = float(lum[letters].mean()), float(lum[face].mean())
            wall_r, desk_r = R.BACKGROUNDS[bg]
            rows.append({"file": str(path.relative_to(ROOT)), "word": title, "azimuth_deg": az, "surroundings": bg,
                         "wall_reflectance": wall_r, "desk_reflectance": desk_r,
                         "letters_luminance": a, "face_luminance": b, "ratio": a / b, "michelson": (a - b) / (a + b),
                         "pixels": [int(letters.sum()), int(face.sum())]})
            print(f"{title} {bg:10s} letters {a:.4f} face {b:.4f} ratio {a / b:5.1f} Michelson {(a - b) / (a + b):.3f}")
    OUT.write_text(json.dumps({
        "method": "mean linear luminance (inverse of the fixed tone curve) inside the word's openings and on the black face of the letter band; "
                  "masks = outlines projected through the render camera",
        "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
