"""Scene-aware NMS: the IoU at which two boxes count as ONE vehicle depends on where they are in
the camera view and on the background (parked vs moving), instead of one global number.

* Position / distance: a camera looks down at the road, so vehicles far away (high in the frame)
  are drawn small and packed together - two *different* far cars overlap much more than two near
  ones. The limit rises from the bottom of the frame (near) to the top (far).
* Background: the camera's background model tells whether a box is moving or part of the
  background (a parked car).
    - both parked:   parked_gain (0 by default: in these car parks the big overlaps were one box
      around two or three parked cars; such a box holding two vehicle boxes is removed)
    - one moving, one parked: a car driving past a parked car is two cars -> only (almost)
      identical boxes are one vehicle
    - both moving:   the base limit (two boxes on one moving car are merged)

The same rule, shifted to the tracker's own base value, decides when two tracks of one camera
are one vehicle boxed twice (pipeline._drop_duplicate_tracks).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class SceneNMS:
    base_iou: float = 0.40          # both moving, near the camera
    far_gain: float = 0.25          # added at the top of the frame (far away), 0 at the bottom
    parked_gain: float = 0.0        # added when both boxes are parked (background); 0: rows of parked
                                    # cars produced multi-car boxes, not two cars, on these cameras
    passing_iou: float = 0.75       # a moving box over a parked one: at least this to be one vehicle
    max_iou: float = 0.90
    container_cover: float = 0.8    # share of a box inside another for the 'holds two cars' check
    moving_fraction: float = 0.05   # share of moving pixels in a box that makes it "moving"
    enabled: bool = True

    @classmethod
    def from_config(cls, cfg) -> "SceneNMS":
        c = cfg.get("detection.scene_nms") or {}
        return cls(base_iou=float(cfg.get("detection.nms_iou", 0.40)),
                   far_gain=float(c.get("far_gain", 0.25)), parked_gain=float(c.get("parked_gain", 0.0)),
                   passing_iou=float(c.get("passing_iou", 0.75)), max_iou=float(c.get("max_iou", 0.90)),
                   container_cover=float(c.get("container_cover", 0.8)),
                   moving_fraction=float(cfg.get("detection.motion_box_fraction", 0.05)),
                   enabled=bool(c.get("enabled", True)))

    # ------------------------------------------------------------------ rule
    def limit(self, a, b, h: int, motion_a: float | None, motion_b: float | None, base: float | None = None) -> float:
        """IoU above which boxes ``a`` and ``b`` (x1, y1, x2, y2 in pixels) are one vehicle.
        motion_* = share of moving pixels in each box (None = no background model yet: moving)."""
        base = self.base_iou if base is None else base
        if not self.enabled:
            return base
        # distance: the boxes' bottom edge (where the vehicle touches the road), 0 = bottom, 1 = top
        far = 1.0 - min(1.0, max(0.0, (float(a[3]) + float(b[3])) / 2.0 / max(1, h)))
        thr = base + self.far_gain * far
        ma = motion_a is None or motion_a >= self.moving_fraction
        mb = motion_b is None or motion_b >= self.moving_fraction
        if not ma and not mb:
            thr += self.parked_gain
        elif ma != mb:
            thr = max(thr, self.passing_iou)
        return float(min(self.max_iou, thr))

    # ------------------------------------------------------------------- NMS
    def apply(self, boxes: np.ndarray, scores: np.ndarray, h: int, motion: list[float | None]) -> list[int]:
        """Greedy NMS with the per-pair limit; returns the indices kept (most confident first)."""
        n = len(boxes)
        if n < 2:
            return list(range(n))
        order = list(np.argsort(-np.asarray(scores)))
        keep: list[int] = []
        for i in order:
            if all(iou(boxes[i], boxes[k]) <= self.limit(boxes[i], boxes[k], h, motion[i], motion[k]) for k in keep):
                keep.append(int(i))
        # A box that holds two or more other vehicle boxes is a row of cars boxed as one (seen in the
        # C41 / C51 car parks): the single cars are kept, the multi-car box goes.
        if self.container_cover > 0 and len(keep) > 2:
            def covers(big, small) -> bool:
                return inside(boxes[small], boxes[big]) >= self.container_cover
            keep = [i for i in keep if sum(covers(i, k) for k in keep if k != i) < 2]
        return keep


def iou(a, b) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return float(inter / union) if union > 0 else 0.0


def inside(small, big) -> float:
    """Share of box ``small`` that lies inside box ``big``."""
    ix = max(0.0, min(small[2], big[2]) - max(small[0], big[0]))
    iy = max(0.0, min(small[3], big[3]) - max(small[1], big[1]))
    area = (small[2] - small[0]) * (small[3] - small[1])
    return float(ix * iy / area) if area > 0 else 0.0
