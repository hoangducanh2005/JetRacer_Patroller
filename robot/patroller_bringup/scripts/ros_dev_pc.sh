# Dev PC only. SOURCE this file (don't run it) to talk to the robot's ROS master.
#
#   source robot/patroller_bringup/scripts/ros_dev_pc.sh <robot-ip>
#   rviz -d robot/patroller_bringup/rviz/amcl_check.rviz
#
# Needs the conda env `ros_noetic` (RoboStack ROS Noetic). ROS 1 has no native
# packages for Ubuntu 24.04. Noetic tools talk to the robot's Melodic master.

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  echo "Source this file instead: source $0 <robot-ip>" >&2
  exit 1
fi

_robot_ip="${1:-}"
if [ -z "$_robot_ip" ]; then
  echo "usage: source ros_dev_pc.sh <robot-ip>" >&2
  return 1
fi

_conda_base="${CONDA_BASE:-$HOME/miniconda3}"
# shellcheck disable=SC1091
source "$_conda_base/etc/profile.d/conda.sh" || return 1
conda activate ros_noetic || return 1

export ROS_MASTER_URI="http://${_robot_ip}:11311"
# The PC's address on the route to the robot. The robot connects back to it,
# for example when RViz publishes /initialpose.
export ROS_IP="$(ip route get "$_robot_ip" 2>/dev/null | awk '{for (i = 1; i <= NF; i++) if ($i == "src") { print $(i + 1); exit }}')"
unset ROS_HOSTNAME
# RViz (Qt5 + Ogre) needs X11. On a Wayland session it runs through XWayland.
export QT_QPA_PLATFORM=xcb

echo "ROS_MASTER_URI=$ROS_MASTER_URI  ROS_IP=$ROS_IP"
if timeout 5 rostopic list >/dev/null 2>&1; then
  echo "OK: reached the ROS master on the robot."
else
  echo "WARN: no ROS master at $ROS_MASTER_URI. Is roslaunch running on the robot with ROS_IP=$_robot_ip?" >&2
fi
unset _robot_ip _conda_base
