# patroller_bringup

Launch files and config for JetRacer Patroller. Wraps the vendor `jetracer` package (includes its launch files) and never edits it.

| File | Purpose |
|---|---|
| `launch/mapping.launch` | Mapping session: chassis + EKF, LiDAR, gmapping, gamepad. The camera stays off. |
| `config/gmapping.yaml` | gmapping parameters and frames. They override the vendor `gmapping.launch` values. |
| `rviz/amcl_check.rviz` | RViz config for checking AMCL: map, scan, AMCL particles, `amcl_pose` with covariance, TF. |
| `scripts/ros_dev_pc.sh` | **Dev PC only.** Source it to point ROS at the robot (RoboStack Noetic env, `ROS_IP`, Wayland fix). |
| `scripts/amcl_check.py` | PASS/FAIL on AMCL convergence and offset from `Start`. Runs on the dev PC (Python 3) or on the robot (Python 2.7). |

- Maps are **not** kept in this package. They live on the robot in `~/patroller_data/maps/<map_id>.yaml` + `.pgm`, outside git (`docs/DATA-SCHEMA.md` §4, `docs/rules.md` §9).

## Build (on the Jetson)

```bash
cd ~/catkin_ws && catkin_make
source devel/setup.bash
```

## Make a map

```bash
roslaunch patroller_bringup mapping.launch               # gamepad plugged into the Jetson
roslaunch patroller_bringup mapping.launch joy:=false    # gamepad on a PC that runs joy_node + teleop
```

- Drive with the gamepad (`jetracer/scripts/teleop_joy.py`): hold button index 6 to drive, `axes[0]` steers, `axes[3]` throttles. Button indices 3 / 4 raise / lower the speed limit, which starts at 0.15 m/s. The robot stops if `/joy` goes quiet for 0.5 s.
- Drive slowly through every aisle once, and close loops by coming back to places already mapped.
- Watch from a dev PC: `source scripts/ros_dev_pc.sh <robot-ip>`, then `rviz` with `/map`, `/scan` and TF (see "Check AMCL" below for the setup).

Save the map **while `mapping.launch` is still running**:

```bash
mkdir -p ~/patroller_data/maps
rosrun map_server map_saver -f ~/patroller_data/maps/office_v1
```

This writes `~/patroller_data/maps/office_v1.pgm` and `office_v1.yaml`. The file name is the `map_id` (`^[a-z0-9_]{1,32}$`, DATA-SCHEMA §1.1).

## Check that it works

```bash
rostopic hz /scan     # ~8 Hz (RPLIDAR A1)
rostopic hz /odom     # ~22 Hz (EKF odometry)
rostopic hz /map      # ~0.3 Hz: every 2.7-4.7 s (map_update_interval 2 s + processing on the Nano)
rostopic hz /joy /cmd_vel   # ~20 Hz each (joy_node autorepeat -> teleop)
rosrun tf tf_monitor  # map, odom, base_footprint, laser_frame, base_imu_link
rosrun tf view_frames # writes frames.pdf
roslaunch --dump-params patroller_bringup mapping.launch | grep slam_gmapping   # effective gmapping parameters
```

Expected TF tree: `map → odom → base_footprint → laser_frame` (and `base_footprint → base_imu_link`).

- Expected log noise: one `WARN Couldn't set gain on joystick force feedback` from `joy_node`. The gamepad has no force feedback; it's harmless.
- To stop a session started in the background: `pkill -INT -f "roslaunch patroller_bringup"`.

## Check AMCL from a dev PC

On the robot (set `ROS_IP` **before** the master starts):

```bash
export ROS_IP=<robot-ip> ROS_MASTER_URI=http://<robot-ip>:11311
roslaunch jetracer nav.launch map_file:=$HOME/patroller_data/maps/office_v1.yaml
```

On the dev PC (Ubuntu 24.04 uses the `ros_noetic` conda env, see `CLAUDE.md` → Commands):

```bash
source robot/patroller_bringup/scripts/ros_dev_pc.sh <robot-ip>    # must print "OK: reached the ROS master"
rviz -d robot/patroller_bringup/rviz/amcl_check.rviz
python robot/patroller_bringup/scripts/amcl_check.py --nomotion 20  # robot still at Start
```

- **PASS** needs convergence (σxy ≤ 0.10 m, σyaw ≤ 5°) **and** the pose at `Start` (≤ 0.15 m, ≤ 10°). The thresholds are proposed. Set Start with `--start-x/--start-y/--start-yaw-deg`; the default is the map origin `(0, 0, 0°)`.
- If the red scan doesn't line up with the walls, use **2D Pose Estimate** in RViz (click the robot, drag its heading). It re-seeds the particles around that pose; `--nomotion` then lets AMCL converge without driving.
- `--nomotion N` calls `/request_nomotion_update` N times at 2 Hz. AMCL otherwise only updates after the robot moves about 0.2 m.
- Set `PYTHONUNBUFFERED=1` before piping `rostopic`/`amcl_check.py` output into `grep`. Otherwise Python 3 buffers it and it looks like "no data".

## Static check (no nodes started)

```bash
roslaunch --nodes patroller_bringup mapping.launch   # node list, no duplicates
```

- `roslaunch-check` / `roslaunch_add_file_check` can't pass: it walks into the vendor launch files, and the vendor `jetracer/package.xml` doesn't declare `robot_pose_ekf`, `rplidar_ros` or `gmapping`.
