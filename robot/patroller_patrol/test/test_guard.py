from __future__ import print_function, division

import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from patroller_patrol.guard import Guard, WallMap, scan_points  # noqa: E402

OK = dict(scan_time=10.0, pose_time=10.0, sigma_xy=0.1, sigma_yaw=0.1, fit=0.9)


def check(guard, now=10.1, **changes):
    return guard.check(now, **dict(OK, **changes))


def test_healthy_robot_keeps_driving():
    assert check(Guard()) is None


def test_stops_when_lidar_or_position_goes_quiet():
    assert "LiDAR" in check(Guard(), scan_time=9.0)
    assert "LiDAR" in check(Guard(), scan_time=None)
    assert "position" in check(Guard(), pose_time=9.0)


def test_stops_when_amcl_is_unsure():
    assert "lost_position" in check(Guard(), sigma_xy=0.3)
    assert "lost_position" in check(Guard(), sigma_yaw=0.4)


def test_bad_fit_must_last_before_it_stops_the_robot():
    guard = Guard(max_bad_fit_time=3.0)
    for now, fit, stops in ((10, .3, False), (12, .3, False), (12.5, .8, False), (13, .3, False), (15, .3, False), (16.5, .3, True)):
        reason = guard.check(now, now, now, 0.1, 0.1, fit)
        assert bool(reason) == stops, (now, reason)


def room():
    grid = np.zeros((100, 100), dtype=np.int8)  # 5 x 5 m at 0.05 m, origin (-1, -1)
    grid[0, :] = grid[-1, :] = grid[:, 0] = grid[:, -1] = 100
    return WallMap(grid.ravel(), 100, 100, 0.05, -1.0, -1.0)


def room_scan(x, y, yaw):
    angles = -math.pi + np.arange(360) * math.radians(1)
    ranges = []
    for a in angles + yaw:
        c, s = math.cos(a), math.sin(a)
        ranges.append(min((3.975 - x) / c if c > 1e-9 else (-0.975 - x) / c if c < -1e-9 else 99,
                          (3.975 - y) / s if s > 1e-9 else (-0.975 - y) / s if s < -1e-9 else 99))
    return ranges


def fit_at(x, y, yaw):
    """Fit of a scan taken at (1, 1, 0.3) when the robot believes it is at (x, y, yaw)."""
    return room().fit(*scan_points(room_scan(1, 1, 0.3), -math.pi, math.radians(1), 0.1, 12, x, y, yaw))


def test_fit_is_high_at_the_true_position_and_low_when_lost():
    assert fit_at(1, 1, 0.3) > 0.99
    assert fit_at(2, 1.8, 0.8) < 0.5


def test_scan_points_drop_invalid_ranges():
    xs, _ = scan_points([float("inf"), float("nan"), 0.0, 1.0, 50.0], 0, 0.1, 0.15, 12, 0, 0, 0)
    assert len(xs) == 1


def test_points_outside_the_map_count_as_misses():
    assert room().fit([100.0, -1.0], [100.0, 0.0]) == 0.5
    assert room().fit([], []) is None
