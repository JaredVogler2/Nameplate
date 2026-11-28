"""Stage 01 gate: frames, handedness, parallax and the anamorphic layout law."""
import numpy as np
import pytest
from shapely.geometry import box

from nameplate_slim.camera import Camera
from nameplate_slim.design import DEG, DesignParams
from nameplate_slim.optics import ORTHO_DIST, Eye, ObliqueMap, channel_transmission, eye_position, project_to_plane
from nameplate_slim.raster import Grid, fill_polygons
from nameplate_slim.stack import Body, Family, build_stack

REF = (0.0, 0.0, 25.0)


def test_frame_is_right_handed_and_viewer_axes():
    front = Eye(0.0, 0.0, 700.0)
    side = Eye(45 * DEG, 0.0, 700.0)
    # front viewer stands at -Y and looks along +Y; +X is on the viewer's right
    assert np.allclose(eye_position(front, REF), [0.0, -700.0, 25.0])
    assert np.allclose(front.view_dir(), [0, 1, 0])
    assert np.allclose(front.right_axis(), [1, 0, 0])
    assert np.allclose(np.cross(front.right_axis(), front.view_dir()), [0, 0, 1])  # X x Y = Z
    # right-oblique viewer: at (D sin t, -D cos t, z), horizontal image axis u = x cos t + y sin t
    e = eye_position(side, REF)
    assert e[0] > 0 and e[1] < 0
    assert np.allclose(e[:2], [700 * np.sin(45 * DEG), -700 * np.cos(45 * DEG)])
    assert np.allclose(side.right_axis(), [np.cos(45 * DEG), np.sin(45 * DEG), 0.0])
    assert np.allclose(side.up_axis(), [0, 0, 1])


def test_oblique_ray_moves_minus_x_by_depth_times_tan():
    """x_back = x_front - (y_b - y_f) tan(theta): 12 mm of depth = 12 mm of parallax at 45 deg, none at 0."""
    for theta, expect in ((45.0, -12.0), (0.0, 0.0), (30.0, -12.0 * np.tan(30 * DEG))):
        e = eye_position(Eye(theta * DEG, 0.0, ORTHO_DIST), REF)
        back = project_to_plane(e, np.array([[10.0, 0.0, 25.0]]), 12.0)[0]
        assert back[0] - 10.0 == pytest.approx(expect, abs=1e-4)
        assert back[2] == pytest.approx(25.0, abs=1e-4)


def test_camera_is_not_mirrored():
    """An asymmetric marker must land on the correct side of both pictures."""
    for az in (0.0, 45.0):
        cam = Camera.looking_at(Eye(az * DEG, 10 * DEG, 700.0), REF, width=800, height=400, mm_per_px=0.3)
        left = cam.project(np.array([-50.0, 0.0, 25.0]))
        right = cam.project(np.array([+50.0, 0.0, 25.0]))
        high = cam.project(np.array([0.0, 0.0, 45.0]))
        low = cam.project(np.array([0.0, 0.0, 5.0]))
        assert right[0] > left[0], "plate +X must appear on the viewer's right"
        assert high[1] < low[1], "up must be up (row index decreases upward)"
    # for the oblique viewer, a point further back (+Y) also shifts to the right: u = x cos t + y sin t
    cam = Camera.looking_at(Eye(45 * DEG, 0.0, 700.0), REF, width=800, height=400, mm_per_px=0.3)
    assert cam.project(np.array([0.0, 12.0, 25.0]))[0] > cam.project(np.array([0.0, 0.0, 25.0]))[0]


def _letter_f():
    # an "F": stem on the LEFT, arms pointing RIGHT -- unmistakable when mirrored
    return box(-10, 5, -6, 35).union(box(-6, 31, 8, 35)).union(box(-6, 19, 4, 23))


def test_asymmetric_letter_reads_unmirrored_from_both_eyes():
    body = Body(length=60.0, depth=8.0, height=40.0)
    grid = Grid.from_extent((-45, 45), (-2, 44), 0.1)
    for az in (0.0, 45.0):
        eye = Eye(az * DEG, 0.0, 700.0)
        fam = Family("w", _letter_f(), None, eye, REF)
        st = build_stack(body, [fam], grid, dy=0.25)
        seen = st.view(fam.eye_pos())  # image on the front plane, column index grows with +X
        x, z = grid.x, grid.z
        inside = np.zeros_like(seen)
        inside[np.ix_((z > 1) & (z < 39), (x > -29) & (x < 29))] = True
        cols = x[np.flatnonzero((seen & inside).any(axis=0))]
        rows_top = seen[(z > 31.5) & (z < 34.5)][:, (x > -29) & (x < 29)]
        # the stem column (x ~ -8) is bright over the full height; the top arm reaches x ~ +8
        stem_col = seen[:, np.argmin(np.abs(x + 8))]
        assert stem_col[(z > 6) & (z < 34)].all()
        assert cols.max() == pytest.approx(8.0, abs=0.3) and cols.min() == pytest.approx(-10.0, abs=0.3)
        assert rows_top.any()
        target = fill_polygons(grid, _letter_f()) > 0
        iou = (seen & inside & target).sum() / ((seen & inside) | target).sum()
        mirrored = target[:, ::-1]
        iou_m = (seen & inside & mirrored).sum() / ((seen & inside) | mirrored).sum()
        assert iou > 0.97 and iou_m < 0.5


def test_channel_transmission_closed_form():
    assert channel_transmission(6.0, 12.0, 0.0) == 1.0
    assert channel_transmission(6.0, 12.0, np.tan(45 * DEG)) == 0.0  # 12 mm walk > 6 mm slot
    assert channel_transmission(12.0, 12.0, np.tan(45 * DEG)) == pytest.approx(0.0, abs=1e-12)
    assert channel_transmission(8.0, 12.0, 1.0, 1.0) == 1.0  # oblique slot seen along its axis
    assert channel_transmission(8.0, 12.0, 0.0, 1.0) == 0.0  # ... and from the front
    assert channel_transmission(6.0, 12.0, np.tan(10 * DEG)) == pytest.approx(1 - 12 * np.tan(10 * DEG) / 6)


def test_oblique_map_inverse_and_local_stretch():
    p = DesignParams()
    om = ObliqueMap.for_eye(p.eye_side(), p.ref, x_ref=-80.0)
    s = np.linspace(0.0, 120.0, 13)
    x = om.x_of_s(s)
    assert np.allclose(om.s_of_x(x), s, atol=1e-9)
    assert np.all(np.diff(x) > 0)
    # dx/ds equals 1/cos(phi) of the local sight line
    e = eye_position(p.eye_side(), p.ref)
    phi = np.arctan2(e[0] - x, -e[1])
    num = np.gradient(x, s)
    assert np.allclose(num[1:-1], 1.0 / np.cos(phi[1:-1]), rtol=2e-3)
    assert 1.25 < om.stretch(np.array([95.0]))[0] < 1.32 and 1.5 < om.stretch(np.array([-85.0]))[0] < 1.6
    # orthographic limit: uniform 1/cos(45 deg)
    omo = ObliqueMap.for_eye(Eye(45 * DEG, 0.0, np.inf), p.ref, x_ref=0.0)
    assert np.allclose(omo.x_of_s(np.array([10.0])), 10.0 / np.cos(45 * DEG))


def test_parallax_walk_budget():
    p = DesignParams()
    par = p.parallax()
    # edge rays differ from the nominal azimuths by several degrees at 700 mm
    assert np.degrees(np.arctan(par["tan_front"][0])) == pytest.approx(8.4, abs=0.3)
    assert np.degrees(np.arctan(par["tan_side"][0])) == pytest.approx(50.3, abs=0.5)
    assert np.degrees(np.arctan(par["tan_side"][-1])) == pytest.approx(38.7, abs=0.5)
    # the two sight lines separate by 0.94 ... 1.06 mm per mm of depth along the plate
    assert 0.92 < par["walk_min"] < 0.96 and 1.04 < par["walk_max"] < 1.08
