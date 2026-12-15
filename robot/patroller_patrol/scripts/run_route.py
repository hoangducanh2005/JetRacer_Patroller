#!/usr/bin/env python
"""Drive the robot along a prepared list of waypoints with move_base.

Start navigation first (patroller_bringup navigation.launch), robot on Start. Then, on the robot:

    rosrun patroller_patrol run_route.py ~/patroller_data/test_route.yaml a_to_b --check    # plan only, no driving
    rosrun patroller_patrol run_route.py ~/patroller_data/test_route.yaml a_to_b --to T-03  # only the first part
    rosrun patroller_patrol run_route.py ~/patroller_data/test_route.yaml a_to_b

The robot drives through the waypoints without stopping and stops at the last one. Between
two waypoints move_base picks the path and avoids obstacles.

Ctrl-C stops the robot. It also stops by itself when the LiDAR or the position goes
quiet, when the scan no longer matches the map, when a waypoint can't be reached after one
retry, or when someone cancels the goal or sends another one.

This is a test tool, not the patrol executor: it takes no pictures and publishes nothing.
"""
from __future__ import print_function, division

import argparse
import math
import os
import signal
import sys
import threading

import actionlib
import rospy
import tf
import yaml
from actionlib_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from move_base_msgs.msg import MoveBaseAction, MoveBaseGoal
from nav_msgs.msg import OccupancyGrid
from nav_msgs.srv import GetPlan
from sensor_msgs.msg import LaserScan
from std_srvs.srv import Empty

from patroller_patrol.guard import Guard, WallMap, scan_points
from patroller_patrol.route_file import RouteError, cut_after, load_route

ROBOT_FRAME = "base_footprint"
REACHED, FAILED, STOPPED = "reached", "failed", "stopped"
IDX_XX, IDX_YY, IDX_YAWYAW = 0, 7, 35  # row-major 6x6 covariance


class CannotStart(Exception):
    pass


def make_pose(x, y, yaw):
    msg = PoseStamped()
    msg.header.frame_id = "map"
    msg.header.stamp = rospy.Time.now()
    msg.pose.position.x, msg.pose.position.y = x, y
    msg.pose.orientation.z, msg.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    return msg


def path_length(poses):
    points = [(p.pose.position.x, p.pose.position.y) for p in poses]
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:]))


class RouteRunner(object):
    def __init__(self, args, route):
        self.args = args
        self.route = route
        self.guard = Guard(min_fit=args.min_fit)
        self.lock = threading.Lock()
        self.scan = self.scan_time = self.amcl = self.walls = None
        self.tf = tf.TransformListener()
        self.client = actionlib.SimpleActionClient("move_base", MoveBaseAction)
        rospy.Subscriber("/scan", LaserScan, self.on_scan, queue_size=1)
        rospy.Subscriber("/amcl_pose", PoseWithCovarianceStamped, self.on_amcl, queue_size=1)

    def on_scan(self, msg):
        with self.lock:
            self.scan, self.scan_time = msg, rospy.get_time()

    def on_amcl(self, msg):
        with self.lock:
            self.amcl = msg

    # --- state -----------------------------------------------------------------
    def lookup(self, frame):
        (x, y, _), q = self.tf.lookupTransform("map", frame, rospy.Time(0))
        return x, y, tf.transformations.euler_from_quaternion(q)[2]

    def health(self):
        """(reason to stop or None, robot pose or None, scan fit or None)"""
        with self.lock:
            scan, scan_time, amcl = self.scan, self.scan_time, self.amcl
        pose = pose_time = fit = None
        try:
            pose_time = self.tf.getLatestCommonTime("map", ROBOT_FRAME).to_sec()
            pose = self.lookup(ROBOT_FRAME)
            if scan is not None:
                fit = self.walls.fit(*scan_points(scan.ranges, scan.angle_min, scan.angle_increment, scan.range_min,
                                                  scan.range_max, *self.lookup(scan.header.frame_id)))
        except tf.Exception:
            pass
        sigma_xy = sigma_yaw = float("inf")
        if amcl is not None:
            cov = amcl.pose.covariance
            sigma_xy = math.sqrt(max(cov[IDX_XX], cov[IDX_YY], 0.0))
            sigma_yaw = math.sqrt(max(cov[IDX_YAWYAW], 0.0))
        return self.guard.check(rospy.get_time(), scan_time, pose_time, sigma_xy, sigma_yaw, fit), pose, fit

    # --- before driving ----------------------------------------------------------
    def prepare(self):
        print("Waiting for move_base, /map, /scan and /amcl_pose ...")
        if not self.client.wait_for_server(rospy.Duration(15)):
            raise CannotStart("move_base isn't running. Start navigation.launch first.")
        try:
            grid = rospy.wait_for_message("/map", OccupancyGrid, 30)
            rospy.wait_for_message("/amcl_pose", PoseWithCovarianceStamped, 10)
            rospy.wait_for_message("/scan", LaserScan, 5)
            self.tf.waitForTransform("map", ROBOT_FRAME, rospy.Time(0), rospy.Duration(5))
        except (rospy.ROSException, tf.Exception) as e:
            raise CannotStart(str(e))
        self.check_map(grid.info)
        self.walls = WallMap(grid.data, grid.info.width, grid.info.height, grid.info.resolution,
                             grid.info.origin.position.x, grid.info.origin.position.y)
        rospy.sleep(1.0)
        reason, pose, fit = self.health()
        if reason or pose is None or fit is None:
            raise CannotStart(reason or "can't place the scan on the map")
        print("Robot at x=%.2f y=%.2f heading %.0f deg. %d%% of the scan lies on the map's walls."
              % (pose[0], pose[1], math.degrees(pose[2]), 100 * fit))
        if fit < self.args.min_fit:
            raise CannotStart("the scan doesn't match the map: put the robot on Start, or use 2D Pose Estimate in RViz")
        self.check_plans(pose)

    def check_map(self, info):
        """MAP_MISMATCH when the loaded map can't be route.map_id. Maps with the same origin look alike here."""
        path = os.path.join(os.path.expanduser(self.args.maps_dir), self.route.map_id + ".yaml")
        try:
            with open(path) as f:
                saved = yaml.safe_load(f)
        except (IOError, OSError) as e:
            raise CannotStart("can't read the route's map: %s" % e)
        loaded = (info.resolution, info.origin.position.x, info.origin.position.y)
        if any(abs(a - b) > 1e-3 for a, b in zip(loaded, [saved["resolution"]] + saved["origin"][:2])):
            raise CannotStart("MAP_MISMATCH: the route belongs to %s, but another map is loaded" % self.route.map_id)

    def check_plans(self, pose):
        """Ask move_base for a plan for every leg, without driving."""
        rospy.wait_for_service("/move_base/make_plan", 10)
        make_plan = rospy.ServiceProxy("/move_base/make_plan", GetPlan)
        total, bad = 0.0, []
        start = pose
        for wp in self.route.waypoints:
            try:
                poses = make_plan(make_pose(*start), make_pose(wp.x, wp.y, wp.yaw), 0.0).plan.poses
            except rospy.ServiceException:
                poses = []
            length = path_length(poses)
            print("  %s  x=%6.2f y=%6.2f  %s" % (wp.slot_id, wp.x, wp.y, "%.1f m" % length if poses else "NO PLAN"))
            total += length
            if not poses:
                bad.append(wp.slot_id)
            start = (wp.x, wp.y, wp.yaw)
        if bad:
            raise CannotStart("move_base finds no way to %s" % ", ".join(bad))
        print("Route %s: %d waypoints, %.0f m." % (self.route.route_id, len(self.route.waypoints), total))

    # --- driving -------------------------------------------------------------------
    def clear_costmaps(self):
        """Forget old obstacles. Only while the robot stands still: the next scans put real ones back."""
        try:
            rospy.ServiceProxy("/move_base/clear_costmaps", Empty)()
        except rospy.ServiceException as e:
            rospy.logwarn("clear_costmaps failed: %s", e)
        rospy.sleep(2.0)

    def stop(self):
        """Cancel our own goal. move_base then stops the robot. Goals sent by others are left alone."""
        self.client.cancel_goal()

    def drive_to(self, wp, is_last):
        """(REACHED | FAILED | STOPPED, why, lowest scan fit)"""
        goal = MoveBaseGoal(target_pose=make_pose(wp.x, wp.y, wp.yaw))
        self.client.send_goal(goal)
        started, worst_fit = rospy.get_time(), 1.0
        rate = rospy.Rate(5)
        while not rospy.is_shutdown():
            reason, pose, fit = self.health()
            worst_fit = min(worst_fit, 1.0 if fit is None else fit)
            if reason:
                self.stop()
                return STOPPED, reason, worst_fit
            state = self.client.get_state()
            if state == GoalStatus.SUCCEEDED:
                return REACHED, "", worst_fit
            if state in (GoalStatus.PREEMPTED, GoalStatus.RECALLED):
                return STOPPED, "the goal was cancelled or replaced by someone else", worst_fit
            if state in (GoalStatus.ABORTED, GoalStatus.REJECTED, GoalStatus.LOST):
                return FAILED, "move_base gave up", worst_fit
            if not is_last and pose and math.hypot(pose[0] - wp.x, pose[1] - wp.y) < self.args.pass_radius:
                return REACHED, "", worst_fit
            if rospy.get_time() - started > self.args.leg_timeout:
                self.stop()
                return FAILED, "not there after %.0f s" % self.args.leg_timeout, worst_fit
            rate.sleep()
        return STOPPED, "interrupted", worst_fit

    def run(self):
        """True when the robot reached the last waypoint."""
        self.clear_costmaps()
        begin = rospy.get_time()
        count = len(self.route.waypoints)
        for i, wp in enumerate(self.route.waypoints, 1):
            for attempt in (1, 2):
                leg = rospy.get_time()
                print("[%d/%d] -> %s (%.2f, %.2f)%s"
                      % (i, count, wp.slot_id, wp.x, wp.y, "" if attempt == 1 else "  second try"))
                outcome, why, fit = self.drive_to(wp, i == count)
                print("        %s in %.0f s, scan fit at least %d%%%s"
                      % (outcome, rospy.get_time() - leg, 100 * fit, ": " + why if why else ""))
                if outcome != FAILED:
                    break
                if attempt == 1:
                    rospy.sleep(1.0)
                    self.clear_costmaps()
            if outcome != REACHED:
                print("STOPPED at %d/%d after %.0f s: %s" % (i - 1, count, rospy.get_time() - begin, why))
                return False
        pose, wp = self.health()[1], self.route.waypoints[-1]
        off = " %.0f cm from the waypoint" % (100 * math.hypot(pose[0] - wp.x, pose[1] - wp.y)) if pose else ""
        print("DONE: %d/%d waypoints in %.0f s, stopped%s." % (count, count, rospy.get_time() - begin, off))
        return True


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", help="route file in the waypoints.yaml format (docs/DATA-SCHEMA.md, section 3.3)")
    p.add_argument("route", help="route_id in that file, e.g. a_to_b")
    p.add_argument("--to", metavar="SLOT_ID", help="stop at this waypoint instead of the last one")
    p.add_argument("--check", action="store_true", help="check the position and the plans, then exit without driving")
    p.add_argument("--yes", action="store_true", help="don't ask before driving")
    p.add_argument("--maps-dir", default="~/patroller_data/maps", help="where <map_id>.yaml is (default: %(default)s)")
    p.add_argument("--pass-radius", type=float, default=0.6,
                   help="a waypoint on the way counts as reached this close [m] (default: %(default)s)")
    p.add_argument("--leg-timeout", type=float, default=120.0, help="time for one waypoint [s] (default: %(default)s)")
    p.add_argument("--min-fit", type=float, default=0.55,
                   help="stop when less than this share of the scan lies on the map's walls (default: %(default)s)")
    return p.parse_args(argv)


def confirm():
    ask = input if sys.version_info[0] > 2 else raw_input  # noqa: F821
    try:
        return ask("The robot will drive now. Walk next to it. Type 'go' to start: ").strip().lower() == "go"
    except (EOFError, KeyboardInterrupt):
        return False


def main():
    args = parse_args(rospy.myargv()[1:])
    try:
        route = load_route(os.path.expanduser(args.file), args.route)
        if args.to:
            route = cut_after(route, args.to)
    except RouteError as e:
        print("Can't use the route: %s" % e)
        return 2
    rospy.init_node("run_route")
    # A closed terminal or a dropped SSH session must stop the robot too.
    signal.signal(signal.SIGHUP, lambda *_: rospy.signal_shutdown("terminal closed"))
    runner = RouteRunner(args, route)
    try:
        runner.prepare()
    except CannotStart as e:
        print("Can't start: %s" % e)
        return 2
    if args.check:
        print("Check passed. Nothing was driven.")
        return 0
    if not args.yes and not confirm():
        print("Not started.")
        return 0
    rospy.on_shutdown(runner.stop)
    return 0 if runner.run() else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except rospy.ROSInterruptException:
        print("Interrupted: the goal was cancelled.")
        sys.exit(1)
