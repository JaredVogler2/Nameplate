"""Stage 02: the candidate mechanisms, all built from the same letters, the
same plate depth as the release and the same printable feature sizes.

A  two-mask parallax barrier   two 2 mm masks at the front and back faces in a 3 mm frame
B  interleaved louver lattice  alternating straight / oblique slots on a fixed pitch
C0 plain two-direction cut     both words cut straight through, no blades, no relief
C  inverse-visibility hull     C0 + sight-line blades + clearance-limited relief
D  relief only (secondary)     raised letters on a solid bar, no openings (see stage02 script)
"""
from __future__ import annotations

from dataclasses import replace

from shapely.geometry import box
from shapely.ops import unary_union

from .design import Design, DesignParams, build_design
from .tools import build_family_tools, clamp_to_body, relief_from_box
from .typography import iter_polygons

NO_RELIEF = dict(box_az_front=(0.0, 0.0), box_az_side=(0.0, 0.0))


def candidate_c(base: DesignParams) -> Design:
    d = build_design(base)
    d.label = "C  inverse-visibility hull (blades + relief)"
    return d


def candidate_c0(base: DesignParams, depth: float | None = None) -> Design:
    p = base.with_(fins=False, box_el=(base.el_nom, base.el_nom), **NO_RELIEF)
    if depth is not None:
        p = p.with_(depth=depth)
    d = build_design(p)
    d.label = f"C0 plain two-direction cut, {p.depth:g} mm"
    return d


def candidate_a(base: DesignParams, t_mask: float = 2.0, frame: float = 3.0) -> Design:
    """Two thin masks; openings are the nominal projections of both words on each mask."""
    p = base.with_(box_el=(base.el_nom, base.el_nom), **NO_RELIEF)
    d = build_design(p)
    d.body_override = replace(p.body(), layers=((0.0, t_mask), (p.depth - t_mask, p.depth)), frame=frame)
    d.label = f"A  two-mask parallax barrier ({t_mask:.0f} mm masks)"
    return d


def candidate_b(base: DesignParams, pitch: float = 8.0, w_front: float = 2.6, w_side: float = 3.4) -> Design:
    """Fixed-pitch interleaved slots: straight slots sample VOGLER, oblique slots sample JARED."""
    p = base.with_(fins=False, **NO_RELIEF)
    d = build_design(p, with_tools=False)
    lay = d.layout
    x0 = -p.length / 2 + p.side_margin
    n = int((p.length - 2 * p.side_margin) // pitch) + 1
    zb = (p.z_base - 2.0, p.z_base + p.cap_front + 2.0)
    gap = 0.5 * (pitch - w_front - w_side)

    def comb(offset, width):
        return unary_union([box(x0 + k * pitch + offset, zb[0], x0 + k * pitch + offset + width, zb[1]) for k in range(n)])

    comb_f, comb_s = comb(0.0, w_front), comb(w_front + gap, w_side)

    def cells(word, cmb):
        out = []
        for gi, g in enumerate(word.glyphs):
            for poly in iter_polygons(g.shape.intersection(cmb)):
                if poly.area > 0.3:
                    out.append((g.char, gi, poly))
        return out

    cf, cs = cells(lay.front, comb_f), cells(lay.side, comb_s)
    fam_f, fam_s = d.families
    ef, es = fam_f.eye_pos(), fam_s.eye_pos()
    common = dict(depth=p.depth, t_clear=p.t_clear, t_wall=p.t_wall)
    tf = build_family_tools("front", cf, None, ef, relief=relief_from_box(ef, p.depth, fam_f.box),
                            other_openings=unary_union([c for _, _, c in cs]), **common)
    ts = build_family_tools("side", cs, None, es, relief=relief_from_box(es, p.depth, fam_s.box),
                            other_openings=unary_union([c for _, _, c in cf]), **common)
    d.tools = tf + ts
    clamp_to_body(d.tools, p.length, p.height, p.back_margin, p.rail_back_min, p.height - p.rail_back_min)
    d.label = f"B  interleaved louver lattice (pitch {pitch:.0f} mm)"
    d.sampling = {"pitch": pitch, "w_front": w_front, "w_side": w_side,
                  "sampled_front": unary_union([c for _, _, c in cf]), "sampled_side": unary_union([c for _, _, c in cs])}
    return d


def all_candidates(base: DesignParams) -> dict:
    return {
        "A_two_mask": candidate_a(base),
        "B_interleaved": candidate_b(base),
        "C0_plain": candidate_c0(base),
        "C0_plain_28": candidate_c0(base, depth=28.0),
        "C_hull": candidate_c(base),
    }
