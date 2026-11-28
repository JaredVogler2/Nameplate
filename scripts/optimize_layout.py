#!/usr/bin/env python3
"""Stage-03 layout optimisation (deterministic pattern search, no random seed).

Variables: position and width of the side word, per-letter kerning of both
words.  Start point and bounds are in the file; the history (every accepted
move with its full score breakdown) goes to output/slim/metrics/.
"""
from __future__ import annotations

import json
from pathlib import Path

from nameplate_slim.config import BASELINE
from nameplate_slim.optimize import Var, get_var, pattern_search

ROOT = Path(__file__).resolve().parents[1]


def main():
    variables = [
        Var("side_shift_x", 1.0, -9.0, 0.0),
        Var("side_fill", 0.02, 0.86, 1.0),
        # kerning stays within +/-0.6 mm (2 % of the cap height) so the letter rhythm is not disturbed
        *[Var(f"kern_side[{i}]", 0.3, -0.6, 0.6) for i in range(5)],
        *[Var(f"kern_front[{i}]", 0.3, -0.6, 0.6) for i in range(6)],
    ]
    out = ROOT / "output" / "slim" / "metrics" / "optimization_history.json"
    best, hist = pattern_search(BASELINE, variables, max_iter=16, log_path=str(out))
    final = {v.name: get_var(best, v.name) for v in variables}
    (ROOT / "output" / "slim" / "metrics" / "optimization_result.json").write_text(
        json.dumps({"variables": final, "score": hist[-1]["detail"], "iterations": len(hist) - 1,
                    "seconds": hist[-1]["elapsed"]}, indent=1, default=float))
    print(json.dumps(final, indent=1))


if __name__ == "__main__":
    main()
