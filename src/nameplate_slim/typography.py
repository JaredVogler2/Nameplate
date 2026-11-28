"""Vector letter masks from open-licensed font files.

Glyph outlines are read with fontTools (variable fonts are instantiated at the
requested axis coordinates), shaped with HarfBuzz so that the font's own
kerning is honoured, flattened to polylines at a stated chord tolerance and
returned as shapely polygons in millimetres.

Nothing here rasterises text or draws labels: these polygons are the geometric
targets from which apertures are cut and against which ray results are scored.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np
import uharfbuzz as hb
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from shapely import affinity
from shapely.geometry import MultiPolygon, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

REPO = Path(__file__).resolve().parents[2]


# --------------------------------------------------------------------------
# curve flattening
# --------------------------------------------------------------------------
def _flatten_quadratic(p0, p1, p2, tol: float) -> list[tuple[float, float]]:
    p0, p1, p2 = (np.asarray(p, float) for p in (p0, p1, p2))
    # max deviation of a quadratic from its chord is |p0 - 2 p1 + p2| / 4
    dev = np.linalg.norm(p0 - 2 * p1 + p2) / 4.0
    n = max(1, int(np.ceil(np.sqrt(dev / tol)))) if tol > 0 else 8
    t = np.linspace(0.0, 1.0, n + 1)[1:, None]
    pts = (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t**2 * p2
    return [tuple(p) for p in pts]


def _flatten_cubic(p0, p1, p2, p3, tol: float) -> list[tuple[float, float]]:
    p0, p1, p2, p3 = (np.asarray(p, float) for p in (p0, p1, p2, p3))
    d1 = np.linalg.norm(p0 - 2 * p1 + p2)
    d2 = np.linalg.norm(p1 - 2 * p2 + p3)
    dev = 0.75 * max(d1, d2)
    n = max(1, int(np.ceil(np.sqrt(dev / tol)))) if tol > 0 else 12
    t = np.linspace(0.0, 1.0, n + 1)[1:, None]
    pts = (
        (1 - t) ** 3 * p0
        + 3 * (1 - t) ** 2 * t * p1
        + 3 * (1 - t) * t**2 * p2
        + t**3 * p3
    )
    return [tuple(p) for p in pts]


def _contours_from_recording(value, tol: float) -> list[np.ndarray]:
    contours: list[list[tuple[float, float]]] = []
    cur: list[tuple[float, float]] = []
    for op, args in value:
        if op == "moveTo":
            cur = [tuple(args[0])]
        elif op == "lineTo":
            cur.append(tuple(args[0]))
        elif op == "qCurveTo":
            # TrueType: a run of off-curve points with implied on-curve midpoints
            pts = list(args)
            start = cur[-1]
            offs, end = pts[:-1], pts[-1]
            if end is None:  # closed all-off-curve contour (rare)
                end = tuple((np.asarray(offs[-1]) + np.asarray(offs[0])) / 2)
            for i, off in enumerate(offs):
                nxt = (
                    end
                    if i == len(offs) - 1
                    else tuple((np.asarray(off) + np.asarray(offs[i + 1])) / 2)
                )
                cur.extend(_flatten_quadratic(start, off, nxt, tol))
                start = nxt
            if not offs:
                cur.append(tuple(end))
        elif op == "curveTo":
            pts = list(args)
            if len(pts) == 3:
                cur.extend(_flatten_cubic(cur[-1], pts[0], pts[1], pts[2], tol))
            else:  # pragma: no cover - super-bezier, not present in the fonts used
                raise NotImplementedError("super-bezier segments are not supported")
        elif op in ("closePath", "endPath"):
            if len(cur) >= 3:
                contours.append(cur)
            cur = []
    out = []
    for c in contours:
        a = np.asarray(c, float)
        if np.allclose(a[0], a[-1]):
            a = a[:-1]
        # drop consecutive duplicates
        keep = np.ones(len(a), bool)
        keep[1:] = np.linalg.norm(np.diff(a, axis=0), axis=1) > 1e-9
        a = a[keep]
        if len(a) >= 3:
            out.append(a)
    return out


def _signed_area(a: np.ndarray) -> float:
    x, y = a[:, 0], a[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def _polygons_from_contours(contours: Sequence[np.ndarray]):
    """Non-zero-winding union of glyph contours -> shapely (Multi)Polygon."""
    if not contours:
        return Polygon()
    polys = [Polygon(c).buffer(0) for c in contours]
    areas = [_signed_area(c) for c in contours]
    # Outer contours share one orientation, counters the opposite one.  The
    # largest contour is always an outer contour.
    outer_sign = np.sign(areas[int(np.argmax(np.abs(areas)))])
    outers = [p for p, a in zip(polys, areas) if np.sign(a) == outer_sign]
    inners = [p for p, a in zip(polys, areas) if np.sign(a) != outer_sign]
    shape = unary_union(outers)
    if inners:
        shape = shape.difference(unary_union(inners))
    return shape


# --------------------------------------------------------------------------
# font face
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class FontSpec:
    """A font file plus optional variable-axis coordinates."""

    name: str
    path: str
    variations: tuple[tuple[str, float], ...] = ()
    license: str = "SIL OFL 1.1"

    def resolved(self) -> Path:
        p = Path(self.path)
        return p if p.is_absolute() else REPO / p


class Face:
    """One static font instance."""

    def __init__(self, spec: FontSpec):
        self.spec = spec
        path = spec.resolved()
        font = TTFont(str(path))
        if spec.variations:
            if "fvar" not in font:
                raise ValueError(f"{path.name} is not a variable font")
            font = instancer.instantiateVariableFont(font, dict(spec.variations), inplace=False)
        buf = io.BytesIO()
        font.save(buf)
        self._data = buf.getvalue()
        self.font = TTFont(io.BytesIO(self._data))
        self.upem = int(self.font["head"].unitsPerEm)
        os2 = self.font["OS/2"]
        cap = getattr(os2, "sCapHeight", 0) or 0
        self.glyph_set = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()
        if not cap:  # fall back to the measured height of a flat capital
            cap = self._bounds("H")[3]
        self.cap_height = float(cap)
        self._hb_face = hb.Face(self._data)
        self._hb_font = hb.Font(self._hb_face)

    def _bounds(self, ch: str):
        g = self.glyph_units(ch, tol=2.0)
        return g.bounds

    @lru_cache(maxsize=256)
    def glyph_units(self, ch: str, tol: float = 0.5):
        """Glyph outline in font units, baseline y=0, origin at the pen."""
        gname = self.cmap[ord(ch)]
        pen = DecomposingRecordingPen(self.glyph_set)
        self.glyph_set[gname].draw(pen)
        return _polygons_from_contours(_contours_from_recording(pen.value, tol))

    def shape(self, text: str, kerning: bool = True):
        """HarfBuzz shaping -> [(char, x_offset_units, advance_units)]."""
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self._hb_font, buf, {"kern": bool(kerning), "liga": False})
        out, x = [], 0.0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            ch = text[info.cluster]
            out.append((ch, x + pos.x_offset, pos.x_advance))
            x += pos.x_advance
        return out


@lru_cache(maxsize=64)
def load_face(spec: FontSpec) -> Face:
    return Face(spec)


# --------------------------------------------------------------------------
# word layout
# --------------------------------------------------------------------------
@dataclass
class Glyph:
    char: str
    shape: object  # shapely geometry, mm, baseline z = 0
    x0: float  # ink left edge, mm
    x1: float  # ink right edge, mm
    advance: float  # mm
    origin: float  # pen origin, mm


@dataclass
class Word:
    text: str
    glyphs: list[Glyph]
    cap_height: float
    font: FontSpec
    tracking: float = 0.0
    x_scale: float = 1.0
    notes: dict = field(default_factory=dict)

    @property
    def shape(self):
        return unary_union([g.shape for g in self.glyphs])

    @property
    def bounds(self):
        return self.shape.bounds

    @property
    def width(self) -> float:
        b = self.bounds
        return b[2] - b[0]

    def translated(self, dx: float = 0.0, dz: float = 0.0) -> "Word":
        gl = [
            Glyph(
                g.char,
                affinity.translate(g.shape, dx, dz),
                g.x0 + dx,
                g.x1 + dx,
                g.advance,
                g.origin + dx,
            )
            for g in self.glyphs
        ]
        return Word(self.text, gl, self.cap_height, self.font, self.tracking, self.x_scale, dict(self.notes))


def layout_word(
    spec: FontSpec,
    text: str,
    cap_height: float,
    tracking: float = 0.0,
    x_scale: float = 1.0,
    kerning: bool = True,
    tol_mm: float = 0.02,
    embolden: float = 0.0,
    letter_shifts: Iterable[float] | None = None,
) -> Word:
    """Lay out ``text`` with the cap height given in mm.

    tracking      extra space added after every glyph, mm
    x_scale       horizontal scaling of the glyph outlines (1 = as drawn)
    embolden      outward offset of the outline, mm (negative thins it)
    letter_shifts optional per-letter x corrections, mm (manual kerning)
    The ink of the first glyph starts at x = 0 and the baseline is z = 0.
    """
    face = load_face(spec)
    scale = cap_height / face.cap_height
    tol_units = max(tol_mm / scale, 0.05)
    shifts = list(letter_shifts) if letter_shifts is not None else [0.0] * len(text)
    glyphs: list[Glyph] = []
    for i, (ch, x_units, adv_units) in enumerate(face.shape(text, kerning=kerning)):
        g = face.glyph_units(ch, tol_units)
        origin = x_units * scale * x_scale + i * tracking + shifts[i]
        shp = affinity.scale(g, xfact=scale * x_scale, yfact=scale, origin=(0, 0))
        shp = affinity.translate(shp, origin, 0.0)
        if embolden:
            shp = shp.buffer(embolden, join_style=2, mitre_limit=2.5)
        shp = _clean(shp)
        b = shp.bounds
        glyphs.append(Glyph(ch, shp, b[0], b[2], adv_units * scale * x_scale, origin))
    x_min = min(g.x0 for g in glyphs)
    word = Word(text, glyphs, cap_height, spec, tracking, x_scale)
    return word.translated(dx=-x_min)


def fit_word(
    spec: FontSpec,
    text: str,
    cap_height: float,
    target_width: float,
    mode: str = "tracking",
    **kw,
) -> Word:
    """Make the ink width of ``text`` equal ``target_width``.

    mode="tracking" adjusts the letter spacing only (outlines untouched);
    mode="scale" scales the outlines horizontally and keeps the spacing.
    """
    if mode == "tracking":
        w0 = layout_word(spec, text, cap_height, tracking=0.0, **kw)
        n = max(len(text) - 1, 1)
        tr = (target_width - w0.width) / n
        return layout_word(spec, text, cap_height, tracking=tr, **kw)
    if mode == "scale":
        w0 = layout_word(spec, text, cap_height, **kw)
        xs = kw.pop("x_scale", 1.0) * target_width / w0.width
        return layout_word(spec, text, cap_height, x_scale=xs, **kw)
    raise ValueError(mode)


def _clean(shape):
    shape = shape.buffer(0)
    if isinstance(shape, Polygon):
        return orient(shape)
    if isinstance(shape, MultiPolygon):
        return MultiPolygon([orient(p) for p in shape.geoms if p.area > 1e-6])
    return shape


def iter_polygons(shape) -> list[Polygon]:
    if shape is None or shape.is_empty:
        return []
    if isinstance(shape, Polygon):
        return [shape]
    if isinstance(shape, MultiPolygon):
        return [p for p in shape.geoms if not p.is_empty]
    out = []
    for g in getattr(shape, "geoms", []):
        out.extend(iter_polygons(g))
    return out


# --------------------------------------------------------------------------
# metrics used to compare fonts
# --------------------------------------------------------------------------
def run_lengths(mask: np.ndarray, px: float):
    """Lengths (mm) of every horizontal bright run in a boolean mask[z, x]."""
    m = np.pad(mask.astype(np.int8), ((0, 0), (1, 1)))
    d = np.diff(m, axis=1)
    starts = np.argwhere(d == 1)
    ends = np.argwhere(d == -1)
    return (ends[:, 1] - starts[:, 1]) * px


def stroke_stats(shape, px: float = 0.05) -> dict:
    """Stem / bar thickness statistics from run lengths of the rasterised ink."""
    from .raster import rasterize  # local import: raster depends on cv2

    b = shape.bounds
    m = rasterize(shape, (b[0] - 1, b[2] + 1), (b[1] - 1, b[3] + 1), px)
    h = run_lengths(m, px)
    v = run_lengths(m.T, px)
    return {
        "h_run_p10": float(np.percentile(h, 10)),
        "h_run_median": float(np.median(h)),
        "h_run_max": float(h.max()),
        "v_run_median": float(np.median(v)),
        "v_run_max": float(v.max()),
        "ink_fraction": float(m.mean()),
    }


# --------------------------------------------------------------------------
# registry of the fonts examined in Stage 01
# --------------------------------------------------------------------------
SYSTEM_INTER = "/usr/share/fonts/opentype/inter/"
CACHE = "assets/fonts_cache/"

CANDIDATE_FONTS: dict[str, FontSpec] = {
    "Inter Bold": FontSpec("Inter Bold", SYSTEM_INTER + "Inter-Bold.otf"),
    "Inter ExtraBold": FontSpec("Inter ExtraBold", SYSTEM_INTER + "Inter-ExtraBold.otf"),
    "Barlow Bold": FontSpec("Barlow Bold", CACHE + "Barlow-Bold.ttf"),
    "Barlow SemiCondensed Bold": FontSpec("Barlow SemiCondensed Bold", CACHE + "BarlowSemiCondensed-Bold.ttf"),
    "Archivo 700/100": FontSpec("Archivo 700/100", CACHE + "Archivo-VF.ttf", (("wght", 700.0), ("wdth", 100.0))),
    "Archivo 700/112": FontSpec("Archivo 700/112", CACHE + "Archivo-VF.ttf", (("wght", 700.0), ("wdth", 112.0))),
    "Archivo 700/87": FontSpec("Archivo 700/87", CACHE + "Archivo-VF.ttf", (("wght", 700.0), ("wdth", 87.0))),
    "Saira 700/100": FontSpec("Saira 700/100", CACHE + "Saira-VF.ttf", (("wght", 700.0), ("wdth", 100.0))),
    "Montserrat 700": FontSpec("Montserrat 700", CACHE + "Montserrat-VF.ttf", (("wght", 700.0),)),
    "Jost 700": FontSpec("Jost 700", CACHE + "Jost-VF.ttf", (("wght", 700.0),)),
    "Encode Sans 700/100": FontSpec("Encode Sans 700/100", CACHE + "EncodeSans-VF.ttf", (("wght", 700.0), ("wdth", 100.0))),
    "Mona Sans 700/100": FontSpec("Mona Sans 700/100", CACHE + "MonaSans-VF.ttf", (("wght", 700.0), ("wdth", 100.0))),
    "Outfit 700": FontSpec("Outfit 700", CACHE + "Outfit-VF.ttf", (("wght", 700.0),)),
    "League Spartan 700": FontSpec("League Spartan 700", CACHE + "LeagueSpartan-VF.ttf", (("wght", 700.0),)),
    "Oswald 600": FontSpec("Oswald 600", CACHE + "Oswald-VF.ttf", (("wght", 600.0),)),
    "DejaVu Sans Bold": FontSpec("DejaVu Sans Bold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", license="Bitstream Vera / public domain"),
    "Liberation Sans Bold": FontSpec("Liberation Sans Bold", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
}
