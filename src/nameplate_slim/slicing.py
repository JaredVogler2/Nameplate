"""Real slicer check (PrusaSlicer command line) and G-code toolpath audit.

The slicer profile below is a GENERIC 0.4 mm-nozzle PLA profile, not a profile
for the owner's specific printer; times and grams are what PrusaSlicer itself
reports for that generic profile and are labelled as such wherever quoted.

The audit rasterises every extrusion move of selected layers at its own
extrusion width and compares it with the cross-section of the STL at the same
height:
  missing  = solid in the model but no plastic laid there (dropped thin wall)
  excess   = plastic laid where the model is open        (blocked aperture)
"""
from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
import trimesh

GENERIC_PROFILE = {
    "printer_technology": "FFF",
    "bed_shape": "0x0,250x0,250x210,0x210",
    "nozzle_diameter": "0.4",
    "filament_diameter": "1.75",
    "filament_density": "1.24",
    "layer_height": "0.2",
    "first_layer_height": "0.2",
    "perimeters": "3",
    "top_solid_layers": "5",
    "bottom_solid_layers": "4",
    "fill_density": "15%",
    "fill_pattern": "gyroid",
    "perimeter_generator": "arachne",
    "support_material": "0",
    "skirts": "0",
    "brim_width": "0",
    "elefant_foot_compensation": "0.15",
    "temperature": "215",
    "first_layer_temperature": "215",
    "bed_temperature": "60",
    "first_layer_bed_temperature": "60",
    "perimeter_speed": "40",
    "external_perimeter_speed": "25",
    "small_perimeter_speed": "20",
    "infill_speed": "60",
    "solid_infill_speed": "50",
    "top_solid_infill_speed": "30",
    "bridge_speed": "30",
    "travel_speed": "150",
    "first_layer_speed": "20",
    "retract_length": "0.8",
    "retract_speed": "35",
    "cooling": "1",
    "fan_always_on": "1",
    "min_fan_speed": "100",
    "max_fan_speed": "100",
    "bridge_fan_speed": "100",
    "disable_fan_first_layers": "1",
    "seam_position": "rear",
    "top_fill_pattern": "monotoniclines",
    "fill_angle": "0",
    "avoid_crossing_perimeters": "1",
    "use_relative_e_distances": "0",
    "gcode_comments": "0",
    "start_gcode": "G28\\nG92 E0",
    "end_gcode": "M104 S0\\nM140 S0",
}
BED_CENTRE = (125.0, 105.0)


def slicer_path() -> str | None:
    return shutil.which("prusa-slicer") or shutil.which("PrusaSlicer")


def slicer_version() -> str | None:
    exe = slicer_path()
    if not exe:
        return None
    out = subprocess.run([exe, "--help"], capture_output=True, text=True).stdout
    return out.splitlines()[0].strip() if out else None


def write_profile(path: Path, overrides: dict | None = None) -> Path:
    cfg = dict(GENERIC_PROFILE)
    cfg.update(overrides or {})
    path.write_text("".join(f"{k} = {v}\n" for k, v in cfg.items()))
    return path


def slice_stl(stl: Path, gcode: Path, profile: Path) -> dict:
    exe = slicer_path()
    if not exe:
        raise RuntimeError("PrusaSlicer is not installed")
    cmd = [exe, "--export-gcode", "--load", str(profile), "--center", f"{BED_CENTRE[0]},{BED_CENTRE[1]}",
           "--output", str(gcode), str(stl)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return {"returncode": r.returncode, "stdout": r.stdout[-2000:], "stderr": r.stderr[-2000:], "command": " ".join(cmd)}


# --------------------------------------------------------------------------
# G-code parsing
# --------------------------------------------------------------------------
@dataclass
class Layer:
    z: float
    segs: list = field(default_factory=list)  # (x0, y0, x1, y1, width, type)


_NUM = re.compile(r"([XYZEF])(-?\d*\.?\d+)")


def parse_gcode(path: Path):
    layers: dict[float, Layer] = {}
    x = y = z = e = 0.0
    rel_e = False
    width, typ = 0.45, "?"
    info = {"types": {}, "footer": {}}
    for line in Path(path).read_text(errors="ignore").splitlines():
        if line.startswith(";"):
            if line.startswith(";TYPE:"):
                typ = line[6:].strip()
            elif line.startswith(";WIDTH:"):
                width = float(line[7:])
            elif " = " in line:
                k, v = line[1:].split(" = ", 1)
                k = k.strip()
                if k in ("filament used [mm]", "filament used [cm3]", "filament used [g]", "total filament used [g]",
                         "estimated printing time (normal mode)", "estimated first layer printing time (normal mode)"):
                    info["footer"][k] = v.strip()
            continue
        code = line.split(";", 1)[0].strip()
        if not code:
            continue
        if code.startswith("M83"):
            rel_e = True
        elif code.startswith("M82"):
            rel_e = False
        elif code.startswith("G92"):
            for a, v in _NUM.findall(code):
                if a == "E":
                    e = float(v)
        elif code.startswith("G1") or code.startswith("G0"):
            nx, ny, nz, ne = x, y, z, None
            for a, v in _NUM.findall(code):
                if a == "X":
                    nx = float(v)
                elif a == "Y":
                    ny = float(v)
                elif a == "Z":
                    nz = float(v)
                elif a == "E":
                    ne = float(v)
            de = 0.0
            if ne is not None:
                de = ne if rel_e else ne - e
                if not rel_e:
                    e = ne
            if de > 1e-6:
                info.setdefault("filament_mm_by_type", {})
                info["filament_mm_by_type"][typ] = info["filament_mm_by_type"].get(typ, 0.0) + de
                if "upport" in typ:
                    zk = round(nz, 3)
                    info.setdefault("support_filament_mm_by_z", {})
                    info["support_filament_mm_by_z"][zk] = info["support_filament_mm_by_z"].get(zk, 0.0) + de
            if de > 1e-6 and (nx != x or ny != y):
                lay = layers.setdefault(round(nz, 3), Layer(round(nz, 3)))
                lay.segs.append((x, y, nx, ny, width, typ))
                info["types"][typ] = info["types"].get(typ, 0.0) + float(np.hypot(nx - x, ny - y))
            x, y, z = nx, ny, nz
    return [layers[k] for k in sorted(layers)], info


# --------------------------------------------------------------------------
# toolpath versus model cross-section
# --------------------------------------------------------------------------
def audit(stl_print: Path, gcode: Path, heights=None, px: float = 0.05, tol: float = 0.2, thin_mm: float = 2.4,
          out_png: Path | None = None) -> dict:
    """Compare laid plastic with the model section at several heights."""
    mesh = trimesh.load(stl_print, force="mesh")
    layers, info = parse_gcode(gcode)
    b = mesh.bounds
    off = np.array([BED_CENTRE[0] - 0.5 * (b[0, 0] + b[1, 0]), BED_CENTRE[1] - 0.5 * (b[0, 1] + b[1, 1])])
    x0, y0 = b[0, 0] - 2.0, b[0, 1] - 2.0
    nx, ny = int(np.ceil((b[1, 0] - b[0, 0] + 4.0) / px)), int(np.ceil((b[1, 1] - b[0, 1] + 4.0) / px))
    zs = np.array([l.z for l in layers])
    if heights is None:
        heights = [0.2, 1.0, 2.0, 4.0, 6.0, 8.0, 10.0, 11.0, 11.8]
    k_tol = max(1, int(round(tol / px)))
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k_tol + 1, 2 * k_tol + 1))
    rows, panels = [], []
    for h in heights:
        i = int(np.argmin(np.abs(zs - h)))
        lay = layers[i]
        laid = np.zeros((ny, nx), np.uint8)
        for (ax, ay, bx, by, w, typ) in lay.segs:
            p0 = (int(round((ax - off[0] - x0) / px)), int(round((ay - off[1] - y0) / px)))
            p1 = (int(round((bx - off[0] - x0) / px)), int(round((by - off[1] - y0) / px)))
            cv2.line(laid, p0, p1, 1, thickness=max(1, int(round(w / px))))
        sec = mesh.section(plane_origin=[0, 0, lay.z - 0.1], plane_normal=[0, 0, 1])
        model = np.zeros((ny, nx), np.uint8)
        if sec is not None:
            planar, T = sec.to_planar()
            for poly in planar.polygons_full:
                def ring(c):
                    c3 = np.column_stack([np.asarray(c), np.zeros(len(c)), np.ones(len(c))])
                    w3 = (T @ c3.T).T[:, :2]
                    return np.round(np.column_stack([(w3[:, 0] - x0) / px, (w3[:, 1] - y0) / px])).astype(np.int32)
                cv2.fillPoly(model, [ring(poly.exterior.coords)] + [ring(r.coords) for r in poly.interiors], 1)
        near_laid = cv2.dilate(laid, ker) > 0
        # sparse infill legitimately leaves voids inside thick regions, so "missing" is judged
        # only on thin features (narrower than thin_mm) and on the outline band of the section
        k_thin = max(3, int(round(thin_mm / px)) | 1)
        thick = cv2.morphologyEx(model, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_thin, k_thin)))
        thin = (model > 0) & (thick == 0)
        missing = thin & ~near_laid
        k_band = max(1, int(round(0.3 / px)))
        band = (model > 0) & (cv2.erode(model, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k_band + 1, 2 * k_band + 1))) == 0)
        excess = (laid > 0) & (cv2.dilate(model, ker) == 0)
        rows.append({
            "z_print_mm": float(lay.z), "model_area_mm2": float(model.sum() * px * px), "laid_area_mm2": float(laid.sum() * px * px),
            "thin_feature_area_mm2": float(thin.sum() * px * px),
            "missing_mm2": float(missing.sum() * px * px), "excess_mm2": float(excess.sum() * px * px),
            "missing_fraction_of_thin": float(missing.sum() / max(1, thin.sum())),
            "outline_covered_fraction": float((band & near_laid).sum() / max(1, band.sum())),
        })
        if out_png is not None:
            rgb = np.full((ny, nx, 3), 255, np.uint8)
            rgb[model > 0] = (205, 205, 205)
            rgb[(laid > 0) & (model > 0)] = (60, 60, 60)
            rgb[missing] = (40, 40, 230)  # red (BGR): model solid, no plastic
            rgb[excess] = (230, 120, 20)  # blue: plastic in an opening
            panels.append(cv2.resize(rgb[::-1], None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))
    if out_png is not None and panels:
        out_png.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(out_png), np.vstack(panels))
    types = {k: round(v, 1) for k, v in sorted(info["types"].items())}
    return {
        "layers": len(layers), "layer_heights_checked": rows, "extrusion_length_by_type_mm": types,
        "support_material_used": any("upport" in k for k in types), "slicer_footer": info["footer"],
        "worst_missing_mm2": max(r["missing_mm2"] for r in rows), "worst_excess_mm2": max(r["excess_mm2"] for r in rows),
        "min_outline_covered_fraction": min(r["outline_covered_fraction"] for r in rows),
        "definitions": {
            "missing": f"model features narrower than {thin_mm} mm with no extrusion within {tol} mm (a dropped thin wall or blade)",
            "excess": f"extrusion more than {tol} mm outside the model section (plastic in an opening)",
            "outline_covered_fraction": "share of a 0.3 mm band inside the section outline that has extrusion within tol",
        },
    }


def support_whatif(stl: Path, cache: Path, plate_top_mm: float, thresholds=(0, 45, 40, 35)) -> dict:
    """Slice the same STL with automatic supports switched ON (everything else as GENERIC_PROFILE).

    The release is meant to print WITHOUT supports; this records what the
    slicer's own support generator would add if a user left supports on:
    the volume of support plastic and how much of it lies in the layers of the
    perforated plate (z <= plate_top_mm in the print frame), i.e. inside the
    letter channels.  Threshold 0 is PrusaSlicer's automatic overhang
    detection; a threshold t supports surfaces flatter than t deg from the
    horizontal, i.e. leaning more than (90 - t) deg from the build direction.
    """
    import math

    area = math.pi * (float(GENERIC_PROFILE["filament_diameter"]) / 2.0) ** 2
    out = {"profile_changes": {"support_material": "1", "support_material_auto": "1"}, "runs": []}
    for t in thresholds:
        prof = write_profile(cache / f"support_t{t}.ini", {"support_material": "1", "support_material_auto": "1",
                                                           "support_material_threshold": str(t)})
        g = cache / f"support_t{t}.gcode"
        run = slice_stl(stl, g, prof)
        rec = {"threshold_deg": t, "meaning": ("PrusaSlicer automatic detection" if t == 0 else
                                               f"support where a surface leans more than {90 - t} deg from the build direction"),
               "returncode": run["returncode"]}
        if run["returncode"] == 0 and g.exists():
            _, info = parse_gcode(g)
            fil = info.get("filament_mm_by_type", {})
            byz = info.get("support_filament_mm_by_z", {})
            rec["support_cm3_by_type"] = {k: v * area / 1000.0 for k, v in fil.items() if "upport" in k}
            rec["support_cm3"] = sum(rec["support_cm3_by_type"].values())
            rec["support_cm3_in_plate_layers"] = sum(v for z, v in byz.items() if z <= plate_top_mm + 1e-6) * area / 1000.0
            rec["support_cm3_above_plate"] = sum(v for z, v in byz.items() if z > plate_top_mm + 1e-6) * area / 1000.0
            rec["support_layer_z_range_mm"] = [min(byz), max(byz)] if byz else None
        out["runs"].append(rec)
    return out
