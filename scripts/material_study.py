#!/usr/bin/env python3
"""What the owner's filaments would do to the optics (path-traced comparison).

The release is designed for matte black PLA / PLA+.  The owner's spools are
white PLA+ and black PETG, so the same release STL is rendered with three
material stand-ins (src/nameplate_slim/render.py, MATERIALS) from both design
eyes, in the reference surroundings (off-white desk and wall, ceiling panel,
dim ambient), fixed exposure.  Measured in linear light, with masks projected
through the render camera:

  letters  this view's word: its openings, blades excluded, 0.6 mm inside
  ghost    the OTHER word's openings (minus this word's), 0.6 mm inside: what
           the closed channels of the wrong word look like from here
  face     the front face in the letter band, 1.5 mm away from every opening

Reported: letters / face (legibility), ghost / face (how much the wrong word
shows), and the Michelson contrast of each.  The PETG and white materials are
ASSUMED stand-ins (gloss and index for PETG; white PLA+ without its
translucency, which would make it look worse still); they illustrate the
trend, they are not measurements of those spools.

A third case repeats the front view with a window-sized light behind the viewer
(light falling on the front face), because a bright material's contrast depends
on where the light comes from and a black one's hardly does.

Writes output/slim/renders/materials/*.png, output/slim/metrics/material_study.json
and docs/slim/figures/materials_comparison.png.  About 4 min.
"""
from __future__ import annotations

import json
import time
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
OUT = ROOT / "output" / "slim"
REN = OUT / "renders" / "materials"
FIG = ROOT / "docs" / "slim" / "figures" / "materials_comparison.png"
NAME = "nameplate_JV-S1"
MATS = ("pla_black", "petg_black", "pla_white")


def luminance(img: np.ndarray) -> np.ndarray:
    return 0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]


def masks(cam: Camera, word, fins, other):
    p = RELEASE
    stencil = word.shape.difference(fins_shape(fins)) if fins else word.shape
    letters = project_shape(cam, stencil.buffer(-0.6)) > 0.95
    ghost = project_shape(cam, other.shape.difference(word.shape.buffer(0.6)).buffer(-0.6)) > 0.95
    band = box(-p.length / 2 + 2.0, p.z_base + 1.0, p.length / 2 - 2.0, p.z_base + p.cap_front - 1.0)
    face = project_shape(cam, band.difference(unary_union([word.shape, other.shape]).buffer(1.5))) > 0.95
    face = cv2.erode(face.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    return letters, ghost, face


def main():
    REN.mkdir(parents=True, exist_ok=True)
    p = RELEASE
    d = build_design(p, with_tools=False)
    lay = d.layout
    ply = R.to_ply(OUT / "stl" / f"{NAME}_design.stl", OUT / "cache" / f"{NAME}.ply")
    rows, tiles = [], {}
    t0 = time.time()
    cases = ((0.0, "room", lay.front, d.fins_front, lay.side, "VOGLER"), (45.0, "room", lay.side, d.fins_side, lay.front, "JARED"),
             (0.0, "room+window", lay.front, d.fins_front, lay.side, "VOGLER"))
    for az, light, word, fins, other, title in cases:
        shot0 = R.Shot(width=1280, height=560, spp=192, az=az, el=p.el_nom, fov=20.0, background="off_white", light=light)
        cam = Camera.looking_at(Eye(az * DEG, p.el_nom * DEG, shot0.dist), shot0.look_at, width=shot0.width, height=shot0.height,
                                mm_per_px=2 * shot0.dist * np.tan(np.radians(shot0.fov) / 2) / shot0.width)
        m_let, m_gho, m_face = masks(cam, word, fins, other)
        for mat in MATS:
            img = R.render(ply, shot0.with_(material=mat))
            img8 = R.tonemap(img)
            tag = f"{mat}_az{az:02.0f}" + ("_window" if light != "room" else "")
            R.save_png(REN / f"{tag}.png", img8)
            tiles[(mat, az, light)] = img8
            lum = luminance(img)
            a, g, f = float(lum[m_let].mean()), float(lum[m_gho].mean()), float(lum[m_face].mean())
            rows.append({"material": mat, "label": R.MATERIALS[mat]["label"], "word": title, "azimuth_deg": az, "light": light,
                         "letters_luminance": a, "ghost_luminance": g, "face_luminance": f,
                         "letters_over_face": a / f, "ghost_over_face": g / f,
                         "michelson_letters_vs_face": (a - f) / (a + f), "michelson_ghost_vs_face": (g - f) / (g + f),
                         "pixels": [int(m_let.sum()), int(m_gho.sum()), int(m_face.sum())]})
            r = rows[-1]
            print(f"{mat:10s} {title:6s} {light:12s} letters {a:.3f} ghost {g:.3f} face {f:.3f} | letters/face {r['letters_over_face']:6.2f} "
                  f"ghost/face {r['ghost_over_face']:5.2f} | Michelson letters {r['michelson_letters_vs_face']:+.3f} ghost {r['michelson_ghost_vs_face']:+.3f} "
                  f"({time.time() - t0:.0f} s)", flush=True)
    (OUT / "metrics" / "material_study.json").write_text(json.dumps({
        "method": "path-traced renders of the release STL with three material stand-ins, design eyes, off-white surroundings, fixed exposure; "
                  "mean linear luminance in projected masks (letters / other word's openings / face)",
        "materials": {k: R.MATERIALS[k]["label"] for k in MATS},
        "caveat": "PETG and white PLA+ are assumed stand-ins (surface gloss / index; no translucency for white), not measured filament data",
        "rows": rows}, indent=1))
    # figure: one row per material, both views
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(len(MATS), 3, figsize=(20, 3.2 * len(MATS)))
    for i, mat in enumerate(MATS):
        for j, (az, light) in enumerate(((0.0, "room"), (45.0, "room"), (0.0, "room+window"))):
            axes[i, j].imshow(tiles[(mat, az, light)]); axes[i, j].axis("off")
            r = [x for x in rows if x["material"] == mat and x["azimuth_deg"] == az and x["light"] == light][0]
            where = f"viewer at {az:g} deg" + (", window behind the viewer" if light != "room" else ", room light")
            axes[i, j].set_title(f"{R.MATERIALS[mat]['label'].split(' (')[0]} - {where}\nletters {r['letters_over_face']:.1f}x the face, "
                                 f"wrong word {r['ghost_over_face']:.2f}x", fontsize=8)
    fig.suptitle("Same geometry, three filaments (path-traced; PETG and white are assumed stand-ins, white without its translucency)", fontsize=10)
    fig.tight_layout(); fig.savefig(FIG, dpi=110); plt.close(fig)
    print("done", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
