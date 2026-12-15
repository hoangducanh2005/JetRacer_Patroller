cmake_minimum_required(VERSION 3.0.2)
project(patroller_msgs)

find_package(catkin REQUIRED COMPONENTS message_generation)

add_message_files(
  FILES
  CaptureResult.msg
  Observation.msg
  PatrolStatus.msg
)

add_service_files(
  FILES
  Capture.srv
  StartPatrol.srv
)

generate_messages()

catkin_package(CATKIN_DEPENDS message_runtime)
