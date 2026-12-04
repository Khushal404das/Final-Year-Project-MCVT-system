"""How well a camera sees a vehicle: a 0..1 visibility score per detection and per camera.

A view is good when the vehicle is
* big enough   - its box covers a fair share of the frame (size),
* whole        - not cut off by the frame edge (only roof / bonnet / one side visible),
* unhidden     - not covered by another vehicle in front of it (a box lower in the frame is
                 nearer the camera, so it hides the one behind; parked cars hide passing ones),
* car-shaped   - a very flat or very tall box is a partial view,
* sharp        - not motion-blurred.

visibility = size x whole x unhidden x shape x sharp x resolution weight   (clamped to 0..1)

Per camera, the score is the mean of the best few frames of that camera (one lucky frame does
not make a camera the best view). It decides the live camera of a followed vehicle, which
overlapping camera is its primary view, and which camera its photo comes from.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class Visibility:
    total: float
    size: float
    whole: float
    unhidden: float
    shape: float
    sharp: float

    def parts(self) -> dict[str, float]:
        return {k: round(getattr(self, k), 3) for k in ("size", "whole", "unhidden", "shape", "sharp")}


def hidden_fraction(box, others, grid: int = 12) -> float:
    """Share of ``box`` covered by the boxes in front of it (their bottom edge is lower in the
    frame, so they are nearer the camera). Sampled on a grid x grid set of points."""
    x1, y1, x2, y2 = (float(v) for v in box)
    front = [o for o in others if float(o[3]) > y2 + 1e-6
             and float(o[0]) < x2 and float(o[2]) > x1 and float(o[1]) < y2 and float(o[3]) > y1]
    if not front or x2 <= x1 or y2 <= y1:
        return 0.0
    xs = x1 + (np.arange(grid) + 0.5) * (x2 - x1) / grid
    ys = y1 + (np.arange(grid) + 0.5) * (y2 - y1) / grid
    gx, gy = np.meshgrid(xs, ys)
    covered = np.zeros_like(gx, dtype=bool)
    for o in front:
        covered |= (gx >= float(o[0])) & (gx <= float(o[2])) & (gy >= float(o[1])) & (gy <= float(o[3]))
    return float(covered.mean())


def sharpness(crop: np.ndarray | None) -> float:
    """0.3 (blurred) .. 1 (sharp), from the variance of the Laplacian."""
    if crop is None or not crop.size:
        return 1.0
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
    ch, cw = gray.shape[:2]
    if ch > 160:
        gray = cv2.resize(gray, (max(1, int(cw * 160 / ch)), 160))
    return max(0.3, min(1.0, float(cv2.Laplacian(gray, cv2.CV_64F).var()) / 120.0))


def visibility_score(box, w: int, h: int, crop: np.ndarray | None = None, label: str | None = None,
                     others=(), resolution_weight: float = 1.0, full_size: float = 0.25,
                     edge: float = 0.012) -> Visibility:
    """Visibility of one detection. ``others`` = the other vehicle boxes of the same frame;
    ``full_size`` = sqrt(box area / frame area) at which a vehicle counts as fully big."""
    x1, y1, x2, y2 = (float(v) for v in box)
    bw, bh = max(1.0, x2 - x1), max(1.0, y2 - y1)
    size = min(1.0, float(np.sqrt(bw * bh / max(1.0, w * h))) / full_size)
    mx, my = edge * w, edge * h
    whole = 0.3 if (x1 <= mx or y1 <= my or x2 >= w - mx or y2 >= h - my) else 1.0
    unhidden = 1.0 - hidden_fraction(box, others)
    lo, hi = (0.3, 1.7) if label in ("motorcycle", "bicycle") else (0.75, 2.8)
    shape = 1.0 if lo <= bw / bh <= hi else 0.5
    sharp = sharpness(crop)
    total = size * whole * unhidden * shape * sharp * float(resolution_weight or 1.0)
    return Visibility(float(min(1.0, max(0.0, total))), size, whole, unhidden, shape, sharp)


@dataclass
class CameraVisibility:
    """Visibility of one vehicle on one camera: the mean of its best ``keep`` frames."""

    keep: int = 3
    top: list[float] = field(default_factory=list)
    frames: int = 0
    last: float = 0.0

    def add(self, v: float) -> None:
        self.frames += 1
        self.last = float(v)
        self.top = sorted([*self.top, float(v)], reverse=True)[: self.keep]

    def merge(self, other: "CameraVisibility") -> None:
        self.frames += other.frames
        self.top = sorted([*self.top, *other.top], reverse=True)[: self.keep]

    @property
    def score(self) -> float:
        return float(sum(self.top) / len(self.top)) if self.top else 0.0


def best_camera(views: dict[str, CameraVisibility]) -> str | None:
    """The camera with the most visible view of the vehicle."""
    scored = {c: v.score for c, v in views.items() if v.top}
    return max(scored, key=scored.get) if scored else None
