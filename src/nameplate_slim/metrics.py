"""Image scores: target mask versus what a given eye actually sees."""
from __future__ import annotations

import numpy as np


def confusion(seen: np.ndarray, target: np.ndarray, roi: np.ndarray | None = None) -> dict:
    """seen/target are boolean (True = bright).  Positive class = bright letter pixels."""
    if roi is not None:
        seen, target = seen[roi], target[roi]
    tp = int(np.count_nonzero(seen & target))
    fp = int(np.count_nonzero(seen & ~target))
    fn = int(np.count_nonzero(~seen & target))
    tn = int(np.count_nonzero(~seen & ~target))
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    iou = tp / (tp + fp + fn) if tp + fp + fn else 0.0
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": prec, "recall": rec, "iou": iou,
        "open_fraction": (tp + fp) / max(1, tp + fp + fn + tn),
        "target_fraction": (tp + fn) / max(1, tp + fp + fn + tn),
    }


def plate_roi(grid, length: float, height: float, inset: float = 0.3, z_lo: float = 0.0) -> np.ndarray:
    """Front-plane rectangle of the plate face (excludes the surroundings)."""
    x, z = grid.x, grid.z
    roi = np.zeros((grid.nz, grid.nx), bool)
    roi[np.ix_((z > z_lo + inset) & (z < height - inset), (x > -length / 2 + inset) & (x < length / 2 - inset))] = True
    return roi
