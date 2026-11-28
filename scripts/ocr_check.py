#!/usr/bin/env python3
"""Stage 05 (optional) - machine reading of the path-traced renders.

Runs Tesseract on the actual render files and stores whatever it returns,
verbatim.  This is a sanity check against mirrored or wrong words, not a
legibility measurement: a human reader remains the judge.

Passes per picture, all documented and identical for every picture:
  raw       the unmodified render
  prepared  grey-scale, fixed crop to the middle band of the frame (the part
            always sits there), 2x Lanczos enlargement, polarity inverted so
            that the bright letters become dark text, Otsu threshold
  levelled  the render rotated about its centre so that the word's baseline is
            horizontal.  The angle comes from the known camera of the picture
            (projection of the two ends of the baseline), not from the picture
            content.  In the 45 deg views the plate recedes, so its text line
            slopes; an OCR engine wants a level line, a person does not care.
  levelled + prepared
No per-picture tuning, no per-letter processing.  Tesseract is restricted to
capital letters A-Z (all 26, not just the letters of the two names) and run
in page-segmentation modes 7 (one text line) and 11 (sparse text).  A picture
counts as "read" when a pass returns exactly the intended word (spaces
ignored, nothing else in the output).

Writes output/slim/metrics/ocr.json.  Skipped with a note if Tesseract is not
installed.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

from nameplate_slim.camera import Camera
from nameplate_slim.config import RELEASE
from nameplate_slim.design import DEG, build_design
from nameplate_slim.optics import Eye

ROOT = Path(__file__).resolve().parents[1]
REN = ROOT / "output" / "slim" / "renders"
OUT = ROOT / "output" / "slim" / "metrics" / "ocr.json"
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
PASSES = ("raw", "prepared", "levelled", "levelled_prepared")


def release_shots() -> dict:
    spec = importlib.util.spec_from_file_location("render_release", ROOT / "scripts" / "render_release.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.shots()


def tesseract(img_path: Path, psm: int) -> str:
    import os

    env = dict(os.environ, OMP_THREAD_LIMIT="1")  # single-threaded: reproducible timing, no thrashing on a busy machine
    r = subprocess.run(["tesseract", str(img_path), "stdout", "--psm", str(psm), "-c", f"tessedit_char_whitelist={ALPHABET}"],
                       capture_output=True, text=True, timeout=300, env=env)
    return " ".join(r.stdout.split())


def prepared(g: np.ndarray) -> np.ndarray:
    h, w = g.shape
    g = g[int(0.22 * h): int(0.78 * h), int(0.04 * w): int(0.96 * w)]
    g = cv2.resize(g, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_LANCZOS4)
    g = 255 - g
    _, g = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return g


def baseline_angle(shot, word) -> float:
    """Slope (deg, image coordinates) of the word's baseline in this picture, from the camera alone."""
    p = RELEASE
    az = shot.az * DEG
    lx, ly, lz = shot.look_at
    # the render turns the part by -az; in the part's frame the camera target is the look-at point turned by +az
    target = (lx * np.cos(az) - ly * np.sin(az), lx * np.sin(az) + ly * np.cos(az), lz)
    cam = Camera.looking_at(Eye(az, shot.el * DEG, shot.dist), target, width=shot.width, height=shot.height,
                            mm_per_px=2 * shot.dist * np.tan(np.radians(shot.fov) / 2) / shot.width)
    b = word.bounds
    a0, a1 = cam.project(np.array([b[0], 0.0, p.z_base])), cam.project(np.array([b[2], 0.0, p.z_base]))
    return float(np.degrees(np.arctan2(a1[1] - a0[1], a1[0] - a0[0])))


def levelled(img: np.ndarray, angle_deg: float) -> np.ndarray:
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), angle_deg, 1.0)  # positive = counter-clockwise on screen
    return cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)


def main():
    if shutil.which("tesseract") is None:
        OUT.write_text(json.dumps({"status": "not performed: tesseract is not installed"}, indent=1))
        print("tesseract not installed - OCR check skipped")
        return
    version = subprocess.run(["tesseract", "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    d = build_design(RELEASE, with_tools=False)
    words = {"VOGLER": d.layout.front, "JARED": d.layout.side}
    shots = release_shots()
    # intended word: only for pictures taken within the documented >= 70 % zone of a word
    rows = []
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        for name, shot in shots.items():
            path = REN / f"{name}.png"
            if not path.exists():
                continue
            want = "VOGLER" if abs(shot.az) <= 5.0 and shot.el < 45 else "JARED" if abs(shot.az - 45.0) <= 5.0 else None
            colour = cv2.imread(str(path), cv2.IMREAD_COLOR)
            g = cv2.cvtColor(colour, cv2.COLOR_BGR2GRAY)
            rec = {"file": str(path.relative_to(ROOT)), "intended_word": want, "viewer_azimuth_deg": shot.az, "elevation_deg": shot.el,
                   "surroundings": shot.background}
            angle = baseline_angle(shot, words[want]) if want else 0.0
            rec["baseline_slope_deg"] = round(angle, 2)
            lev = levelled(colour, angle)
            variants = {"raw": None, "prepared": prepared(g), "levelled": lev, "levelled_prepared": prepared(cv2.cvtColor(lev, cv2.COLOR_BGR2GRAY))}
            for label, img in variants.items():
                if img is None:
                    f = path  # the render file itself, untouched
                else:
                    f = td / f"{name}_{label}.png"
                    cv2.imwrite(str(f), img)
                for psm in (7, 11):
                    rec[f"{label}_psm{psm}"] = tesseract(f, psm)
            outs = {k: v for k, v in rec.items() if k.split("_psm")[0] in PASSES}
            if want:
                rec["read_exactly_by"] = [k for k, v in outs.items() if v.replace(" ", "") == want]
                others = {"VOGLER", "JARED", "RELGOV", "DERAJ"} - {want}
                rec["wrong_or_mirrored_word_in_output"] = any(o in v.replace(" ", "") for v in outs.values() for o in others)
            rows.append(rec)
            print(name, "->", want, "| read by", rec.get("read_exactly_by"), "|", {k: v for k, v in outs.items() if v}, flush=True)
    judged = [r for r in rows if r["intended_word"]]
    summary = {}
    for word in ("VOGLER", "JARED"):
        jw = [r for r in judged if r["intended_word"] == word]
        summary[word] = {
            "pictures": len(jw),
            "read_exactly_from_the_unmodified_render": sum(any(k.startswith("raw_") for k in r["read_exactly_by"]) for r in jw),
            "read_exactly_by_at_least_one_pass": sum(bool(r["read_exactly_by"]) for r in jw),
            "not_read_by_any_pass": [Path(r["file"]).stem for r in jw if not r["read_exactly_by"]],
        }
    summary["wrong_word_or_mirrored_reading"] = sum(r["wrong_or_mirrored_word_in_output"] for r in judged)
    OUT.write_text(json.dumps({
        "status": "performed", "engine": version, "alphabet": ALPHABET,
        "method": "four fixed passes (raw; prepared = grey, fixed central crop, 2x, inverted, Otsu; levelled = rotated so that the baseline "
                  "computed from the camera is horizontal; levelled + prepared), page-segmentation modes 7 and 11; output stored verbatim; "
                  "'read' = a pass returns exactly the intended word, spaces ignored",
        "summary": summary, "pictures": rows}, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
