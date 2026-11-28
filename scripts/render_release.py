#!/usr/bin/env python3
"""Stage 05 - path-traced stills and the turntable animation.

Every picture is a Mitsuba render of the release STL with ONE opaque black
plastic for the whole part, a neutral desk, a plain wall and an ordinary
ceiling panel plus dim room ambient.  The turntable only turns the part about
the vertical axis; camera, lights, material and exposure never change.

    python scripts/render_release.py stills
    python scripts/render_release.py turntable
    python scripts/render_release.py all
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from nameplate_slim import render as R
from nameplate_slim.config import RELEASE

EL = RELEASE.el_nom  # design eye elevation, deg

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "slim"
REN = OUT / "renders"
NAME = "nameplate_JV-S1"


def ply():
    return R.to_ply(OUT / "stl" / f"{NAME}_design.stl", OUT / "cache" / f"{NAME}.ply")


def still(name: str, shot: R.Shot, log: dict):
    t = time.time()
    img = R.render(ply(), shot)
    R.save_png(REN / f"{name}.png", R.tonemap(img))
    log[name] = {"az": shot.az, "el": shot.el, "dist": shot.dist, "fov": shot.fov, "spp": shot.spp, "background": shot.background,
                 "size": [shot.width, shot.height], "seconds": round(time.time() - t, 1)}
    print(name, log[name]["seconds"], "s", flush=True)
    return img


def shots() -> dict:
    """Every still picture of the release: name -> camera / surroundings (one place, also used by the checks)."""
    base = R.Shot(width=1600, height=800, spp=256, fov=20.0, el=EL)
    out = {
        "front_0deg": base.with_(az=0.0),
        "transition_22.5deg": base.with_(az=22.5),
        "right_45deg": base.with_(az=45.0),
        "side_90deg": base.with_(az=90.0),
        "top": base.with_(az=0.0, el=80.0, dist=560.0, fov=24.0),
        "closeup_baffles": base.with_(az=24.0, el=22.0, dist=230.0, look_at=(38.0, 0.0, 24.0), fov=26.0, spp=320),
        "hero_desk_front": R.Shot(width=1920, height=1080, spp=320, az=2.0, el=EL + 2.0, dist=820.0, fov=23.0, look_at=(0.0, 30.0, 34.0)),
        "hero_desk_right": R.Shot(width=1920, height=1080, spp=320, az=44.0, el=EL + 2.0, dist=820.0, fov=23.0, look_at=(0.0, 30.0, 34.0)),
    }
    for bg in ("off_white", "light_gray", "mid_gray", "dark"):
        for az in (0.0, 45.0):
            out[f"background_{bg}_az{az:02.0f}"] = R.Shot(width=1280, height=560, spp=160, az=az, el=EL, fov=20.0, background=bg)
    for el in (0.0, 5.0, 10.0, 25.0, 30.0):
        for az in (0.0, 45.0):
            out[f"elevation_{el:02.0f}_az{az:02.0f}"] = R.Shot(width=1280, height=560, spp=128, az=az, el=el, fov=20.0)
    return out


def stills():
    log = {}
    for name, shot in shots().items():
        still(name, shot, log)
    (OUT / "metrics" / "render_log.json").write_text(json.dumps(log, indent=1))


def turntable():
    """0 -> 90 -> 0 deg with pauses at 0 and 45 deg; fixed camera, lights, exposure.

    Rendered frames are kept in output/slim/cache/turntable_frames (not in the
    repository) and reused as long as they are newer than the release STL.
    """
    import imageio.v2 as imageio

    shot = R.Shot(width=960, height=480, spp=72, fov=20.0, el=EL)
    step, hold, fps = 1.5, 14, 20
    up = list(np.arange(0.0, 90.0 + 1e-6, step))
    path = []
    for a in up:
        path.append(a)
        if abs(a) < 1e-6 or abs(a - 45.0) < 1e-6:
            path += [a] * hold
    back = []
    for a in up[::-1]:
        back.append(a)
        if abs(a - 45.0) < 1e-6:
            back += [a] * hold
    seq = path + [90.0] * 4 + back + [0.0] * hold
    frames, cache = [], {}
    store = OUT / "cache" / "turntable_frames"
    store.mkdir(parents=True, exist_ok=True)
    stl_time = (OUT / "stl" / f"{NAME}_design.stl").stat().st_mtime
    t0 = time.time()
    rendered = 0
    for a in seq:
        key = round(float(a), 3)
        if key not in cache:
            f = store / f"az_{key:06.2f}.png"
            if f.exists() and f.stat().st_mtime > stl_time:
                img8 = np.asarray(Image.open(f).convert("RGB"))
            else:
                img8 = R.tonemap(R.render(ply(), shot.with_(az=float(a))))
                Image.fromarray(img8).save(f)
                rendered += 1
            im = Image.fromarray(img8)
            d = ImageDraw.Draw(im)
            # small caption strip BELOW the scene area: viewing angle only, never over the part
            d.rectangle([0, im.height - 22, im.width, im.height], fill=(245, 245, 245))
            d.text((10, im.height - 18), f"viewer azimuth {a:5.1f} deg   |   eye 700 mm, elevation {EL:.0f} deg   |   CAD-derived path-traced render, single black material",
                   fill=(60, 60, 60))
            cache[key] = np.asarray(im)
            if len(cache) % 10 == 0:
                print(f"{len(cache)} unique frames, {time.time() - t0:.0f} s", flush=True)
        frames.append(cache[key])
    (REN / "turntable").mkdir(parents=True, exist_ok=True)
    for a in (0.0, 22.5, 45.0, 67.5, 90.0):
        k = min(cache, key=lambda v: abs(v - a))
        Image.fromarray(cache[k]).save(REN / "turntable" / f"frame_az{a:04.1f}.png")
    imageio.mimsave(REN / "turntable.mp4", frames, fps=fps, quality=8, macro_block_size=16)
    # GIF: a compact preview of the same frames - every second frame, 720 px wide, 64 grey levels
    # (the scene is neutral; fewer levels keep path-tracing noise from bloating the file)
    q = 4
    small = [Image.fromarray(f).resize((720, 360), Image.LANCZOS).convert("L").point(lambda v: min(255, (v // q) * q + q // 2)) for f in frames[::2]]
    small[0].save(REN / "turntable.gif", save_all=True, append_images=small[1:], duration=int(2000 / fps), loop=0, optimize=True)
    (OUT / "metrics" / "turntable_log.json").write_text(json.dumps({
        "frames": len(frames), "unique_renders": len(cache), "fps": fps, "step_deg": step, "pause_frames": hold,
        "path": "0 -> 90 -> 0 deg, pauses at 0 and 45 deg", "spp": shot.spp, "size": [shot.width, shot.height],
        "gif": {"frames": len(small), "size": [720, 360], "grey_levels": 256 // q, "note": "compact preview of the MP4 frames"},
        "rendered_this_run": rendered, "seconds": round(time.time() - t0, 1)}, indent=1))
    print("turntable done", len(frames), "frames", round(time.time() - t0), "s")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    REN.mkdir(parents=True, exist_ok=True)
    if what in ("stills", "all"):
        stills()
    if what in ("turntable", "all"):
        turntable()
