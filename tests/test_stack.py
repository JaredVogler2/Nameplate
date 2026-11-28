"""Ray logic of the slice-stack model on shapes with known answers."""
import numpy as np
import pytest
from shapely.geometry import box

from nameplate_slim.design import DEG
from nameplate_slim.optics import ORTHO_DIST, Eye, channel_transmission, eye_position
from nameplate_slim.raster import Grid
from nameplate_slim.stack import Body, Family, build_stack

REF = (0.0, 0.0, 20.0)
FRONT = Eye(0.0, 0.0, np.inf)
SIDE = Eye(45 * DEG, 0.0, np.inf)


def _clear_width(seen, grid, z0=18.0, z1=22.0, x0=-40.0, x1=40.0):
    """Clear width (mm) of the picture inside the plate, averaged over a row band."""
    x, z = grid.x, grid.z
    band = seen[(z > z0) & (z < z1)][:, (x > x0) & (x < x1)]
    return band.mean(axis=0).sum() * grid.px


def _stack(families, depth=12.0):
    body = Body(length=100.0, depth=depth, height=40.0)
    grid = Grid.from_extent((-70, 60), (-2, 44), 0.05)
    return build_stack(body, families, grid, dy=0.25), grid


def test_four_visibility_cases_in_one_plate():
    """front-only, side-only, both and neither -- with one opaque material."""
    front_only = box(-36, 10, -30, 30)  # straight slot
    side_only = box(-8, 10, 0, 30)  # oblique slot
    both_f, both_s = box(22, 10, 28, 30), box(22, 10, 30, 30)  # two cuts through one front opening
    fam_f = Family("front", front_only.union(both_f), None, FRONT, REF)
    fam_s = Family("side", side_only.union(both_s), None, SIDE, REF)
    st, grid = _stack([fam_f, fam_s])
    seen_f = st.view(eye_position(FRONT, REF))
    seen_s = st.view(eye_position(SIDE, REF))

    def w(seen, a, b):
        return _clear_width(seen, grid, x0=a, x1=b)

    assert w(seen_f, -38, -28) == pytest.approx(6.0, abs=0.15)  # front-only is open from the front
    assert w(seen_s, -38, -28) == pytest.approx(0.0, abs=0.05)  # ... and closed from 45 deg
    assert w(seen_f, -10, 2) == pytest.approx(0.0, abs=0.05)  # side-only is closed from the front
    assert w(seen_s, -10, 2) == pytest.approx(8.0, abs=0.15)  # ... and open from 45 deg
    assert w(seen_f, 20, 32) == pytest.approx(6.0, abs=0.15)  # shared opening: both
    assert w(seen_s, 20, 32) == pytest.approx(8.0, abs=0.15)
    assert w(seen_f, 4, 18) == 0.0 and w(seen_s, 4, 18) == 0.0  # solid: neither


@pytest.mark.parametrize("width", [4.0, 6.0, 9.0])
@pytest.mark.parametrize("az", [0.0, 5.0, 10.0, 20.0, 30.0, 45.0])
def test_straight_slot_acceptance_matches_closed_form(width, az):
    fam = Family("front", box(-width / 2, 10, width / 2, 30), None, FRONT, REF)
    st, grid = _stack([fam])
    seen = st.view(eye_position(Eye(az * DEG, 0.0, ORTHO_DIST), REF))
    expect = width * channel_transmission(width, 12.0, np.tan(az * DEG))
    assert _clear_width(seen, grid, x0=-25, x1=25) == pytest.approx(expect, abs=0.2)


@pytest.mark.parametrize("az", [30.0, 40.0, 45.0, 50.0, 60.0])
def test_oblique_slot_acceptance_matches_closed_form(az):
    width = 8.0
    fam = Family("side", box(-width / 2, 10, width / 2, 30), None, SIDE, REF)
    st, grid = _stack([fam])
    seen = st.view(eye_position(Eye(az * DEG, 0.0, ORTHO_DIST), REF))
    expect = width * channel_transmission(width, 12.0, np.tan(az * DEG), 1.0)
    assert _clear_width(seen, grid, x0=-30, x1=30) == pytest.approx(expect, abs=0.25)


def test_long_clear_run_leaks_and_a_blade_stops_it():
    """A 30 mm front bar is see-through from 45 deg; blades every <= 11 mm close it."""
    bar = box(-15, 17, 15, 23)
    st, grid = _stack([Family("front", bar, None, FRONT, REF)])
    leak = _clear_width(st.view(eye_position(SIDE, REF)), grid, x0=-40, x1=40)
    assert leak == pytest.approx(30.0 - 12.0, abs=0.3)  # width minus the 12 mm walk
    blades = box(-5.5, 16, -4.5, 24).union(box(4.5, 16, 5.5, 24))
    st, grid = _stack([Family("front", bar, blades, FRONT, REF)])
    assert _clear_width(st.view(eye_position(SIDE, REF)), grid, x0=-40, x1=40) == pytest.approx(0.0, abs=0.05)
    # the front viewer only loses the two hair lines
    assert _clear_width(st.view(eye_position(FRONT, REF)), grid, x0=-40, x1=40) == pytest.approx(28.0, abs=0.2)


def test_eye_box_relief_gives_flat_top_in_elevation():
    """With an elevation eye box the bar keeps its full height over the whole box."""
    eye = Eye(0.0, 10 * DEG, 700.0)
    e0 = eye_position(eye, REF)
    rho = np.hypot(e0[0], e0[1])
    bar = box(-10, 17, 10, 23)

    def height_at(el, box4):
        fam = Family("front", bar, None, eye, REF, box=box4, protect=None)
        st, grid = _stack([fam])
        seen = st.view(eye_position(Eye(0.0, el * DEG, 700.0), REF))
        x, z = grid.x, grid.z
        col = seen[:, np.argmin(np.abs(x))]
        return col[(z > 5) & (z < 35)].sum() * grid.px

    plain = (0.0, 0.0, 0.0, 0.0)
    relief = (0.0, 0.0, rho * (np.tan(0.0) - np.tan(10 * DEG)), rho * (np.tan(25 * DEG) - np.tan(10 * DEG)))
    assert height_at(10.0, plain) == pytest.approx(6.0, abs=0.15)
    assert height_at(25.0, plain) < 3.5  # 12 mm * (tan25 - tan10) = 3.5 mm lost without relief
    for el in (0.0, 10.0, 25.0):
        assert height_at(el, relief) == pytest.approx(6.0, abs=0.2)
