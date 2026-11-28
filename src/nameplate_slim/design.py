"""Parametric description of the nameplate and assembly of its aperture families.

Everything that defines the object lives in ``DesignParams``; nothing here is a
generic text-sign generator -- only VOGLER (front) and JARED (right oblique).
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
from shapely.geometry import LineString
from shapely.ops import unary_union

from .optics import Eye, ObliqueMap, eye_position, map_shape_x
from .stack import Body, Family
from .typography import FontSpec, Word, fit_word, layout_word

DEG = np.pi / 180.0

FRONT_WORD = "VOGLER"
SIDE_WORD = "JARED"


@dataclass(frozen=True)
class DesignParams:
    """All parameters of one design state.

    The defaults are neutral starting values used by generic tests; the
    released nameplate is ``config.RELEASE`` (which overrides depth, height,
    foot, baseline, design elevation, fonts, blades, eye box and layout).
    """

    # ---- envelope (mm) -------------------------------------------------
    length: float = 203.2  # nominal 8 in overall length
    depth: float = 12.0  # optical plate thickness (front y=0 .. back y=depth)
    height: float = 46.0
    foot_depth: float = 14.0  # integrated foot in FRONT of the plate
    foot_h_back: float = 6.0
    foot_h_front: float = 2.0
    ref_x: float = 0.0  # x of the eyes' aim point (0 for the nameplate; offset for an end-section coupon)
    text_front: str = "VOGLER"  # fixed for the nameplate; only the test coupon uses other letters
    text_side: str = "JARED"
    side_margin: float = 3.6  # solid frame at each end, front face
    back_margin: float = 2.6  # minimum solid at each end of the BACK face
    z_base: float = 10.0  # letter baseline above the desk
    # ---- viewing geometry ----------------------------------------------
    view_dist: float = 700.0  # design eye distance from plate centre
    el_nom: float = 10.0  # deg, nominal eye elevation
    az_side: float = 45.0  # deg, right-oblique view
    ortho: bool = False  # True -> collimated channels (eye at infinity)
    # ---- typography ----------------------------------------------------
    font_front: FontSpec = FontSpec("Archivo 700/100", "assets/fonts/Archivo-VF.ttf", (("wght", 700.0), ("wdth", 100.0)))
    font_side: FontSpec = FontSpec("Archivo 700/80", "assets/fonts/Archivo-VF.ttf", (("wght", 700.0), ("wdth", 80.0)))
    cap_front: float = 31.0
    cap_side: float = 31.0
    span_front: float | None = None  # ink width of VOGLER; None -> length - 2*side_margin
    fit_front: str = "tracking"
    side_width_s: float | None = None  # apparent ink width of JARED; None -> side_fill * available
    side_fill: float = 1.0  # fraction of the available as-seen width used when side_width_s is None
    side_tracking: float = 0.0
    side_right_x: float | None = None  # front-plane x of JARED's right ink edge; None -> length/2 - side_margin
    side_shift_x: float = 0.0  # extra shift of the whole side word on the front plane
    front_shift_x: float = 0.0  # shift of the front word from centre (coupon only; 0 for the nameplate)
    embolden_front: float = 0.0
    embolden_side: float = 0.0
    kern_front: tuple[float, ...] | None = None
    kern_side: tuple[float, ...] | None = None
    # ---- eye boxes (flat-top viewing zones) ----------------------------
    box_az_front: tuple[float, float] = (-4.0, 4.0)  # deg about 0
    box_az_side: tuple[float, float] = (-3.0, 3.0)  # deg about az_side
    box_el: tuple[float, float] = (0.0, 22.0)  # deg absolute elevation range
    protect: float | None = 0.0  # relief guard: None = plain flare, 0 = guard nominal eye, 1 = whole box
    guard: tuple[tuple[float, float], ...] = ((0.0, 0.0),)  # (d_az, d_el) deg of eyes whose dark rays are guarded
    # ---- stencil fins ---------------------------------------------------
    fin_t_front: float = 1.2  # blade thickness, front word (mm on plate)
    fin_t_side: float = 1.0  # blade thickness, side word (as-seen mm = wall thickness normal to the blade)
    kappa_front: float = 0.9  # clear-run limit as a fraction of the parallax walk across the depth
    kappa_side: float = 0.9
    gap_front: float | None = None  # explicit override of the front clear-run limit (mm on plate)
    gap_side: float | None = None  # explicit override of the side clear-run limit (as-seen mm)
    fin_max_cross: float = 13.0  # never run a blade lengthwise through a stroke longer than this
    fins: bool = True
    # ---- relief clearances (mm) ------------------------------------------
    t_clear: float = 0.8  # relief stays this far from sight lines through the other word's openings
    t_wall: float = 1.2  # wall kept between neighbouring cuts of the same word
    walk_margin: float = 0.6  # spare parallax walk kept when azimuth relief is added on the leak side
    rail_back_min: float = 1.6  # least solid left under / over any cut on the back face

    # derived --------------------------------------------------------------
    @property
    def z_centre(self) -> float:
        return self.z_base + 0.5 * self.cap_front

    @property
    def ref(self) -> tuple[float, float, float]:
        return (self.ref_x, 0.0, self.z_centre)

    def body(self) -> Body:
        return Body(self.length, self.depth, self.height, self.foot_depth, self.foot_h_back, self.foot_h_front)

    def eye_front(self) -> Eye:
        return Eye(0.0, self.el_nom * DEG, np.inf if self.ortho else self.view_dist)

    def eye_side(self) -> Eye:
        return Eye(self.az_side * DEG, self.el_nom * DEG, np.inf if self.ortho else self.view_dist)

    def with_(self, **kw) -> "DesignParams":
        return replace(self, **kw)

    # ---- parallax budget ---------------------------------------------------
    def parallax(self, n: int = 41) -> dict:
        """Sideways walk between the two sight lines per mm of depth, along the plate.

        walk(x) = tan(phi_side(x)) - tan(phi_front(x)), both tangents measured
        from the plate normal in the horizontal plane (positive = the ray moves
        towards -X as it goes back).  A clear run of width w on the plate is
        opaque to the OTHER view when w <= depth * walk.
        """
        ef = eye_position(self.eye_front(), self.ref)
        es = eye_position(self.eye_side(), self.ref)
        x = np.linspace(-self.length / 2, self.length / 2, n)
        tf = (ef[0] - x) / (-ef[1])
        ts = (es[0] - x) / (-es[1])
        walk = ts - tf
        cos_s = 1.0 / np.sqrt(1.0 + ts**2)
        return {
            "x": x, "tan_front": tf, "tan_side": ts, "walk": walk,
            "walk_min": float(walk.min()), "walk_max": float(walk.max()),
            "seen_walk_min": float((walk * cos_s).min()), "seen_walk_max": float((walk * cos_s).max()),
        }

    def gap_limits(self) -> tuple[float, float]:
        """(front clear-run limit in plate mm, side clear-run limit in as-seen mm)."""
        px = self.parallax()
        gf = self.gap_front if self.gap_front is not None else self.kappa_front * self.depth * px["walk_min"]
        gs = self.gap_side if self.gap_side is not None else self.kappa_side * self.depth * px["seen_walk_min"]
        return float(gf), float(gs)


def eye_box(eye: Eye, ref, az_rng_deg, el_rng_deg) -> tuple[float, float, float, float]:
    """Eye box as lateral displacements (mm) of the eye parallel to the plate.

    az range is relative to the eye's azimuth, el range is absolute.  For an
    orthographic eye the displacements are scaled to the same far distance, so
    the resulting wall slopes are the same tangents.
    """
    e = eye_position(eye, ref)
    ey = -e[1]  # perpendicular distance eye -> front plane
    rho = float(np.hypot(e[0] - ref[0], e[1] - ref[1]))  # horizontal range to the reference point
    t0 = np.tan(eye.az)
    dx = [ey * (np.tan(eye.az + a * DEG) - t0) for a in az_rng_deg]
    dz = [rho * (np.tan(v * DEG) - np.tan(eye.el)) for v in el_rng_deg]
    return (min(dx), max(dx), min(dz), max(dz))


@dataclass
class Layout:
    """Vector layout of both words on the front plane, before fins."""

    params: DesignParams
    front: Word  # glyph shapes in plate coordinates (x, z)
    side_seen: Word  # JARED as seen: (s, z), s in as-seen mm
    side: Word  # JARED on the front plane (anamorphic), (x, z)
    omap: ObliqueMap

    @property
    def front_shape(self):
        return self.front.shape

    @property
    def side_shape(self):
        return self.side.shape


def _map_word(word: Word, fn) -> Word:
    from .typography import Glyph

    gl = []
    for g in word.glyphs:
        shp = map_shape_x(g.shape, fn)
        b = shp.bounds
        gl.append(Glyph(g.char, shp, b[0], b[2], g.advance, float(fn(np.array([g.origin]))[0])))
    return Word(word.text, gl, word.cap_height, word.font, word.tracking, word.x_scale, dict(word.notes))


def make_layout(p: DesignParams) -> Layout:
    # ---- front word: lives directly on the front plane ------------------
    span = p.span_front if p.span_front is not None else p.length - 2 * p.side_margin
    kw = dict(embolden=p.embolden_front, letter_shifts=p.kern_front)
    natural = layout_word(p.font_front, p.text_front, p.cap_front, **kw).width
    mode = p.fit_front if natural <= span else "scale"
    front = fit_word(p.font_front, p.text_front, p.cap_front, span, mode=mode, **kw)
    front.notes["natural_width"] = natural
    front = front.translated(dx=-0.5 * (front.bounds[0] + front.bounds[2]) + p.front_shift_x, dz=p.z_base)

    # ---- side word: laid out as seen, then mapped onto the plate --------
    kw = dict(embolden=p.embolden_side, letter_shifts=p.kern_side)
    w_target = p.side_width_s if p.side_width_s is not None else p.side_fill * side_span_limits(p)["s_avail"]
    natural = layout_word(p.font_side, p.text_side, p.cap_side, **kw).width
    # letter-space the word out to the target; a face that is too wide is condensed instead
    seen = fit_word(p.font_side, p.text_side, p.cap_side, w_target, mode="tracking" if natural <= w_target else "scale", **kw)
    seen.notes["natural_width"] = natural
    dz = p.z_base + 0.5 * (p.cap_front - p.cap_side)
    seen = seen.translated(dx=-seen.bounds[0], dz=dz)
    w_s = seen.bounds[2]
    x_right = (p.side_right_x if p.side_right_x is not None else p.length / 2 - p.side_margin) + p.side_shift_x
    om0 = ObliqueMap.for_eye(p.eye_side(), p.ref, x_ref=x_right)
    # s measured from the right edge is negative going left: x_left = x(-w_s)
    x_left = float(om0.x_of_s(-w_s))
    omap = ObliqueMap.for_eye(p.eye_side(), p.ref, x_ref=x_left)
    side = _map_word(seen, omap.x_of_s)
    return Layout(p, front, seen, side, omap)


def side_span_limits(p: DesignParams) -> dict:
    """Usable front-plane window and as-seen width available to the side word."""
    e = eye_position(p.eye_side(), p.ref)
    x_right = p.length / 2 - p.side_margin
    # left limit: the cut must leave the BACK face at least back_margin inside the end
    xb_min = -p.length / 2 + p.back_margin
    # front x whose ray reaches the back face at xb_min:  xb = e + s (x - e)
    s = (p.depth - e[1]) / (0.0 - e[1])
    x_left = e[0] + (xb_min - e[0]) / s
    om = ObliqueMap.for_eye(p.eye_side(), p.ref, x_ref=x_left)
    return {"x_left": float(x_left), "x_right": float(x_right), "s_avail": float(om.s_of_x(x_right))}


def families(p: DesignParams, layout: Layout | None = None, fins_front=None, fins_side=None) -> list[Family]:
    layout = layout or make_layout(p)
    ef, es = p.eye_front(), p.eye_side()
    fam_f = Family(
        "front",
        layout.front_shape,
        fins_front,
        ef,
        p.ref,
        box=eye_box(ef, p.ref, p.box_az_front, p.box_el),
        protect=p.protect,
    )
    fam_s = Family(
        "side",
        layout.side_shape,
        fins_side,
        es,
        p.ref,
        box=eye_box(es, p.ref, p.box_az_side, p.box_el),
        protect=p.protect,
    )
    return [fam_f, fam_s]


@dataclass
class Design:
    """A fully assembled candidate: layout, blades, cut families and cutters."""

    params: DesignParams
    layout: Layout
    fins_front: list
    fins_side_seen: list
    fins_side: list
    families: list
    tools: list = field(default_factory=list)
    body_override: Body | None = None  # e.g. the hollow two-mask candidate
    label: str = "C: inverse-visibility hull"

    @property
    def body(self) -> Body:
        return self.body_override or self.params.body()

    def tools_of(self, family: str) -> list:
        return [t for t in self.tools if t.family == family]


def build_design(p: DesignParams, with_tools: bool = True) -> Design:
    from .fins import fins_shape, map_fins_x, word_fins

    lay = make_layout(p)
    ff = fs_seen = fs = []
    if p.fins:
        gf, gs = p.gap_limits()
        ff = word_fins(lay.front, gf, p.fin_t_front, max_cross=p.fin_max_cross)
        fs_seen = word_fins(lay.side_seen, gs, p.fin_t_side, max_cross=p.fin_max_cross)
        fs = map_fins_x(fs_seen, lay.omap.x_of_s, p.fin_t_side)
    fams = families(p, lay, fins_shape(ff) if ff else None, fins_shape(fs) if fs else None)
    d = Design(p, lay, ff, fs_seen, fs, fams)
    if with_tools:
        d.tools = build_tools(d)
    return d


def build_tools(d: Design, extra_front: list | None = None, extra_side: list | None = None) -> list:
    """Cutters of both words (see tools.py).

    ``extra_front`` / ``extra_side`` are additional openings (label, index,
    polygon on the front face) -- used only for the ladder of the test coupon.
    """
    from .fins import fins_shape
    from .tools import build_family_tools, clamp_to_body, glyph_cells, relief_from_box

    p = d.params
    lay = d.layout
    cells_f = glyph_cells(lay.front, d.fins_front) + list(extra_front or [])
    cells_s = glyph_cells(lay.side, d.fins_side) + list(extra_side or [])
    open_f = unary_union([c for _, _, c in cells_f])
    open_s = unary_union([c for _, _, c in cells_s])
    fam_f, fam_s = d.families
    ef, es = fam_f.eye_pos(), fam_s.eye_pos()
    par = p.parallax(201)

    def walk_budget(name, pt, cell):
        # Width of the cut at this height, and the walk the other view has left.
        line = LineString([(cell.bounds[0] - 1.0, pt[1]), (cell.bounds[2] + 1.0, pt[1])])
        inter = cell.intersection(line)
        segs = [g for g in getattr(inter, "geoms", [inter]) if not g.is_empty and g.length > 0]
        width = 0.0
        for g in segs:
            if g.bounds[0] - 1e-3 <= pt[0] <= g.bounds[2] + 1e-3:
                width = g.length
        walk = float(np.interp(pt[0], par["x"], par["walk"]))
        spare = p.depth * walk - width - p.walk_margin
        # front word leaks through its LEFT walls, side word through its RIGHT walls
        return (-1.0 if name == "front" else 1.0, spare)

    common = dict(depth=p.depth, t_clear=p.t_clear, t_wall=p.t_wall, walk_budget=walk_budget)
    tf = build_family_tools("front", cells_f, fins_shape(d.fins_front) if d.fins_front else None, ef,
                            relief=relief_from_box(ef, p.depth, fam_f.box), other_openings=open_s, **common)
    ts = build_family_tools("side", cells_s, fins_shape(d.fins_side) if d.fins_side else None, es,
                            relief=relief_from_box(es, p.depth, fam_s.box), other_openings=open_f, **common)
    tools = tf + ts
    clamp_to_body(tools, p.length, p.height, p.back_margin, p.rail_back_min, p.height - p.rail_back_min)
    return tools
