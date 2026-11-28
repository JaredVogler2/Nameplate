"""Named design states.

BASELINE  start point of the Stage-03 layout search (global parameters chosen
          from the depth / letter-width study, side word shifted to the best
          grid value found there).
RELEASE   the released design = BASELINE plus the optimiser's layout result
          (filled in once scripts/optimize_layout.py has run).
"""
from __future__ import annotations

from .design import DesignParams
from .typography import FontSpec

ARCHIVO = "assets/fonts/Archivo-VF.ttf"


def archivo(wght: float, wdth: float) -> FontSpec:
    return FontSpec(f"Archivo {wght:.0f}/{wdth:.0f}", ARCHIVO, (("wght", float(wght)), ("wdth", float(wdth))))


BASELINE = DesignParams(
    depth=10.4,  # optical plate; flat optimum 10-11 mm in the depth study, 10.4 = whole layers at 0.20 and 0.16 mm
    height=47.0,
    foot_depth=15.6,  # overall depth 26.0 mm
    foot_h_back=6.0,
    foot_h_front=2.0,
    z_base=11.0,
    cap_front=31.0,
    cap_side=31.0,
    el_nom=15.0,  # design eye: 700 mm away, 15 deg above the horizontal (see DECISIONS.md D-07)
    font_front=archivo(700, 92),
    font_side=archivo(600, 75),
    fin_t_front=1.0,
    fin_t_side=0.9,
    kappa_front=0.95,
    kappa_side=0.95,
    box_az_front=(-6.0, 6.0),
    box_az_side=(-5.0, 5.0),
    box_el=(2.0, 30.0),
    side_fill=0.94,
    side_shift_x=-3.0,
    kern_side=(0.0, 0.0, 0.0, 0.0, 0.0),
    kern_front=(0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
)

# Result of scripts/optimize_layout.py started from BASELINE (deterministic;
# history in output/slim/metrics/optimization_history.json).  Kerning stays
# within +/-0.6 mm, i.e. 2 % of the cap height.
RELEASE = BASELINE.with_(
    side_shift_x=-3.0,
    side_fill=0.94,
    kern_side=(0.0, 0.0, -0.3, 0.6, -0.075),
    kern_front=(-0.075, 0.0, 0.0, -0.3, 0.0, 0.0),
)

REVISION = "JV-S1"  # identifier debossed on the underside of the nameplate
COUPON_REVISION = "C2"  # C1 (never printed) had a ladder with relief; C2 is prismatic and adds an overhang rung
RELEASE_DATE = "2026-11-28"  # written into the STEP headers, so that rebuilds are byte-identical
