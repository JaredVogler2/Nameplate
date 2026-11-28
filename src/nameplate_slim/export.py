"""Build, check and export a part (nameplate or coupon).

Coordinate frames of the files written here
-------------------------------------------
STEP                design frame: X length, Y depth (front y=0), Z up, mm.
<name>_print.stl    PRINT frame: the BACK face lies on the bed.
                    X_print = X,  Y_print = Z,  Z_print = depth - Y   (a rigid
                    rotation about X, no scaling).  This is the file to slice.
<name>_design.stl   design frame; same triangles, used for ray verification.
"""
from __future__ import annotations

import hashlib
import time
from pathlib import Path

import cadquery as cq
import numpy as np
import trimesh
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from . import cad
from .design import Design
from .typography import iter_polygons, layout_word

STL_LINEAR_TOL = 0.02  # mm
STL_ANGULAR_TOL = 0.2  # rad
PLA_DENSITY = 1.24  # g/cm^3


# --------------------------------------------------------------------------
# small CAD details
# --------------------------------------------------------------------------
def label_solids(text: str, font, cap: float, x_centre: float, y_centre: float, depth: float = 0.4) -> list:
    """Solids of a debossed identifier on the UNDERSIDE (z = 0), readable when the part is turned over."""
    word = layout_word(font, text, cap)
    b = word.bounds
    ox = x_centre - 0.5 * (b[0] + b[2])
    out = []
    for g in word.glyphs:
        for poly in iter_polygons(g.shape):
            def ring(r):
                # (u, v) -> (x, y) = (ox + u, y_centre + cap/2 - v): unmirrored when seen from below
                pts = [cq.Vector(ox + u, y_centre + 0.5 * cap - v, -0.2) for u, v in list(r.coords)[:-1]]
                return cq.Wire.makePolygon(pts, close=True)
            face = cq.Face.makeFromWires(ring(poly.exterior), [ring(r) for r in poly.interiors])
            out.append(cq.Solid.extrudeLinear(face, cq.Vector(0, 0, depth + 0.2)))
    return out


def chamfered_body(p, c_show: float = 0.8, c_bed: float = 0.4) -> cq.Shape:
    """Body with small chamfers on the visible outer edges and an elephant-foot chamfer on the bed face."""
    body = cad.body_solid(p)

    def pick(pred):
        return [e for e in body.Edges() if pred(e.Center(), e)]

    L, D, H = p.length, p.depth, p.height
    eps = 1e-3

    def is_along(e, axis):
        a, b = e.startPoint(), e.endPoint()
        d = (b - a)
        return abs(abs(getattr(d, axis)) - d.Length) < 1e-6 and d.Length > 1.0

    show = pick(lambda c, e: (abs(c.y) < eps and abs(c.z - H) < eps and is_along(e, "x"))  # top front edge
                or (abs(c.y) < eps and abs(abs(c.x) - L / 2) < eps and is_along(e, "z")))  # front vertical ends
    bed = pick(lambda c, e: abs(c.y - D) < eps)  # perimeter of the back (bed) face
    out = body
    try:
        if show and c_show > 0:
            out = cq.Workplane(obj=out).newObject(show).chamfer(c_show).val()
        bed = [e for e in out.Edges() if abs(e.Center().y - D) < eps]
        if bed and c_bed > 0:
            out = cq.Workplane(obj=out).newObject(bed).chamfer(c_bed).val()
    except Exception:  # noqa: BLE001 - chamfers are cosmetic; never let them stop a build
        return body
    return out if cad.is_valid(out) else body


# --------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------
def build(design: Design, label: str | None = None, chamfer: bool = True, verbose: bool = False) -> tuple[cq.Shape, dict]:
    """Full boolean build.  Returns (main solid, report)."""
    p = design.params
    log = cad.BuildLog()
    t0 = time.time()
    part = cad.build_part(design, log, verbose=verbose, body=chamfered_body(p) if chamfer else None)
    if label:
        from .config import ARCHIVO
        from .typography import FontSpec

        font = FontSpec("Archivo 700/100", ARCHIVO, (("wght", 700.0), ("wdth", 100.0)))
        y_c = -0.5 * p.foot_depth if p.foot_depth > 6 else 0.5 * p.depth
        part = cad.cut_many(part, label_solids(label, font, 5.0, 0.0, y_c))
    sol = sorted(cad.solids(part), key=lambda s: -s.Volume())
    main, loose = sol[0], sol[1:]
    report = {
        "seconds": round(time.time() - t0, 1),
        "valid": cad.is_valid(main),
        "n_solids_before_drop": len(sol),
        "loose_solids_mm3": [round(float(s.Volume()), 3) for s in loose],
        "n_faces": len(main.Faces()),
        "bbox": cad.bbox(main),
        "volume_mm3": float(main.Volume()),
        "steps": log.steps,
        "boolean_retries": [r for st in log.steps for r in st.get("retries", [])],
        "final_manifold_check": cad.manifold_check(main),
    }
    report.update(mass_properties(main, p))
    report["model_agreement"] = model_agreement(main, design)
    return main, report


def model_agreement(shape: cq.Shape, design: Design, n: int = 800, seed: int = 20261127, margin: float = 0.45) -> dict:
    """Whole-part cross-check that does not use the boolean engine.

    Random points in the plate are classified solid / free by the slice model
    of the cutters (points closer than ``margin`` to any model boundary are
    skipped) and by OpenCascade's solid classifier on the finished BRep.  Any
    disagreement means a boolean went wrong.
    """
    from scipy import ndimage

    from .evaluate import simulate

    p = design.params
    st = simulate(design, px=0.2, dy=0.25)
    g = st.grid
    plate = np.flatnonzero((st.ys >= 0) & (st.ys <= p.depth))
    sol = st.solid[plate].astype(bool)
    k = max(1, int(round(margin / g.px)))
    core_solid = ndimage.binary_erosion(sol, iterations=k)
    core_free = ndimage.binary_erosion(~sol, iterations=k)
    rng = np.random.default_rng(seed)
    pts, want = [], []
    tries = 0
    while len(pts) < n and tries < 200000:
        tries += 1
        i = rng.integers(1, len(plate) - 1)
        x = rng.uniform(-p.length / 2 + 1.0, p.length / 2 - 1.0)
        z = rng.uniform(1.0, p.height - 1.0)
        c, r = int((x - g.x0) / g.px), int((z - g.z0) / g.px)
        if core_solid[i, r, c] or core_free[i, r, c]:
            pts.append((x, float(st.ys[plate[i]]), z))
            want.append(bool(core_solid[i, r, c]))
    got = cad.classify_points(shape, pts)
    bad = [(tuple(round(float(v), 2) for v in q), w) for q, w, h in zip(pts, want, got) if w != h]
    return {"points": len(pts), "solid_points": int(sum(want)), "disagreements": len(bad), "examples": bad[:10],
            "note": "model says solid/free (>= %.2f mm from any boundary) vs BRep solid classifier" % margin}


def desk_contact_y(shape: cq.Shape, tol: float = 1e-4) -> tuple[float, float]:
    """Front and back limit (y) of the faces that actually touch the desk (plane z = 0).

    Taken from the finished solid, so chamfers on the bottom edges are included
    (the 0.4 mm chamfer round the back face moves the rear contact edge forward).
    """
    ys = []
    for f in shape.Faces():
        bb = f.BoundingBox()
        if abs(bb.zmin) < tol and abs(bb.zmax) < tol:
            ys += [bb.ymin, bb.ymax]
    if not ys:
        raise ValueError("no face lies on the desk plane z = 0")
    return float(min(ys)), float(max(ys))


def mass_properties(shape: cq.Shape, p) -> dict:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape.wrapped, props)
    c = props.CentreOfMass()
    com = [c.X(), c.Y(), c.Z()]
    y_front, y_back = desk_contact_y(shape)
    tip_fwd = float(np.degrees(np.arctan2(com[1] - y_front, com[2])))
    tip_back = float(np.degrees(np.arctan2(y_back - com[1], com[2])))
    vol = float(props.Mass())
    return {
        "centre_of_mass_mm": com,
        "support_polygon_y_mm": [y_front, y_back],
        "support_polygon_note": "y range of the faces lying on the desk plane, taken from the solid (bottom-edge chamfers included)",
        "tip_angle_forward_deg": tip_fwd,
        "tip_angle_backward_deg": tip_back,
        "mass_solid_g": vol / 1000.0 * PLA_DENSITY,
    }


def write_step(shape: cq.Shape, path: Path, name: str, timestamp: str) -> None:
    """STEP export with CadQuery's settings, but a fixed header and product name.

    CadQuery stamps the current time into the header and OpenCascade numbers
    the product per process; both are fixed here so that a rebuild of the same
    geometry writes a byte-identical file.
    """
    from OCP.APIHeaderSection import APIHeaderSection_MakeHeader
    from OCP.Interface import Interface_Static
    from OCP.StepBasic import StepBasic_Product
    from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
    from OCP.TCollection import TCollection_HAsciiString

    w = STEPControl_Writer()
    Interface_Static.SetIVal_s("write.surfacecurve.mode", 1)
    Interface_Static.SetIVal_s("write.precision.mode", 0)
    Interface_Static.SetCVal_s("xstep.cascade.unit", "MM")
    Interface_Static.SetCVal_s("write.step.unit", "MM")
    w.Transfer(shape.wrapped, STEPControl_AsIs)
    model = w.Model()
    for i in range(1, model.NbEntities() + 1):
        ent = model.Value(i)
        if ent.IsKind(StepBasic_Product.get_type_descriptor_s()):
            ent.SetId(TCollection_HAsciiString(name))
            ent.SetName(TCollection_HAsciiString(name))
    header = APIHeaderSection_MakeHeader(model)
    header.SetName(TCollection_HAsciiString(name))
    header.SetTimeStamp(TCollection_HAsciiString(timestamp))
    from OCP.IFSelect import IFSelect_ReturnStatus

    if w.Write(str(path)) != IFSelect_ReturnStatus.IFSelect_RetDone:
        raise RuntimeError(f"STEP export failed: {path}")


# --------------------------------------------------------------------------
# export + mesh checks
# --------------------------------------------------------------------------
def to_print_frame(mesh: trimesh.Trimesh, depth: float) -> trimesh.Trimesh:
    m = mesh.copy()
    v = m.vertices
    m.vertices = np.stack([v[:, 0], v[:, 2], depth - v[:, 1]], axis=1)
    m.invert() if m.volume < 0 else None
    return m


def mesh_report(mesh: trimesh.Trimesh) -> dict:
    areas = mesh.area_faces
    return {
        "triangles": int(len(mesh.faces)),
        "watertight": bool(mesh.is_watertight),
        "winding_consistent": bool(mesh.is_winding_consistent),
        "euler_number": int(mesh.euler_number),
        "bodies": int(len(mesh.split(only_watertight=False))),
        "degenerate_triangles": int(np.count_nonzero(areas < 1e-10)),
        "volume_mm3": float(mesh.volume),
        "bounds_mm": mesh.bounds.tolist(),
        "extents_mm": mesh.extents.tolist(),
    }


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def export(shape: cq.Shape, design: Design, out_step: Path, out_stl_print: Path, out_stl_design: Path) -> dict:
    out_step.parent.mkdir(parents=True, exist_ok=True)
    out_stl_print.parent.mkdir(parents=True, exist_ok=True)
    out_stl_design.parent.mkdir(parents=True, exist_ok=True)
    from .config import RELEASE_DATE

    write_step(shape, out_step, out_step.stem, f"{RELEASE_DATE}T00:00:00")
    cq.exporters.export(cq.Workplane(obj=shape), str(out_stl_design), tolerance=STL_LINEAR_TOL, angularTolerance=STL_ANGULAR_TOL)
    m = trimesh.load(out_stl_design, force="mesh")
    mp = to_print_frame(m, design.params.depth)
    mp.export(out_stl_print)
    rep_d, rep_p = mesh_report(m), mesh_report(mp)
    return {
        "tessellation": {"linear_mm": STL_LINEAR_TOL, "angular_rad": STL_ANGULAR_TOL},
        "step": {"path": str(out_step), "sha256": sha256(out_step), "bytes": out_step.stat().st_size},
        "stl_print": {"path": str(out_stl_print), "sha256": sha256(out_stl_print), "bytes": out_stl_print.stat().st_size, **rep_p},
        "stl_design": {"path": str(out_stl_design), "sha256": sha256(out_stl_design), "bytes": out_stl_design.stat().st_size, **rep_d},
        "volume_brep_vs_mesh": {"brep_mm3": float(shape.Volume()), "mesh_mm3": rep_d["volume_mm3"],
                                "rel_diff": abs(rep_d["volume_mm3"] - float(shape.Volume())) / float(shape.Volume())},
    }
