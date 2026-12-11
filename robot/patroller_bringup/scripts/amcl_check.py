#!/usr/bin/env python
"""Report AMCL's pose and uncertainty, with a PASS/FAIL verdict against Start.

Runs on the dev PC (ros_noetic env, Python 3) or on the robot (Melodic, Python 2.7).

    python amcl_check.py                  # print each /amcl_pose update
    python amcl_check.py --nomotion 20    # first force 20 updates while stationary

AMCL only updates after the robot moves about 0.2 m (update_min_d). With
--nomotion it calls /request_nomotion_update so that a stationary robot at
Start still converges.

PASS needs both:
  - converged:  sigma_xy <= --max-sigma-xy and sigma_yaw <= --max-sigma-yaw-deg
  - at Start:   distance to (--start-x, --start-y) <= --max-offset-xy,
                heading error <= --max-offset-yaw-deg
The thresholds are proposed defaults. Tune them once real data is in.
"""
from __future__ import print_function, division

import argparse
import math

import rospy
from geometry_msgs.msg import PoseWithCovarianceStamped
from std_srvs.srv import Empty

# PoseWithCovariance.covariance is row-major 6x6 over (x, y, z, roll, pitch, yaw)
IDX_XX, IDX_YY, IDX_YAWYAW = 0, 7, 35


def yaw_from_quaternion(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def wrap_angle(a):
    return math.atan2(math.sin(a), math.cos(a))


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--start-x", type=float, default=0.0, help="Start x in the map frame [m]")
    p.add_argument("--start-y", type=float, default=0.0, help="Start y in the map frame [m]")
    p.add_argument("--start-yaw-deg", type=float, default=0.0, help="Start heading in the map frame [deg]")
    p.add_argument("--max-sigma-xy", type=float, default=0.10, help="converged if sigma_x, sigma_y <= this [m]")
    p.add_argument("--max-sigma-yaw-deg", type=float, default=5.0, help="converged if sigma_yaw <= this [deg]")
    p.add_argument("--max-offset-xy", type=float, default=0.15, help="at Start if distance <= this [m]")
    p.add_argument("--max-offset-yaw-deg", type=float, default=10.0, help="at Start if heading error <= this [deg]")
    p.add_argument("--nomotion", type=int, default=0, help="call /request_nomotion_update N times first")
    p.add_argument("--once", action="store_true", help="exit after the first /amcl_pose message")
    return p.parse_args(rospy.myargv()[1:])


class AmclCheck(object):
    def __init__(self, args):
        self.args = args
        self.done = False
        self.sub = rospy.Subscriber("/amcl_pose", PoseWithCovarianceStamped, self.on_pose, queue_size=1)

    def on_pose(self, msg):
        a = self.args
        p = msg.pose.pose
        cov = msg.pose.covariance
        yaw = yaw_from_quaternion(p.orientation)
        sx = math.sqrt(max(cov[IDX_XX], 0.0))
        sy = math.sqrt(max(cov[IDX_YY], 0.0))
        syaw_deg = math.degrees(math.sqrt(max(cov[IDX_YAWYAW], 0.0)))
        dist = math.hypot(p.position.x - a.start_x, p.position.y - a.start_y)
        dyaw_deg = math.degrees(abs(wrap_angle(yaw - math.radians(a.start_yaw_deg))))

        converged = sx <= a.max_sigma_xy and sy <= a.max_sigma_xy and syaw_deg <= a.max_sigma_yaw_deg
        at_start = dist <= a.max_offset_xy and dyaw_deg <= a.max_offset_yaw_deg
        verdict = "PASS" if (converged and at_start) else "FAIL"
        reasons = []
        if not converged:
            reasons.append("not converged")
        if not at_start:
            reasons.append("away from Start")

        print("x=%+.3f y=%+.3f yaw=%+6.1fdeg | sigma x=%.3f y=%.3f yaw=%4.1fdeg | "
              "offset %.3f m %4.1fdeg | %s%s"
              % (p.position.x, p.position.y, math.degrees(yaw), sx, sy, syaw_deg,
                 dist, dyaw_deg, verdict, (" (" + ", ".join(reasons) + ")") if reasons else ""))
        if a.once:
            self.done = True


def force_nomotion_updates(n):
    rospy.loginfo("Waiting for /request_nomotion_update ...")
    rospy.wait_for_service("/request_nomotion_update", timeout=10.0)
    call = rospy.ServiceProxy("/request_nomotion_update", Empty)
    rate = rospy.Rate(2.0)
    for _ in range(n):
        if rospy.is_shutdown():
            return
        call()
        rate.sleep()


def main():
    rospy.init_node("amcl_check", anonymous=True)
    args = parse_args()
    checker = AmclCheck(args)
    if args.nomotion > 0:
        force_nomotion_updates(args.nomotion)
    if args.once:
        while not rospy.is_shutdown() and not checker.done:
            rospy.sleep(0.1)
    else:
        rospy.spin()


if __name__ == "__main__":
    try:
        main()
    except rospy.ROSInterruptException:
        pass
