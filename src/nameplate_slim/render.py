"""Physically based renders of the exported geometry (Mitsuba 3 path tracer).

Rules that these renders follow (Stage 05):
* ONE material for the whole printed part: opaque black rough plastic
  (MATERIALS["pla_black"]; the other entries are only for the material study).
* Ordinary surroundings only: a neutral desk, a plain wall behind it, a ceiling
  light panel and a dim uniform room ambient.  No emissive geometry near the
  part, no hidden light, no backdrop that belongs to the part, no overlays.
* Camera and lights are fixed; a turntable sequence only rotates the part
  about the vertical axis.  The desk, the wall and the light stay fixed to the
  camera, so this is the part turning on a turntable, not exactly a viewer
  walking round it (for whom the wall behind would change); what the part
  itself shows is the same.
* The camera aims at a point 22 mm above the desk (Shot.look_at), 4.5 mm
  below the letters' centre used by the optics (26.5 mm); at 700 mm that
  tilts the line of sight by 0.4 deg.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

BACKGROUNDS = {
    # name: (wall reflectance, desk reflectance)
    "off_white": (0.82, 0.70),
    "light_gray": (0.62, 0.55),
    "mid_gray": (0.30, 0.28),
    "dark": (0.05, 0.06),
}


# One material for the whole part.  "pla_black" is the release material used for
# every published render.  The other two exist only for the material comparison
# (scripts/material_study.py): they are ASSUMED optical stand-ins, not measured
# filament data -- black PETG is modelled as the same dark plastic with a
# glossier, higher-index surface; white PLA+ as a bright diffuse plastic WITHOUT
# its translucency (light glowing through thin white walls is not simulated,
# which flatters it).
MATERIALS = {
    "pla_black": {"label": "matte black PLA / PLA+ (release)", "bsdf": {
        "type": "roughplastic", "distribution": "ggx", "alpha": 0.28, "int_ior": 1.46,
        "diffuse_reflectance": {"type": "rgb", "value": [0.022, 0.022, 0.023]}, "nonlinear": True}},
    "petg_black": {"label": "glossy black PETG (assumed: smoother, higher-index surface)", "bsdf": {
        "type": "roughplastic", "distribution": "ggx", "alpha": 0.06, "int_ior": 1.57,
        "diffuse_reflectance": {"type": "rgb", "value": [0.02, 0.02, 0.021]}, "nonlinear": True}},
    "pla_white": {"label": "white PLA+ (opaque stand-in, translucency not modelled)", "bsdf": {
        "type": "roughplastic", "distribution": "ggx", "alpha": 0.3, "int_ior": 1.46,
        "diffuse_reflectance": {"type": "rgb", "value": [0.80, 0.80, 0.78]}, "nonlinear": True}},
}


@dataclass(frozen=True)
class Shot:
    az: float = 0.0  # deg, viewer azimuth relative to the part (+ = to the part's right)
    el: float = 10.0  # deg, viewer elevation
    dist: float = 700.0  # mm, eye to look-at point
    look_at: tuple = (0.0, 0.0, 22.0)
    fov: float = 20.0  # deg, horizontal
    width: int = 1280
    height: int = 720
    spp: int = 96
    background: str = "off_white"
    wall_dist: float = 650.0  # mm from the part to the wall behind it
    material: str = "pla_black"
    light: str = "room"  # "room": ceiling panel + ambient (all release renders); "room+window": plus a window behind the viewer
    seed: int = 0

    def with_(self, **kw) -> "Shot":
        return replace(self, **kw)


def _mi():
    import mitsuba as mi

    if mi.variant() is None:
        mi.set_variant("llvm_ad_rgb")
    return mi


def to_ply(stl_path: str | Path, ply_path: str | Path | None = None) -> Path:
    """Mitsuba reads PLY/OBJ; convert the release STL once (same triangles)."""
    import trimesh

    stl_path = Path(stl_path)
    ply_path = Path(ply_path) if ply_path else stl_path.with_suffix(".ply")
    if not ply_path.exists() or ply_path.stat().st_mtime < stl_path.stat().st_mtime:
        m = trimesh.load(stl_path, force="mesh")
        m.merge_vertices()
        m.export(ply_path)
    return ply_path


def scene_dict(mesh_ply: str | Path, shot: Shot) -> dict:
    mi = _mi()
    T = mi.ScalarTransform4f
    wall_r, desk_r = BACKGROUNDS[shot.background]
    # The camera stays put in front (-Y) of the look-at point; the part is turned
    # by -az about the vertical so that the camera sees it from azimuth +az.
    el = np.radians(shot.el)
    tgt = np.array(shot.look_at, float)
    cam = tgt + shot.dist * np.array([0.0, -np.cos(el), np.sin(el)])
    part_xf = T().rotate([0, 0, 1], -shot.az)
    part_bsdf = dict(MATERIALS[shot.material]["bsdf"])

    def diffuse(v):
        return {"type": "diffuse", "reflectance": {"type": "rgb", "value": [v, v * 0.985, v * 0.96]}}

    room = 2600.0
    d = {
        "type": "scene",
        "integrator": {"type": "path", "max_depth": 8},
        "sensor": {
            "type": "perspective",
            "fov": shot.fov,
            "fov_axis": "x",
            "to_world": T().look_at(origin=cam.tolist(), target=tgt.tolist(), up=[0, 0, 1]),
            "film": {"type": "hdrfilm", "width": shot.width, "height": shot.height, "rfilter": {"type": "gaussian"}},
            "sampler": {"type": "independent", "sample_count": shot.spp, "seed": shot.seed},
        },
        "part": {"type": "ply", "filename": str(mesh_ply), "to_world": part_xf, "face_normals": True, "bsdf": part_bsdf},
        "desk": {"type": "rectangle", "to_world": T().translate([0, 200, 0]).scale([room, room, 1]), "bsdf": diffuse(desk_r)},
        "wall_back": {"type": "rectangle",
                      "to_world": T().translate([0, shot.wall_dist, room / 2]).rotate([1, 0, 0], 90).scale([room, room / 2, 1]),
                      "bsdf": diffuse(wall_r)},
        # ordinary ceiling light panel above and slightly in front of the desk
        "ceiling_panel": {"type": "rectangle",
                          "to_world": T().translate([150, -350, 1500]).rotate([1, 0, 0], 180).scale([600, 300, 1]),
                          "emitter": {"type": "area", "radiance": {"type": "rgb", "value": [22.0, 21.5, 20.5]}}},
        # dim uniform room ambient (light bounced from the rest of the room)
        "ambient": {"type": "constant", "radiance": {"type": "rgb", "value": [0.55, 0.56, 0.58]}},
    }
    if shot.light == "room+window":
        # a window-sized light 1.2 m behind the viewer, lighting the FRONT face (material study only)
        back = cam + 1200.0 * (cam - tgt) / np.linalg.norm(cam - tgt)
        d["window_behind_viewer"] = {"type": "rectangle",
                                     "to_world": T().look_at(origin=back.tolist(), target=tgt.tolist(), up=[0, 0, 1]).scale([600, 450, 1]),
                                     "emitter": {"type": "area", "radiance": {"type": "rgb", "value": [6.0, 6.0, 6.0]}}}
    return d


def render(mesh_ply: str | Path, shot: Shot) -> np.ndarray:
    """Linear RGB float image (H, W, 3)."""
    mi = _mi()
    scene = mi.load_dict(scene_dict(mesh_ply, shot))
    img = mi.render(scene, spp=shot.spp, seed=shot.seed)
    return np.array(img)[..., :3]


def tonemap(img: np.ndarray, exposure: float = 0.5, gamma: float = 2.2) -> np.ndarray:
    """Fixed global exposure + sRGB-like gamma -> uint8.  No local adjustments."""
    x = np.clip(img * exposure, 0.0, None)
    x = x / (1.0 + 0.18 * x)  # gentle shoulder so the lit wall does not clip
    x = np.clip(x, 0.0, 1.0) ** (1.0 / gamma)
    return (x * 255.0 + 0.5).astype(np.uint8)


def save_png(path: str | Path, img8: np.ndarray) -> None:
    from PIL import Image

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img8).save(path)
