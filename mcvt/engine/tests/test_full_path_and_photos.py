"""Full-path following (every camera is searched for the followed vehicle) and the vehicle photo
(whole vehicle, not the biggest partial view)."""

import cv2
import numpy as np

from mcvt.matcher import CrossCameraMatcher, TrackIdentity
from mcvt.pipeline import thumb_quality

ROUTE = ["C11", "C21", "C31", "C41", "C51", "C61"]


def unit(seed):
    v = np.random.default_rng(seed).normal(size=64).astype(np.float32)
    return v / np.linalg.norm(v)


def with_sim(base, sim, seed):
    o = unit(seed)
    o = o - (o @ base) * base
    o /= np.linalg.norm(o)
    return (sim * base + np.sqrt(1 - sim ** 2) * o).astype(np.float32)


def leave(m, gid_vec, cam, ts):
    """A vehicle seen on ``cam`` until ``ts`` that then left it; returns its id."""
    t = TrackIdentity(cam, "1")
    t.add(gid_vec)
    gid = m.matchAcrossCameras(t, ts=ts - 5).gid
    m.touch(gid, cam, ts)
    m.release(gid, cam, "1")
    return gid


def matcher():
    return CrossCameraMatcher(threshold=0.64, handoff_threshold=0.64, follow_threshold=0.64, handoff_window=90,
                              route=ROUTE, route_max_seconds=300, route_skip=1, route_feature_min=0.40)


def arrival(cam, v):
    t = TrackIdentity(cam, "9")
    t.add(v)
    return t


def test_followed_vehicle_is_searched_on_every_camera():
    m = matcher()
    car = unit(1)
    gid = leave(m, car, "C11", 1000)
    m.followed = {gid}
    # C51 is 4 cameras down the route: before, only C21/C31 (and back) were searched
    cands = m.route_candidates(arrival("C51", with_sim(car, 0.50, 7)), now=1030)
    assert [c[0] for c in cands] == [gid]


def test_far_camera_needs_the_appearance_to_agree():
    m = matcher()
    car = unit(1)
    gid = leave(m, car, "C11", 1000)
    m.followed = {gid}
    # timing alone must not give the followed id to an unrelated car four cameras away
    assert m.route_candidates(arrival("C51", with_sim(car, 0.30, 7)), now=1030) == []


def test_vehicle_not_followed_keeps_the_route_rule():
    m = matcher()
    car = unit(1)
    leave(m, car, "C11", 1000)
    assert m.route_candidates(arrival("C51", with_sim(car, 0.50, 7)), now=1030) == []


def _car(w, h):
    img = np.full((h, w, 3), 120, np.uint8)
    cv2.rectangle(img, (w // 8, h // 4), (w - w // 8, h - h // 6), (240, 240, 240), -1)  # body
    cv2.rectangle(img, (w // 4, h // 6), (w - w // 4, h // 2), (40, 40, 40), -1)          # windows
    for x in (w // 4, w - w // 4):
        cv2.circle(img, (x, h - h // 6), h // 8, (10, 10, 10), -1)                         # wheels
    return img


def test_whole_vehicle_beats_bigger_view_cut_off_by_the_frame():
    W, H = 960, 540
    whole = thumb_quality((300, 200, 540, 330), W, H, _car(240, 130), "car")
    # a car right at the bottom edge: bigger box, but only its roof is in view
    cut = thumb_quality((200, 400, 640, 540), W, H, _car(440, 140)[:60], "car")
    assert whole > cut


def test_blurred_and_odd_shaped_crops_score_lower():
    W, H = 960, 540
    sharp = thumb_quality((300, 200, 540, 330), W, H, _car(240, 130), "car")
    blurred = thumb_quality((300, 200, 540, 330), W, H, cv2.GaussianBlur(_car(240, 130), (31, 31), 12), "car")
    sliver = thumb_quality((300, 200, 700, 260), W, H, _car(400, 60), "car")  # 6.7:1 - a roof line
    assert sharp > blurred and sharp > sliver
