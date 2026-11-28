"""Authoritative solid model (CadQuery / OpenCascade BRep).

The printable part is   body  -  U cutters,   where
  body    = plate box  +  integrated wedge foot in front of it, and
  cutter  = ruled loft between a front polygon (just ahead of the front face)
            and a back polygon (just behind the back face), vertex to vertex,
            exactly the solids described in tools.py.

Nothing here comes from voxels or meshes; the slice-stack model only *reads*
the same cutter polygons to predict what the eye will see.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import cadquery as cq
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopTools import TopTools_ListOfShape

from .design import Design, DesignParams

EXT_FRONT = 0.8  # cutters start this far in front of the front face (mm)
EXT_BACK = 0.8  # ... and end this far behind the back face


# --------------------------------------------------------------------------
# primitives
# --------------------------------------------------------------------------
def plate_solid(p: DesignParams) -> cq.Solid:
    """Plate: x in [-L/2, L/2], y in [0, depth], z in [0, height]."""
    return cq.Solid.makeBox(p.length, p.depth, p.height, cq.Vector(-p.length / 2, 0.0, 0.0))


def foot_solid(p: DesignParams, overlap: float = 0.0) -> cq.Solid | None:
    """Wedge foot in front of the plate (profile in the YZ plane, extruded along X).

    Profile (y, z): nose bottom (-F, 0) -> plate (overlap, 0) -> (overlap, h_back)
    -> (0, h_back) -> nose top (-F, h_front).  ``overlap`` > 0 lets the foot bite
    into the plate so a boolean fuse has volume to work with.
    """
    if p.foot_depth <= 0:
        return None
    F, hb, hf = p.foot_depth, p.foot_h_back, p.foot_h_front
    pts = [(-F, 0.0), (overlap, 0.0), (overlap, hb), (0.0, hb), (-F, hf)]
    wire = cq.Wire.makePolygon([cq.Vector(-p.length / 2, y, z) for y, z in pts], close=True)
    face = cq.Face.makeFromWires(wire)
    return cq.Solid.extrudeLinear(face, cq.Vector(p.length, 0, 0))


def body_solid(p: DesignParams) -> cq.Shape:
    plate = plate_solid(p)
    foot = foot_solid(p, overlap=1.0)
    if foot is None:
        return plate
    return unify(plate.fuse(foot))


def cutter_solid(piece, y_front: float = -EXT_FRONT, y_back: float | None = None) -> cq.Solid:
    """Ruled loft through three cutter cross-sections.

    y_front          just ahead of the front face  (nominal sight-line cone)
    piece.y_relief   just behind the front face    (still nominal: exact lip)
    y_back           just behind the back face     (nominal + clearance-limited relief)
    """
    y_back = piece.depth + EXT_BACK if y_back is None else y_back
    wires = []
    for y in (y_front, piece.y_relief, y_back):
        sec = piece.section(y)
        wires.append(cq.Wire.makePolygon([cq.Vector(float(x), float(y), float(z)) for x, z in sec], close=True))
    return cq.Solid.makeLoft(wires, ruled=True)


# --------------------------------------------------------------------------
# booleans
# --------------------------------------------------------------------------
def _list(shapes) -> TopTools_ListOfShape:
    lst = TopTools_ListOfShape()
    for s in shapes:
        lst.Append(s.wrapped if hasattr(s, "wrapped") else s)
    return lst


def cut_many(obj: cq.Shape, tools: list, fuzzy: float = 1e-5, parallel: bool = True) -> cq.Shape:
    """obj minus the union of ``tools`` in one General-Fuse pass."""
    op = BRepAlgoAPI_Cut()
    op.SetArguments(_list([obj]))
    op.SetTools(_list(tools))
    op.SetFuzzyValue(fuzzy)
    op.SetRunParallel(parallel)
    op.Build()
    if not op.IsDone() or (hasattr(op, "HasErrors") and op.HasErrors()):
        raise RuntimeError("boolean cut failed")
    return cq.Shape.cast(op.Shape())


def unify(shape: cq.Shape) -> cq.Shape:
    """Merge coplanar faces / collinear edges left behind by booleans."""
    up = ShapeUpgrade_UnifySameDomain(shape.wrapped, True, True, True)
    up.Build()
    return cq.Shape.cast(up.Shape())


def is_valid(shape: cq.Shape) -> bool:
    return bool(BRepCheck_Analyzer(shape.wrapped).IsValid())


def volume(shape: cq.Shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape.wrapped, props)
    return float(props.Mass())


def solids(shape: cq.Shape) -> list:
    return list(shape.Solids())


# --------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------
@dataclass
class BuildLog:
    steps: list = field(default_factory=list)

    def add(self, name: str, **kw):
        rec = {"step": name, **kw}
        self.steps.append(rec)
        return rec


def build_part(design: Design, log: BuildLog | None = None, group: str = "glyph", verbose: bool = False,
               x_window: tuple[float, float] | None = None, body: cq.Shape | None = None) -> cq.Shape:
    """Cut every channel out of the body.

    group="glyph": one boolean per glyph (11 passes) with a validity check
    after each; group="all": a single pass.  ``x_window`` restricts the build
    to cutters whose front polygon intersects [x0, x1] (used for coupons).
    """
    p = design.params
    log = log or BuildLog()
    part = body if body is not None else body_solid(p)
    v0 = volume(part)
    log.add("body", volume=v0, valid=is_valid(part))
    bo = design.body_override
    if bo is not None and bo.layers is not None:
        # hollow candidate: only thin masks at the listed depths plus a perimeter frame remain
        ys = sorted(bo.layers)
        for (a0, a1), (b0, b1) in zip(ys[:-1], ys[1:]):
            cavity = cq.Solid.makeBox(p.length - 2 * bo.frame, b0 - a1, p.height - 2 * bo.frame,
                                      cq.Vector(-p.length / 2 + bo.frame, a1, bo.frame))
            part = cut_many(part, [cavity])
        log.add("cavity", volume=volume(part), valid=is_valid(part))
    pieces = list(design.tools)
    if x_window is not None:
        pieces = [t for t in pieces if t.front[:, 0].max() >= x_window[0] and t.front[:, 0].min() <= x_window[1]]
    if group == "all":
        groups = {"all": pieces}
    else:
        groups = {}
        for t in pieces:
            groups.setdefault((t.family, t.glyph_index, t.glyph), []).append(t)
    for key, grp in groups.items():
        t0 = time.time()
        cutters = [cutter_solid(t) for t in grp]
        bad = [i for i, c in enumerate(cutters) if not is_valid(c)]
        if bad:
            raise RuntimeError(f"invalid cutter(s) {bad} in group {key}")
        before = part
        part = cut_many(part, cutters)
        chk = manifold_check(part)
        missed = cutters_missed(part, grp)
        retries = []
        if not chk["ok"] or missed:
            # A boolean can return a BRep that passes BRepCheck yet is wrong: cut volume
            # left in place, internal faces, or one tool silently ignored.  Redo the group
            # one cutter at a time; a cutter that still fails is retried nudged by a few
            # microns, then with half its relief, then with none (the nominal sight-line
            # cone is always kept).  Everything done here is logged.
            part = before
            for t in grp:
                done = False
                for how, variant in (("as is", t), ("nudged +0.004 mm", _nudged(t, 0.004)), ("nudged -0.006 mm", _nudged(t, -0.006)),
                                     ("relief x0.5", _scaled(t, 0.5)), ("no relief", _scaled(t, 0.0))):
                    trial = cut_many(part, [cutter_solid(variant)])
                    if manifold_check(trial)["ok"] and cutter_removed(trial, variant):
                        part, done = trial, True
                        if how != "as is":
                            retries.append({"cell": int(t.cell), "glyph": t.glyph, "family": t.family, "fix": how})
                        break
                if not done:
                    raise RuntimeError(f"boolean failed for cutter cell {t.cell} of group {key}")
            chk = manifold_check(part)
            missed = cutters_missed(part, grp)
        ok = is_valid(part) and chk["ok"] and not missed
        rec = log.add("cut", group=str(key), n_cutters=len(cutters), volume=volume(part), valid=ok,
                      n_solids=len(solids(part)), mesh_check=chk, retries=retries, seconds=round(time.time() - t0, 2))
        if verbose:
            print(rec, flush=True)
        if not ok:
            raise RuntimeError(f"boolean produced an invalid shape at group {key}")
    # No face-merging pass here: the body was unified before cutting, and on the
    # finished part ShapeUpgrade_UnifySameDomain needs more than 11 GB of memory.
    log.add("final", volume=volume(part), valid=is_valid(part), n_solids=len(solids(part)),
            n_faces=len(part.Faces()), bbox=bbox(part))
    return part


def _scaled(piece, scale: float):
    import copy

    t = copy.copy(piece)
    t.shift = piece.shift * scale
    return t


def _nudged(piece, dx: float):
    """The same cutter moved sideways by a few microns (breaks an exact geometric coincidence)."""
    import copy

    t = copy.copy(piece)
    t.front = piece.front + [dx, 0.0]
    return t


class PointClassifier:
    """Inside / outside test against a BRep, independent of the boolean engine.

    OpenCascade's solid classifier is loaded once per solid (loading is the
    expensive part) and then asked point by point.
    """

    def __init__(self, part: cq.Shape):
        from OCP.BRepClass3d import BRepClass3d_SolidClassifier

        self._cls = []
        for s_ in solids(part):
            c = BRepClass3d_SolidClassifier()
            c.Load(s_.wrapped)
            self._cls.append(c)

    def inside(self, x: float, y: float, z: float) -> bool:
        from OCP.gp import gp_Pnt
        from OCP.TopAbs import TopAbs_IN

        q = gp_Pnt(float(x), float(y), float(z))
        for c in self._cls:
            c.Perform(q, 1e-6)
            if c.State() == TopAbs_IN:
                return True
        return False


def _probe_points(piece, depths=(0.3, 0.5, 0.92)) -> list:
    """Points well inside a cutter (several depths, away from its walls)."""
    from shapely.geometry import Polygon

    out = []
    for f in depths:
        y = f * piece.depth
        poly = Polygon(piece.section(y))
        core = poly.buffer(-0.35)
        for g in (core, poly):
            if not g.is_empty:
                q = g.representative_point()
                out.append((q.x, y, q.y))
                c = g.centroid
                if g.contains(c):
                    out.append((c.x, y, c.y))
                break
    return out


def cutters_missed(part: cq.Shape, pieces) -> list:
    """Cutters that were NOT really subtracted: a probe point inside the cutter is still inside material."""
    cls = PointClassifier(part)
    return [t for t in pieces if any(cls.inside(*q) for q in _probe_points(t))]


def cutter_removed(part: cq.Shape, piece) -> bool:
    return not cutters_missed(part, [piece])


def classify_points(part: cq.Shape, pts) -> list:
    """True for every point (x, y, z) that lies inside the solid."""
    cls = PointClassifier(part)
    return [cls.inside(*q) for q in pts]


def manifold_check(shape: cq.Shape, tol: float = 0.08, ang: float = 0.35, rel: float = 3e-3) -> dict:
    """Tessellate and test what BRepCheck does not: every mesh edge shared by exactly two
    triangles, and the mesh volume equal to the BRep volume."""
    import os
    import tempfile

    import numpy as np
    import trimesh

    path = tempfile.mktemp(suffix=".stl")
    try:
        cq.exporters.export(cq.Workplane(obj=shape), path, tolerance=tol, angularTolerance=ang)
        m = trimesh.load(path, force="mesh")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": repr(exc)[:120]}
    finally:
        if os.path.exists(path):
            os.remove(path)
    e = np.sort(m.edges, axis=1)
    _, cnt = np.unique(e, axis=0, return_counts=True)
    bad = int((cnt != 2).sum())
    vb, vm = volume(shape), float(m.volume)
    ok = bad == 0 and abs(vb - vm) <= rel * abs(vb)
    return {"ok": bool(ok), "non_manifold_edges": bad, "brep_volume": vb, "mesh_volume": vm}


def bbox(shape: cq.Shape) -> dict:
    """Exact bounding box, taken from the edges of the shape.

    OpenCascade's face boxes (also the "optimal" ones) cover the whole
    parameter rectangle of a trimmed surface, which for the ruled channel walls
    reaches about 1 mm beyond the back face.  Every face of this part is planar
    or a ruled patch between straight edges, so its extreme points lie on its
    edges and the box of the edges is the box of the solid.
    """
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer

    box_ = Bnd_Box()
    box_.SetGap(0.0)
    ex = TopExp_Explorer(shape.wrapped, TopAbs_EDGE)
    while ex.More():
        BRepBndLib.AddOptimal_s(ex.Current(), box_, False, False)
        ex.Next()
    x0, y0, z0, x1, y1, z1 = box_.Get()
    return {"xmin": x0, "xmax": x1, "ymin": y0, "ymax": y1, "zmin": z0, "zmax": z1,
            "length": x1 - x0, "depth": y1 - y0, "height": z1 - z0}
