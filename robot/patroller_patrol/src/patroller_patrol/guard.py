"""Decide when the robot must stop. No ROS here, so it can be tested without a robot."""
from __future__ import print_function, division

import numpy as np

OCCUPIED = 65  # nav_msgs/OccupancyGrid: occupied from here up


class WallMap(object):
    """Tells which points lie close to a wall of the saved map."""

    def __init__(self, data, width, height, resolution, origin_x, origin_y, tolerance=0.25):
        walls = np.asarray(data, dtype=np.int8).reshape(height, width) >= OCCUPIED
        near = walls.copy()
        # Grow the walls by `tolerance`, one cell per step, across then up and down.
        for _ in range(int(round(tolerance / resolution))):
            grown = near.copy()
            grown[:, 1:] |= near[:, :-1]
            grown[:, :-1] |= near[:, 1:]
            grown[1:, :] |= near[:-1, :]
            grown[:-1, :] |= near[1:, :]
            near = grown
        self.near = near
        self.resolution, self.origin_x, self.origin_y = resolution, origin_x, origin_y

    def fit(self, xs, ys):
        """Share (0-1) of the points that lie near a wall. None without points."""
        xs, ys = np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)
        if xs.size == 0:
            return None
        col = np.floor((xs - self.origin_x) / self.resolution).astype(int)
        row = np.floor((ys - self.origin_y) / self.resolution).astype(int)
        height, width = self.near.shape
        inside = (col >= 0) & (col < width) & (row >= 0) & (row < height)
        return float(np.count_nonzero(self.near[row[inside], col[inside]])) / xs.size


def scan_points(ranges, angle_min, angle_increment, range_min, range_max, x, y, yaw):
    """Scan hits in the map frame, for a laser at (x, y, yaw)."""
    r = np.asarray(ranges, dtype=float)
    a = angle_min + angle_increment * np.arange(r.size) + yaw
    ok = np.isfinite(r)
    ok[ok] = (r[ok] > range_min) & (r[ok] < range_max)
    return x + r[ok] * np.cos(a[ok]), y + r[ok] * np.sin(a[ok])


class Guard(object):
    """Returns a reason to stop, or None. Times are in seconds."""

    def __init__(self, max_silence=1.0, max_sigma_xy=0.25, max_sigma_yaw=0.26, min_fit=0.55, max_bad_fit_time=3.0):
        self.max_silence = max_silence
        self.max_sigma_xy = max_sigma_xy
        self.max_sigma_yaw = max_sigma_yaw
        self.min_fit = min_fit
        self.max_bad_fit_time = max_bad_fit_time
        self.bad_fit_since = None

    def check(self, now, scan_time, pose_time, sigma_xy, sigma_yaw, fit):
        if scan_time is None or now - scan_time > self.max_silence:
            return "no LiDAR scan for more than %.1f s" % self.max_silence
        if pose_time is None or now - pose_time > self.max_silence:
            return "no robot position (TF map->base_footprint) for more than %.1f s" % self.max_silence
        if sigma_xy > self.max_sigma_xy or sigma_yaw > self.max_sigma_yaw:
            return "lost_position: AMCL is unsure (%.2f m, %.2f rad)" % (sigma_xy, sigma_yaw)
        if fit is None or fit >= self.min_fit:
            self.bad_fit_since = None
        elif self.bad_fit_since is None:
            self.bad_fit_since = now
        elif now - self.bad_fit_since > self.max_bad_fit_time:
            return "lost_position: only %d%% of the scan lies on the map's walls" % round(100 * fit)
        return None
