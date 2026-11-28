#!/usr/bin/env python3
"""Stage 06 - manifest of the release package (hashes, dimensions, quantities).

Writes output/slim/manifest.json from files that already exist; it computes
nothing new about the design.
"""
from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "slim"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def entry(p: Path) -> dict:
    return {"path": str(p.relative_to(ROOT)), "bytes": p.stat().st_size, "sha256": sha(p)}


def load(name):
    p = OUT / "metrics" / name
    return json.loads(p.read_text()) if p.exists() else None


def part(name: str, title: str) -> dict:
    b = load(f"build_{name}.json")
    s = load(f"slicer_{name}.json")
    d = {"name": name, "title": title, "quantity": 1, "material": "opaque black PLA or PLA+ (single material, single extruder)"}
    if b:
        bb = b["bbox"]
        d.update({
            "design_frame_size_mm": {"length_x": round(bb["length"], 3), "depth_y": round(bb["depth"], 3), "height_z": round(bb["height"], 3)},
            "print_frame_size_mm": {"x": round(bb["length"], 3), "y": round(bb["height"], 3), "z_build": round(bb["depth"], 3)},
            "volume_cm3": round(b["volume_mm3"] / 1000.0, 2),
            "mass_if_100pct_solid_g": round(b["mass_solid_g"], 1),
            "mass_method": "BRep volume x 1.24 g/cm3 (upper bound: the real print has sparse infill)",
            "centre_of_mass_mm": [round(v, 2) for v in b["centre_of_mass_mm"]],
            "tip_angle_deg": {"forward": round(b["tip_angle_forward_deg"], 1), "backward": round(b["tip_angle_backward_deg"], 1)},
            "brep_valid": b["valid"], "loose_solids_dropped_mm3": b["loose_solids_mm3"],
            "mesh": {k: b["files"]["stl_print"][k] for k in ("triangles", "watertight", "winding_consistent", "bodies", "degenerate_triangles")},
            "tessellation": b["files"]["tessellation"],
            "blades": b["blades"], "cutter_pieces": b["pieces"],
        })
    d["print"] = {
        "orientation": "back face on the bed (use the *_print.stl as exported, no rotation)",
        "supports": "none", "brim": "none needed (large flat first layer)", "colour_changes": "none",
    }
    if s and s.get("audit"):
        a = s["audit"]
        d["slicer_check"] = {
            "slicer": s["slicer"], "profile": "GENERIC 0.4 mm nozzle, 0.2 mm layers, 3 walls, 15 % gyroid, PLA - not the owner's printer profile",
            "layers": a["layers"], "support_material_used": a["support_material_used"],
            "slicer_reported_filament_g": a["slicer_footer"].get("filament used [g]"),
            "slicer_reported_time": a["slicer_footer"].get("estimated printing time (normal mode)"),
            "worst_dropped_thin_feature_mm2_per_layer": a["worst_missing_mm2"],
            "worst_plastic_in_an_opening_mm2_per_layer": a["worst_excess_mm2"],
            "min_outline_covered_fraction": a["min_outline_covered_fraction"],
        }
    else:
        d["slicer_check"] = {"status": "not performed"}
    return d


def versions() -> dict:
    v = {"python": sys.version.split()[0], "platform": platform.platform()}
    for pkg in ("cadquery", "cadquery-ocp", "numpy", "scipy", "shapely", "trimesh", "embreex", "opencv-python-headless", "fonttools",
                "uharfbuzz", "mitsuba", "matplotlib", "pillow"):
        try:
            v[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            pass
    try:
        v["prusa-slicer"] = subprocess.run(["prusa-slicer", "--help"], capture_output=True, text=True).stdout.splitlines()[0]
    except Exception:  # noqa: BLE001
        v["prusa-slicer"] = None
    return v


def main():
    files = []
    for pat in ("step/*.step", "stl/*_print.stl", "stl/*_design.stl", "stl/candidates/*.stl", "renders/*.png", "renders/turntable.*",
                "renders/turntable/*.png", "renders/verification/*.png", "renders/stage02/*.png", "renders/slicer/*.png", "metrics/*.json", "metrics/*.csv"):
        files += sorted(OUT.glob(pat))
    files += sorted((ROOT / "calibration" / "slim").glob("*"))
    font = ROOT / "assets" / "fonts" / "Archivo-VF.ttf"
    man = {
        "project": "JARED / VOGLER slim monochrome dual-view nameplate",
        "revision": "JV-S1", "coupon_revision": "C1",
        "status": "PRINT-READY PROVISIONAL (digitally verified; no physical print has been made or tested)",
        "units": "mm",
        "parts": [part("nameplate_JV-S1", "Nameplate, one piece"), part("coupon_C1", "Full-scale optical / print coupon (print this first)")],
        "bill_of_materials": [{"item": "black PLA or PLA+ filament, 1.75 mm", "colour": "black", "note": "the only material; no paint, inserts, hardware or adhesive"}],
        "font": {"family": "Archivo (variable)", "license": "SIL Open Font License 1.1", "file": entry(font),
                 "license_text": "assets/fonts/archivo/OFL.txt", "source": "https://github.com/google/fonts/tree/main/ofl/archivo"},
        "tools": versions(),
        "files": [entry(p) for p in files if p.is_file()],
    }
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1, default=float))
    print("manifest:", len(man["files"]), "files;", sum(f["bytes"] for f in man["files"]) // 1024, "kB")
    package()


def package():
    """One small archive with everything needed at the printer (deterministic: fixed timestamps, sorted names)."""
    import zipfile

    items = [
        (OUT / "stl" / "coupon_C1_print.stl", "1_print_this_first_coupon_C1_print.stl"),
        (OUT / "stl" / "nameplate_JV-S1_print.stl", "2_nameplate_JV-S1_print.stl"),
        (ROOT / "docs" / "slim" / "PRINT_GUIDE.md", "PRINT_GUIDE.md"),
        (ROOT / "docs" / "slim" / "PHYSICAL_TEST.md", "PHYSICAL_TEST.md"),
        (ROOT / "calibration" / "slim" / "coupon_C1_drawing.png", "coupon_C1_drawing.png"),
        (OUT / "renders" / "front_0deg.png", "expected_front_0deg.png"),
        (OUT / "renders" / "right_45deg.png", "expected_right_45deg.png"),
        (OUT / "manifest.json", "manifest.json"),
    ]
    readme = """JARED / VOGLER nameplate, revision JV-S1 - print package
Status: PRINT-READY PROVISIONAL. Digitally verified; nothing has been printed yet.

Material: black PLA or PLA+ only, one extruder. 0.4 mm nozzle, 0.20 mm layers.
No supports, no brim. Do not rotate and do not scale the STL files: they already
lie the way they must be printed (back face on the bed).

1_print_this_first_coupon_C1_print.stl   62 x 47 mm on the bed, 26 mm tall
    The test coupon (about 2 hours). Straight ahead it should read R,
    from 45 degrees to the right A. See PHYSICAL_TEST.md section 1.
    (In the repository: output/slim/stl/coupon_C1_print.stl)

2_nameplate_JV-S1_print.stl              203.2 x 47 mm on the bed, 26 mm tall
    The nameplate (about 5 hours). Print it only after the coupon worked.
    Needs a bed of at least 220 x 220 mm.
    (In the repository: output/slim/stl/nameplate_JV-S1_print.stl)

PRINT_GUIDE.md        slicer settings and orientation
PHYSICAL_TEST.md      what to check, photograph and report
coupon_C1_drawing.png dimensions of the coupon
expected_*.png        what the nameplate should look like (simulated)
manifest.json         sizes, hashes and tool versions of the released files

Links inside the two guides point to other documents of the repository
(docs/slim/), which are not part of this package.
"""
    dst = OUT / "print_package_JV-S1.zip"
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        info = zipfile.ZipInfo("READ_ME_FIRST.txt", date_time=(2026, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o644 << 16
        z.writestr(info, readme.encode("utf-8"))
        for src, name in items:
            if not src.exists():
                print("package: missing", src)
                continue
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, src.read_bytes())
    (OUT / "print_package_JV-S1.zip.sha256").write_text(f"{sha(dst)}  {dst.name}\n")
    print("package:", dst.relative_to(ROOT), dst.stat().st_size // 1024, "kB")


if __name__ == "__main__":
    main()
