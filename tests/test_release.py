"""Checks on the EXPORTED release files (skipped until build_release.py has been run)."""
import json
from pathlib import Path

import numpy as np
import pytest

from nameplate_slim.config import RELEASE
from nameplate_slim.design import DEG, build_design
from nameplate_slim.optics import Eye, eye_position

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "slim"
NAME = "nameplate_JV-S1"
STL_PRINT = OUT / "stl" / f"{NAME}_print.stl"
STL_DESIGN = OUT / "stl" / f"{NAME}_design.stl"
STEP = OUT / "step" / f"{NAME}.step"

pytestmark = pytest.mark.skipif(not (STL_PRINT.exists() and STL_DESIGN.exists() and STEP.exists()),
                                reason="release files not built yet (run scripts/build_release.py)")


@pytest.fixture(scope="module")
def meshes():
    import trimesh

    return trimesh.load(STL_DESIGN, force="mesh"), trimesh.load(STL_PRINT, force="mesh")


def test_mesh_is_one_watertight_body_with_release_dimensions(meshes):
    design, printed = meshes
    p = RELEASE
    for m in (design, printed):
        assert m.is_watertight and m.is_winding_consistent
        assert len(m.split(only_watertight=False)) == 1
        assert m.volume > 0
        assert np.count_nonzero(m.area_faces < 1e-10) == 0
    ext = design.extents
    assert ext[0] == pytest.approx(203.2, abs=0.01)  # nominal 8 in overall length, not silently shortened
    assert ext[1] == pytest.approx(p.depth + p.foot_depth, abs=0.01) and ext[1] <= 38.1
    assert ext[2] == pytest.approx(p.height, abs=0.01) and 38.0 <= ext[2] <= 50.0
    assert design.bounds[0][1] == pytest.approx(-p.foot_depth, abs=0.01)  # foot in FRONT of the plate
    assert design.bounds[0][2] == pytest.approx(0.0, abs=0.01)


def test_print_stl_is_the_same_solid_lying_on_its_back(meshes):
    design, printed = meshes
    p = RELEASE
    assert printed.volume == pytest.approx(design.volume, rel=1e-6)
    assert printed.extents[0] == pytest.approx(203.2, abs=0.01)
    assert printed.extents[1] == pytest.approx(p.height, abs=0.01)  # the 47 mm height lies along the bed
    assert printed.extents[2] == pytest.approx(p.depth + p.foot_depth, abs=0.01)  # build height
    assert printed.bounds[0][2] == pytest.approx(0.0, abs=0.01)  # back face on the bed
    # no scaling: same triangle count and the same sorted edge lengths
    assert len(printed.faces) == len(design.faces)
    assert np.allclose(np.sort(printed.edges_unique_length), np.sort(design.edges_unique_length), atol=1e-6)


def test_brep_and_mesh_volumes_agree():
    rep = json.loads((OUT / "metrics" / f"build_{NAME}.json").read_text())
    assert rep["valid"] is True
    assert rep["files"]["volume_brep_vs_mesh"]["rel_diff"] < 2e-3
    assert max(rep["loose_solids_mm3"], default=0.0) < 2.0  # nothing but crumbs was dropped
    assert rep["tip_angle_forward_deg"] > 20 and rep["tip_angle_backward_deg"] > 20


def test_both_words_read_at_their_design_eyes(meshes):
    """Independent of the simulator: rays against the exported triangles."""
    from nameplate_slim import verify

    design_mesh, _ = meshes
    d = build_design(RELEASE, with_tools=False)
    cam = dict(width=1400, height=460, mm_per_px=0.16)
    r0 = verify.score_both(design_mesh, d, 0.0, RELEASE.el_nom, 700.0, cam_kw=cam)
    r45 = verify.score_both(design_mesh, d, 45.0, RELEASE.el_nom, 700.0, cam_kw=cam)
    # VOGLER straight ahead, JARED from +45 deg; each target met by its own word ...
    for r, w in ((r0, "front"), (r45, "side")):
        assert r[w]["precision"] >= 0.85 and r[w]["recall"] >= 0.85 and r[w]["iou"] >= 0.80
        assert r[w]["min_glyph_recall"] >= 0.75
    # ... and NOT by the other word (guards against swapped or mirrored views)
    assert r0["side"]["iou"] < 0.5 and r45["front"]["iou"] < 0.5
    assert r0["front"]["other_word_leak"] < 0.05 and r45["side"]["other_word_leak"] < 0.05


def test_mirrored_target_scores_worse(meshes):
    """Handedness of the released part: the un-mirrored word must fit far better than its mirror image."""

    from nameplate_slim import verify
    from nameplate_slim.camera import Camera

    design_mesh, _ = meshes
    d = build_design(RELEASE, with_tools=False)
    for az, word in ((0.0, d.layout.front), (45.0, d.layout.side)):
        cam = Camera.looking_at(Eye(az * DEG, RELEASE.el_nom * DEG, 700.0), RELEASE.ref, width=1400, height=460, mm_per_px=0.16)
        seen = verify.seen_from_mesh(design_mesh, cam, 1)
        tgt = verify.project_shape(cam, word.shape)
        face = verify.plane_rect(cam, -RELEASE.length / 2, RELEASE.length / 2, 0.0, RELEASE.height)
        good = verify.soft_confusion(seen * face, tgt)["iou"]
        from shapely import affinity

        mirror = affinity.scale(word.shape, xfact=-1.0, origin=((word.bounds[0] + word.bounds[2]) / 2, 0))
        bad = verify.soft_confusion(seen * face, verify.project_shape(cam, mirror))["iou"]
        assert good > 0.85 and bad < 0.55


def test_brep_rays_agree_with_mesh_rays(meshes):
    """Second, independent ray engine: OpenCascade line/solid intersection on the STEP solid."""
    import cadquery as cq
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector

    design_mesh, _ = meshes
    shape = cq.importers.importStep(str(STEP)).val()
    inter = IntCurvesFace_ShapeIntersector()
    inter.Load(shape.wrapped, 1e-6)
    rng = np.random.default_rng(20261127)
    p = RELEASE
    agree = total = 0
    for az in (0.0, 45.0):
        e = eye_position(Eye(az * DEG, p.el_nom * DEG, 700.0), p.ref)
        pts = np.column_stack([rng.uniform(-95, 95, 150), np.zeros(150), rng.uniform(p.z_base + 1, p.z_base + p.cap_front - 1, 150)])
        dirs = pts - e
        dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
        mesh_hit = design_mesh.ray.intersects_any(np.repeat(e[None], len(dirs), 0), dirs)
        for dvec, mh in zip(dirs, mesh_hit):
            inter.Perform(gp_Lin(gp_Pnt(*map(float, e)), gp_Dir(*map(float, dvec))), 0.0, 5000.0)
            agree += int((inter.NbPnt() > 0) == bool(mh))
            total += 1
    assert agree / total >= 0.985, f"BRep and mesh disagree on {total - agree} of {total} rays"
