cmake_minimum_required(VERSION 3.0.2)
project(patroller_bringup)

find_package(catkin REQUIRED)

catkin_package()

install(DIRECTORY launch config rviz
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
)

catkin_install_python(PROGRAMS scripts/amcl_check.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)

# No roslaunch_add_file_check(launch): it walks into the included vendor
# launch files and always fails, because the vendor jetracer/package.xml does
# not declare robot_pose_ekf, rplidar_ros or gmapping (and we never edit it).
