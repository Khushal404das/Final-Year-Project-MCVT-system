"""Route merge (one vehicle, one id along C11 -> C61) and per-camera visibility scores."""

import numpy as np

from mcvt.route_merge import RouteMerger, Trip
from mcvt.visibility import CameraVisibility, best_camera, hidden_fraction, visibility_score

ROUTE = ["C11", "C21", "C31", "C41", "C51", "C61"]
OVERLAPS = {frozenset(p) for p in [("C11", "C21"), ("C41", "C51"), ("C51", "C61"), ("C41", "C61")]}
rm = RouteMerger(ROUTE, OVERLAPS, route_max=60, route_skip=1, tolerance=3, min_similarity=0.5, margin=0.05)
NO_CONFLICT = lambda a, b: False  # noqa: E731


def sims(table):
    return lambda a, b: table.get((a, b), table.get((b, a)))


def test_next_route_camera_is_merged_into_the_older_id():
    a = Trip("VH-1", [("C21", 0, 10), ("C31", 30, 40)], 0)
    b = Trip("VH-2", [("C41", 55, 70)], 55)            # next camera, 15 s later
    out = rm.find([a, b], sims({("VH-1", "VH-2"): 0.58}), NO_CONFLICT)
    assert [(m.lose, m.keep, m.from_cam, m.to_cam) for m in out] == [("VH-2", "VH-1", "C31", "C41")]
    assert out[0].path == ["C21", "C31", "C41"]


def test_back_and_forth_is_not_merged():
    a = Trip("VH-1", [("C21", 0, 10), ("C31", 30, 40)], 0)
    b = Trip("VH-2", [("C21", 50, 60)], 50)            # back to C21: another car driving out
    assert rm.find([a, b], sims({("VH-1", "VH-2"): 0.9}), NO_CONFLICT) == []


def test_two_places_at_once_is_two_cars():
    a = Trip("VH-1", [("C21", 0, 40)], 0)
    b = Trip("VH-2", [("C31", 20, 50)], 20)            # on C31 while VH-1 is still on C21
    assert rm.find([a, b], sims({("VH-1", "VH-2"): 0.9}), NO_CONFLICT) == []


def test_parked_cars_are_background_and_never_merged():
    a = Trip("VH-1", [("C31", 0, 10)], 0, moving=False)
    b = Trip("VH-2", [("C41", 20, 30)], 20)
    assert rm.find([a, b], sims({("VH-1", "VH-2"): 0.9}), NO_CONFLICT) == []


def test_too_late_or_too_far_or_unlike_is_not_merged():
    a = Trip("VH-1", [("C21", 0, 10)], 0)
    late = Trip("VH-2", [("C31", 100, 110)], 100)      # 90 s for one step > 60 s
    far = Trip("VH-3", [("C61", 20, 30)], 20)          # 4 cameras on: more than route_skip missed
    unlike = Trip("VH-4", [("C31", 20, 30)], 20)
    s = sims({("VH-1", "VH-2"): 0.9, ("VH-1", "VH-3"): 0.9, ("VH-1", "VH-4"): 0.3})
    assert rm.find([a, late], s, NO_CONFLICT) == []
    assert rm.find([a, far], s, NO_CONFLICT) == []
    assert rm.find([a, unlike], s, NO_CONFLICT) == []
    assert rm.find([a, Trip("VH-5", [("C31", 20, 30)], 20)], sims({("VH-1", "VH-5"): 0.9}),
                   lambda x, y: True) == []        # colour / type conflict


def test_two_look_alikes_without_a_clear_winner_stay_apart():
    a = Trip("VH-1", [("C21", 0, 10)], 0)
    b = Trip("VH-2", [("C31", 20, 30)], 20)
    c = Trip("VH-3", [("C31", 22, 32)], 22)
    s = sims({("VH-1", "VH-2"): 0.70, ("VH-1", "VH-3"): 0.68})
    assert rm.find([a, b, c], s, NO_CONFLICT) == []
    s = sims({("VH-1", "VH-2"): 0.80, ("VH-1", "VH-3"): 0.55})
    assert [m.lose for m in rm.find([a, b, c], s, NO_CONFLICT)] == ["VH-2"]


def test_driving_out_the_other_way_is_merged_too():
    a = Trip("VH-1", [("C61", 0, 10), ("C51", 8, 20)], 0)  # C51/C61 overlap: seen together
    b = Trip("VH-2", [("C31", 40, 50)], 40)                # skipped C41 (route_skip 1)
    out = rm.find([a, b], sims({("VH-1", "VH-2"): 0.6}), NO_CONFLICT)
    assert [(m.lose, m.from_cam, m.to_cam) for m in out] == [("VH-2", "C51", "C31")]


# ------------------------------------------------------------------ visibility
W, H = 960, 540


def sharp_crop():
    rng = np.random.default_rng(0)
    return rng.integers(0, 255, (120, 200, 3), dtype=np.uint8)


def test_whole_big_view_beats_cut_off_and_hidden_views():
    crop = sharp_crop()
    whole = visibility_score([300, 200, 560, 360], W, H, crop)
    cut = visibility_score([0, 200, 260, 360], W, H, crop)               # touches the left edge
    car_in_front = [380, 260, 700, 420]                                  # lower in frame = nearer
    hidden = visibility_score([300, 200, 560, 360], W, H, crop, others=[car_in_front])
    small = visibility_score([300, 200, 340, 230], W, H, crop)
    assert whole.total > hidden.total > 0 and whole.total > cut.total and whole.total > small.total
    assert cut.whole == 0.3 and 0.3 < hidden.unhidden < 0.8


def test_a_car_behind_does_not_hide_the_one_in_front():
    assert hidden_fraction([300, 260, 560, 420], [[380, 200, 700, 360]]) == 0.0


def test_camera_score_is_mean_of_best_frames_and_picks_best_camera():
    views = {"C41": CameraVisibility(), "C51": CameraVisibility()}
    for s in (0.2, 0.9, 0.3):        # one lucky frame
        views["C41"].add(s)
    for s in (0.6, 0.62, 0.58, 0.1):
        views["C51"].add(s)
    assert abs(views["C41"].score - (0.9 + 0.3 + 0.2) / 3) < 1e-9
    assert best_camera(views) == "C51"
