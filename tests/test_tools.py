"""Cutter geometry: the properties the optical argument relies on."""
import numpy as np
import pytest
from shapely.geometry import Polygon

from nameplate_slim.config import RELEASE
from nameplate_slim.design import build_design
from nameplate_slim.fins import max_clear_run
from nameplate_slim.tools import sections_valid


@pytest.fixture(scope="module")
def design():
    return build_design(RELEASE)


def test_words_are_exactly_the_two_names(design):
    assert design.params.text_front == "VOGLER" and design.params.text_side == "JARED"
    assert [g.char for g in design.layout.front.glyphs] == list("VOGLER")
    assert [g.char for g in design.layout.side.glyphs] == list("JARED")
    # left-to-right on the plate for the front word, and as seen for the side word
    assert np.all(np.diff([g.x0 for g in design.layout.front.glyphs]) > 0)
    assert np.all(np.diff([g.x0 for g in design.layout.side_seen.glyphs]) > 0)
    assert np.all(np.diff([g.x0 for g in design.layout.side.glyphs]) > 0)


def test_envelope_and_margins(design):
    p = design.params
    assert p.length == pytest.approx(203.2)
    assert p.depth + p.foot_depth <= 38.1  # overall depth including the foot
    assert 38.0 <= p.height <= 50.0
    fb = design.layout.front.bounds
    assert fb[0] >= -p.length / 2 + p.side_margin - 1e-6 and fb[2] <= p.length / 2 - p.side_margin + 1e-6
    assert fb[2] - fb[0] == pytest.approx(p.length - 2 * p.side_margin, abs=0.05)  # VOGLER spans the usable length
    sb = design.layout.side.bounds
    assert sb[0] >= -p.length / 2 + p.side_margin and sb[2] <= p.length / 2 - p.side_margin + 1e-6


def test_every_cutter_is_a_valid_ruled_solid(design):
    assert len(design.tools) > 40
    for t in design.tools:
        assert len(t.front) >= 3 and Polygon(t.front).is_valid
        assert sections_valid(t), f"{t.family} {t.glyph}: cross-section folds over"


def test_relief_never_undercuts_the_nominal_sight_lines(design):
    """Bright rays of the design eye stay free: at every depth the cutter contains the nominal cone."""
    for t in design.tools[::3]:
        for y in (0.25 * t.depth, 0.6 * t.depth, t.depth):
            sec, nom = Polygon(t.section(y)), Polygon(t.nominal(y))
            assert nom.difference(sec.buffer(1e-6)).area < 1e-3 * max(nom.area, 1.0)


def test_lip_is_exact_on_the_front_face(design):
    for t in design.tools:
        assert np.allclose(t.section(0.0), t.front, atol=1e-9)
        assert t.relief_factor(0.0) == 0.0 and t.relief_factor(t.depth) == pytest.approx(1.0)


def test_floors_drop_and_ceilings_rise_only(design):
    for t in design.tools:
        floor, ceil = t.kind == 0, t.kind == 1
        assert np.all(t.shift[floor, 1] <= 1e-9)
        assert np.all(t.shift[ceil, 1] >= -1e-9)


def test_back_openings_stay_inside_the_frame(design):
    """Relief is never allowed past the frame limits; only an un-relieved sight-line wall may lie beyond
    them, and even then at least 1.6 mm of solid is left at every edge of the back face."""
    p = design.params
    x_lim, z_lo, z_hi = p.length / 2 - p.back_margin, p.rail_back_min, p.height - p.rail_back_min
    for t in design.tools:
        b, n = t.section(t.depth), t.nominal(t.depth)
        assert np.all(b[:, 0] >= np.minimum(n[:, 0], -x_lim) - 1e-6)
        assert np.all(b[:, 0] <= np.maximum(n[:, 0], x_lim) + 1e-6)
        assert np.all(b[:, 1] >= np.minimum(n[:, 1], z_lo) - 1e-6)
        assert np.all(b[:, 1] <= np.maximum(n[:, 1], z_hi) + 1e-6)
        assert np.abs(b[:, 0]).max() <= p.length / 2 - 1.6 + 1e-6
        assert b[:, 1].min() >= 1.6 - 1e-6 and b[:, 1].max() <= p.height - 1.6 + 1e-6


def test_clear_runs_respect_the_parallax_budget(design):
    gf, gs = design.params.gap_limits()
    assert max_clear_run(design.layout.front.shape, design.fins_front) <= gf + 0.2
    assert max_clear_run(design.layout.side_seen.shape, design.fins_side_seen) <= gs + 0.2
    # the budget itself is a fraction < 1 of the sideways walk between the two sight lines
    par = design.params.parallax()
    assert gf < design.params.depth * par["walk_min"]
    assert gs < design.params.depth * par["seen_walk_min"]


def test_no_letter_counter_is_left_as_an_island(design):
    from shapely.ops import unary_union

    for word, fins in ((design.layout.front, design.fins_front), (design.layout.side, design.fins_side)):
        for i, g in enumerate(word.glyphs):
            mine = [f.shape for f in fins if f.index == i]
            rem = g.shape.difference(unary_union(mine)) if mine else g.shape
            polys = list(getattr(rem, "geoms", [rem]))
            assert all(len(p.interiors) == 0 for p in polys), f"{g.char} still has an untied counter"


def test_blades_are_thin_and_span_their_stroke(design):
    p = design.params
    for f in design.fins_front:
        assert f.thickness == pytest.approx(p.fin_t_front)
        assert f.z1 - f.z0 <= p.fin_max_cross + 1e-6
    for f in design.fins_side_seen:
        assert f.thickness == pytest.approx(p.fin_t_side)


def test_floor_and_ceiling_roles_follow_the_edge_normals(design):
    """A vertex only gets vertical relief in the direction its own edges face."""
    from nameplate_slim.tools import CEILING, FLOOR, NEUTRAL, _classify, _normals

    for t in design.tools:
        ne, _ = _normals(t.front)
        assert np.array_equal(t.kind, _classify(ne))
        nz_a, nz_b = np.roll(ne[:, 1], 1), ne[:, 1]
        assert np.all((nz_a[t.kind == FLOOR] <= 1e-6) & (nz_b[t.kind == FLOOR] <= 1e-6))
        assert np.all((nz_a[t.kind == CEILING] >= -1e-6) & (nz_b[t.kind == CEILING] >= -1e-6))
        assert np.allclose(t.shift[t.kind == NEUTRAL, 1], 0.0)


def test_one_cutter_per_opening_and_cutters_of_a_word_do_not_overlap(design):
    """Cutters of the same word must not overlap on the front face (robust booleans)."""
    from shapely.strtree import STRtree

    for fam in ("front", "side"):
        polys = [Polygon(t.front) for t in design.tools_of(fam)]
        tree = STRtree(polys)
        for i, a in enumerate(polys):
            for j in tree.query(a):
                if j > i:
                    assert a.intersection(polys[j]).area < 1e-6


def test_relief_is_real_but_never_folds_a_wall(design):
    """Most openings get useful elevation relief, and no outline edge collapses or reverses
    between the front and the back (a reversed edge gives a pinched wall that breaks booleans)."""
    from nameplate_slim.tools import edges_keep_direction

    lam_z = np.concatenate([t.lam[t.kind != 2, 1] for t in design.tools])
    assert lam_z.mean() > 0.3
    assert sum((np.abs(t.shift[:, 1]) > 1.0).any() for t in design.tools) > 0.6 * len(design.tools)
    for t in design.tools:
        assert edges_keep_direction(t)
        # no edge loses more than 45 % of its length between the front and the back
        e = np.roll(t.front, -1, axis=0) - t.front
        ds = np.roll(t.shift, -1, axis=0) - t.shift
        ln = np.linalg.norm(e, axis=1)
        assert np.all(np.einsum("ij,ij->i", ds, e) >= -0.45 * ln**2 - 1e-6)
