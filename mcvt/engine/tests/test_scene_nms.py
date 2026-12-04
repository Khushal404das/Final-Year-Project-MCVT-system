"""Scene-aware NMS: the IoU at which two boxes are one vehicle follows position and background."""

import numpy as np

from mcvt.scene_nms import SceneNMS

H = 540
nms = SceneNMS(base_iou=0.40, far_gain=0.25, parked_gain=0.0, passing_iou=0.75, max_iou=0.90)
MOVING, PARKED = 0.2, 0.0


def boxes_at(y_bottom, overlap_shift=40):
    """Two 120x80 boxes whose bottom edge is at y_bottom, shifted sideways (IoU 0.5)."""
    a = [300, y_bottom - 80, 420, y_bottom]
    b = [300 + overlap_shift, y_bottom - 80, 420 + overlap_shift, y_bottom]
    return np.array([a, b], np.float32)


def test_limit_rises_with_distance():
    near, far = boxes_at(530), boxes_at(120)
    assert nms.limit(*far, H, MOVING, MOVING) > nms.limit(*near, H, MOVING, MOVING)
    assert abs(nms.limit(*near, H, MOVING, MOVING) - 0.40) < 0.03


def test_car_driving_past_a_parked_car_is_two_vehicles():
    b = boxes_at(530)
    scores = np.array([0.9, 0.8])
    assert nms.limit(*b, H, MOVING, PARKED) >= 0.75
    assert nms.apply(b, scores, H, [MOVING, PARKED]) == [0, 1]   # kept apart
    assert nms.apply(b, scores, H, [MOVING, MOVING]) == [0]      # one moving car boxed twice


def test_far_vehicles_may_overlap_more():
    near, far = boxes_at(530), boxes_at(120)  # same IoU 0.5 both times
    scores = np.array([0.9, 0.8])
    assert nms.apply(near, scores, H, [MOVING, MOVING]) == [0]
    assert nms.apply(far, scores, H, [MOVING, MOVING]) == [0, 1]  # limit ~0.59 at the top


def test_box_around_two_parked_cars_is_removed():
    car1, car2 = [100, 300, 220, 380], [230, 300, 350, 380]
    row = [95, 295, 355, 385]                 # one box around both cars (most confident)
    boxes = np.array([row, car1, car2], np.float32)
    keep = nms.apply(boxes, np.array([0.9, 0.8, 0.7]), H, [PARKED, PARKED, PARKED])
    assert sorted(keep) == [1, 2]


def test_disabled_is_the_old_single_number():
    off = SceneNMS(base_iou=0.40, enabled=False)
    assert off.limit(*boxes_at(120), H, PARKED, PARKED) == 0.40
