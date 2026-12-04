"""Merge duplicate ids of one vehicle along the camera route (C11 -> C21 -> ... -> C61 and back).

A moving vehicle drives through the cameras in route order: it comes into one camera's view,
goes out of it, and shows up on the next route camera a little later. When it got a NEW id on
the next camera (the appearance match alone was not sure enough), the two ids are one vehicle if

* both are moving vehicles (parked cars are background: they do not drive the route),
* the new id's first camera is the next (or the one after next) route camera from the camera
  the old id was last seen on, and it appeared there within the drive time,
* together they still drive ONE way along the route - no back and forth,
* they were never on two non-overlapping cameras at the same moment (that is two cars),
* colour and type agree, and their stored appearances are similar (route_merge.min_similarity,
  lower than the id threshold because route + timing + direction back it up),
* each is the other's best such match by a clear margin (no other car fits as well).

The younger id is merged into the older one, so the vehicle keeps one id for its whole journey.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable


@dataclass
class Trip:
    gid: str
    visits: list[tuple[str, float, float]]   # (camera, first seen, last seen), any order
    first_seen: float
    moving: bool = True
    live: set[str] = field(default_factory=set)

    def ordered(self) -> list[tuple[str, float, float]]:
        return sorted(self.visits, key=lambda v: v[1])


@dataclass
class RouteMerge:
    lose: str
    keep: str
    similarity: float
    from_cam: str
    to_cam: str
    gap: float
    path: list[str]


@dataclass
class RouteMerger:
    route: list[str]
    overlaps: set[frozenset]
    route_max: float = 60.0         # longest drive from one route camera to the next
    route_skip: int = 1             # route cameras that may miss the vehicle in between
    tolerance: float = 3.0          # neighbouring views meet at the edges / clock skew
    overlap_gap: float = 20.0       # overlapping cameras: how far apart the two ids may appear
    min_similarity: float = 0.50
    margin: float = 0.05
    bidirectional: bool = True

    def _idx(self, cam: str) -> int | None:
        return self.route.index(cam) if cam in self.route else None

    def _overlap(self, a: str, b: str) -> bool:
        return frozenset((a, b)) in self.overlaps

    def direction(self, visits) -> int | None:
        """+1 along the route, -1 back along it, 0 one place only, None = back and forth."""
        sign, prev = 0, None
        for cam, start, end in sorted(visits, key=lambda v: v[1]):
            i = self._idx(cam)
            if i is None:
                continue
            if prev is not None and prev[0] != cam:
                pi = self._idx(prev[0])
                # two overlapping cameras see it together: their order says nothing
                if not (self._overlap(cam, prev[0]) and start <= prev[2] + self.tolerance):
                    s = 1 if i > pi else -1
                    if sign and s != sign:
                        return None
                    sign = s
            prev = (cam, start, end)
        return sign

    def link(self, a: Trip, b: Trip) -> tuple[str, str, float] | None:
        """(from camera, to camera, gap s) if ``b`` can be ``a`` driving on along the route."""
        if not (a.moving and b.moving) or not a.visits or not b.visits:
            return None
        for ca, sa, ea in a.visits:
            for cb, sb, eb in b.visits:
                together = min(ea, eb) - max(sa, sb)
                if together > self.tolerance and not self._overlap(ca, cb):
                    return None  # on two cameras at once that do not watch the same place
        last = max(a.visits, key=lambda v: v[2])
        first = min(b.visits, key=lambda v: v[1])
        if first[1] < last[1]:
            return None  # b was there before a was last seen: a is not the earlier part
        gap = first[1] - last[2]
        ia, ib = self._idx(last[0]), self._idx(first[0])
        if ia is None or ib is None or last[0] == first[0]:
            return None  # same camera again: the track re-linking handles that
        if self._overlap(last[0], first[0]):
            if not -self.tolerance <= gap <= self.overlap_gap:
                return None
        else:
            steps = ib - ia
            if not 1 <= abs(steps) <= 1 + self.route_skip or (steps < 0 and not self.bidirectional):
                return None
            if not -self.tolerance <= gap <= self.route_max * abs(steps):
                return None
        if self.direction([*a.visits, *b.visits]) is None:
            return None  # would make it drive back and forth
        return last[0], first[0], gap

    def find(self, trips: list[Trip], similarity: Callable[[str, str], float | None],
             conflict: Callable[[str, str], bool]) -> list[RouteMerge]:
        cands: list[tuple[Trip, Trip, float, tuple[str, str, float]]] = []
        for a in trips:
            for b in trips:
                if a.gid == b.gid or a.first_seen > b.first_seen:
                    continue
                ln = self.link(a, b)
                if ln is None or conflict(a.gid, b.gid) or conflict(b.gid, a.gid):
                    continue
                s = similarity(a.gid, b.gid)
                if s is None:
                    continue
                cands.append((a, b, s, ln))
        out, used = [], set()
        for a, b, s, ln in sorted(cands, key=lambda c: -c[2]):
            if s < self.min_similarity or a.gid in used or b.gid in used:
                continue
            # the best match on both sides, by a clear margin
            rival_b = max((c[2] for c in cands if c[1].gid == b.gid and c[0].gid != a.gid), default=-1.0)
            rival_a = max((c[2] for c in cands if c[0].gid == a.gid and c[1].gid != b.gid), default=-1.0)
            if s - max(rival_a, rival_b) < self.margin:
                continue
            path = [v[0] for v in sorted([*a.visits, *b.visits], key=lambda v: v[1])]
            path = [c for i, c in enumerate(path) if not i or path[i - 1] != c]
            out.append(RouteMerge(b.gid, a.gid, s, ln[0], ln[1], ln[2], path))
            used |= {a.gid, b.gid}
        return out
