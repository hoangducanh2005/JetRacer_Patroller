#!/usr/bin/env python
"""A pretend robot for trying navigation without hardware. Used by launch/sim.launch.

Takes the place of the chassis, the LiDAR and AMCL: reads /cmd_vel and publishes TF,
/odom_raw, /scan (ray-traced from the map) and /amcl_pose. /cmd_vel angular.z is a steering
angle, as on the real robot. The steering delay (0.3 s) and gain (1.15) were fitted to the
recorded drives of 2026-12-14/15.

It can't show: wheel slip, AMCL drift, chair legs the LiDAR misses, people, glass.

Parameters:
  ~x ~y ~yaw    start pose in the map frame [m, m, rad]
  ~obstacles    things that aren't on the map: [[x, y, radius], ...]
  ~fault        set while it runs: "scan" stops the LiDAR, "lost" shifts the believed pose,
                "" is healthy. E.g. rosparam set /sim_car/fault lost
"""
from __future__ import print_function, division

import collections
import math
import sys

import numpy as np
import rosnode
import rospy
import tf
from geometry_msgs.msg import PoseWithCovarianceStamped, Twist
from nav_msgs.msg import OccupancyGrid, Odometry
from sensor_msgs.msg import LaserScan

WHEELBASE, MAX_STEER, MAX_ACCEL = 0.24, 0.47, 0.6  # m, rad, m/s^2
STEER_DELAY, STEER_GAIN = 0.3, 1.15
LASER_YAW, LASER_Z, MAX_RANGE, BEAMS = math.pi, 0.1, 8.0, 240
REAL_NODES = {"/jetracer", "/rplidarNode", "/amcl"}


class SimCar(object):
    def __init__(self):
        self.x, self.y, self.yaw = [rospy.get_param("~" + k, 0.0) for k in ("x", "y", "yaw")]
        self.v = 0.0
        self.commands = collections.deque()
        self.active = (0.0, 0.0, 0.0)  # time, speed, steering
        self.fault = ""
        grid = rospy.wait_for_message("/map", OccupancyGrid)
        self.res = grid.info.resolution
        self.ox, self.oy = grid.info.origin.position.x, grid.info.origin.position.y
        self.walls = np.array(grid.data, dtype=np.int8).reshape(grid.info.height, grid.info.width) >= 65
        for x, y, r in rospy.get_param("~obstacles", []):
            col, row, n = int((x - self.ox) / self.res), int((y - self.oy) / self.res), int(math.ceil(r / self.res))
            dy, dx = np.mgrid[-n:n + 1, -n:n + 1]
            self.walls[row - n:row + n + 1, col - n:col + n + 1] |= np.hypot(dx, dy) * self.res <= r
        self.tf = tf.TransformBroadcaster()
        self.odom = rospy.Publisher("odom_raw", Odometry, queue_size=5)
        self.scan = rospy.Publisher("scan", LaserScan, queue_size=1)
        self.amcl = rospy.Publisher("amcl_pose", PoseWithCovarianceStamped, queue_size=1, latch=True)
        rospy.Subscriber("cmd_vel", Twist, self.on_cmd, queue_size=10)

    def on_cmd(self, msg):
        self.commands.append((rospy.get_time() + STEER_DELAY, msg.linear.x, msg.angular.z))

    def step(self, dt):
        now = rospy.get_time()
        while self.commands and self.commands[0][0] <= now:
            self.active = self.commands.popleft()
        # The real driver stops the wheels when /cmd_vel is silent for 1 s.
        speed, steer = self.active[1:] if now - self.active[0] < 1.0 else (0.0, 0.0)
        self.v += max(-MAX_ACCEL * dt, min(MAX_ACCEL * dt, speed - self.v))
        steer = max(-MAX_STEER, min(MAX_STEER, steer))
        turn = STEER_GAIN * self.v * math.tan(steer) / WHEELBASE
        self.yaw += turn * dt
        self.x += self.v * math.cos(self.yaw) * dt
        self.y += self.v * math.sin(self.yaw) * dt
        return turn

    def publish_pose(self, turn):
        stamp = rospy.Time.now()
        q = tf.transformations.quaternion_from_euler(0, 0, self.yaw)
        # "lost": what AMCL believes is shifted and turned from where the car really is.
        shift = ((0.8, 0.6, 0.0), 0.35) if self.fault == "lost" else ((0.0, 0.0, 0.0), 0.0)
        self.tf.sendTransform(shift[0], tf.transformations.quaternion_from_euler(0, 0, shift[1]), stamp, "odom", "map")
        self.tf.sendTransform((self.x, self.y, 0), q, stamp, "base_footprint", "odom")
        self.tf.sendTransform((0, 0, LASER_Z), tf.transformations.quaternion_from_euler(0, 0, LASER_YAW), stamp,
                              "laser_frame", "base_footprint")
        msg = Odometry()
        msg.header.stamp, msg.header.frame_id, msg.child_frame_id = stamp, "odom", "base_footprint"
        msg.pose.pose.position.x, msg.pose.pose.position.y = self.x, self.y
        msg.pose.pose.orientation.z, msg.pose.pose.orientation.w = q[2], q[3]
        msg.twist.twist.linear.x, msg.twist.twist.angular.z = self.v, turn
        self.odom.publish(msg)

    def publish_scan(self):
        msg = LaserScan()
        msg.header.stamp, msg.header.frame_id = rospy.Time.now(), "laser_frame"
        msg.angle_min, msg.angle_increment = -math.pi, 2 * math.pi / BEAMS
        msg.angle_max = msg.angle_min + msg.angle_increment * (BEAMS - 1)
        msg.range_min, msg.range_max = 0.15, 12.0
        angles = msg.angle_min + msg.angle_increment * np.arange(BEAMS) + self.yaw + LASER_YAW
        dist = np.arange(msg.range_min, MAX_RANGE, self.res / 2)
        cols = ((self.x + np.outer(np.cos(angles), dist) - self.ox) / self.res).astype(int)
        rows = ((self.y + np.outer(np.sin(angles), dist) - self.oy) / self.res).astype(int)
        hit = self.walls[np.clip(rows, 0, self.walls.shape[0] - 1), np.clip(cols, 0, self.walls.shape[1] - 1)]
        msg.ranges = np.where(hit.any(axis=1), dist[hit.argmax(axis=1)], np.inf).tolist()
        self.scan.publish(msg)

    def publish_amcl(self):
        msg = PoseWithCovarianceStamped()
        msg.header.stamp, msg.header.frame_id = rospy.Time.now(), "map"
        msg.pose.pose.position.x, msg.pose.pose.position.y = self.x, self.y
        msg.pose.pose.orientation.z, msg.pose.pose.orientation.w = math.sin(self.yaw / 2), math.cos(self.yaw / 2)
        msg.pose.covariance[0] = msg.pose.covariance[7] = msg.pose.covariance[35] = 0.01
        self.amcl.publish(msg)

    def run(self):
        hz = 32
        rate = rospy.Rate(hz)
        tick = 0
        while not rospy.is_shutdown():
            self.publish_pose(self.step(1.0 / hz))
            if tick % 4 == 0 and self.fault != "scan":
                self.publish_scan()
            if tick % hz == 0:
                self.publish_amcl()
                self.fault = rospy.get_param("~fault", "")
            tick += 1
            rate.sleep()


if __name__ == "__main__":
    rospy.init_node("sim_car")
    real = REAL_NODES & set(rosnode.get_node_names())
    if real:
        sys.exit("sim_car: refusing to run next to the real robot (%s). Use another ROS master." % ", ".join(sorted(real)))
    try:
        SimCar().run()
    except rospy.ROSInterruptException:
        pass
