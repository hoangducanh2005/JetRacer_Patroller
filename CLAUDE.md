# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status — read first

- **JetRacer_Patroller**: an autonomous office patrol robot. It maps the office, drives between desk rows, uses a VLM to decide whether each workspace is in use, and reports the results.
- **Code so far** (everything else is still docs):
  - `robot/patroller_bringup`: `launch/mapping.launch` and `config/gmapping.yaml`, plus the dev PC AMCL check tools `rviz/amcl_check.rviz`, `scripts/ros_dev_pc.sh` and `scripts/amcl_check.py`.
  - `robot/patroller_msgs`: the messages and services of API-CONTRACTS §4.
  - `robot/patroller_patrol`: `scripts/run_route.py` drives a prepared list of waypoints with `move_base`, and `launch/sim.launch` tries it without the robot. It is **not** the patrol executor: no `/patroller/*` topics or services yet.
- **Source-of-truth docs:**
  - `docs/PRD.md`: the MVP scope. Don't build or suggest anything outside it.
  - `docs/ARCHITECTURE.md`: modules, data flows, decisions.
  - `docs/API-CONTRACTS.md`: every endpoint, WS event and ROS interface, plus the error codes and retry rules. **If something isn't listed there, it doesn't exist.**
  - `docs/DATA-SCHEMA.md`: every entity and field, the enums, ID formats and storage locations. **Field names there are canonical.**
  - `CHANGELOG.md`: what's done, what's in progress and the known issues. **Read it before you implement anything, and update it in the same PR.**
  - If code and docs disagree, raise it rather than changing one to match the other without telling anyone.
- **Current focus: Stage A — local validation, with no backend and no web.** Prove that the robot can **map**, **patrol on its own** and **detect occupancy**. Results are viewed as a semantic map in RViz.
  - Stage A needs only `robot/` and `ai_server/`. Don't scaffold `backend/` or `frontend/` until Stage B starts, which is after gate G1 (end of W2) in `docs/DEVELOPMENT-PLAN.md`.
  - `docs/DEVELOPMENT-PLAN.md` has the 7-week schedule, the gates and the cut order. Check it for what's in scope this week.
  - The occupancy pipeline is chosen by running the experiments B0 → E1 → E2 → E3 (ARCHITECTURE §14). Every pipeline change must be a variant you switch on in config (`pipeline:` in `patrol.yaml`), measured against B0. Never hard-code one.
- **The web view type is undecided** (custom office view or semantic map, PRD §7). Don't build one before that decision.
- Check the repo before you assume a package, topic, endpoint or command exists. When you add one, update this file.

## Architecture in one screen

| Module | Runs on | Language | Talks to |
|---|---|---|---|
| `robot/` | Jetson Nano 4GB on the Waveshare JetRacer ROS AI Kit | ROS 1 catkin, Python 2.7 (C++ only where needed) | AI Server over REST. In Stage B, also the Backend over WS `/ws/robot`, which the robot connects out to. |
| `ai_server/` | A GPU machine on the LAN (model and host not decided yet) | Python 3, FastAPI | Stateless. It answers the robot (`POST /v1/occupancy`). In Stage B it also pushes each result to the Backend (`POST /api/v1/observations`). |
| `backend/` (Stage B) | A LAN server | Python 3, FastAPI, PostgreSQL | Robot (WS) and Frontend (REST `/api/v1`, WS `/ws/dashboard`) |
| `frontend/` (Stage B) | Browser | React, TypeScript, Vite | The Backend only |

Rules that apply across modules (the reasons are in ARCHITECTURE §13):

- **Navigation and safety never depend on the VLM or the network.**
  - At a stop, the patrol executor may wait up to 5 s per attempt for `/patroller/capture_result`. The robot is stationary and `move_base` keeps running.
  - On timeout, the result is `unknown` with reason `ai_unavailable`.
  - ❌ Never make a blocking HTTP call inside a ROS callback. HTTP runs only in `patroller_perception`'s worker thread.
- **Closed loop: the robot makes the final call.**
  - The AI Server returns each attempt's result to the robot.
  - `patroller_patrol` decides whether to retry (E1) or accept an edge decision (E3), then publishes **exactly one** `/patroller/observation` per slot per patrol.
  - Images never reach the Backend.
- **No VLM on the Nano. No video or SLAM-map streaming.**
  - Edge processing runs **only while the robot is stopped**: the quality check, the ROI and the E3 TensorRT detector.
  - Capture 640×480 JPEGs, a few per stop at most.
- **Wrap the vendor `jetracer` ROS package; never edit or fork it.** Our packages are named `patroller_*`.
- **In Stage B, `patroller_bridge` is the only robot node that talks to the Backend.**
- **No Celery, Redis or other brokers.** There is one robot, and the traffic is small.

## Robot platform facts (from `waveshare/jetracer_ros`)

- Vendor launch files:
  - `roslaunch jetracer jetracer.launch`: base driver + EKF
  - `lidar.launch`
  - `csi_camera.launch`
  - `slam.launch map_type:=gmapping`: includes `jetracer.launch`, `lidar.launch`, **`csi_camera.launch`** and `<map_type>.launch`
  - `nav.launch map_file:=...`: map_server + AMCL + move_base/TEB
- Checked on the robot (2026-12-08):
  - The vendor repo is at `~/catkin_ws/src/jetracer_ros` (package name `jetracer`). Workspace built with `catkin_make`.
  - `lidar.launch` publishes static TF `base_footprint → laser_frame` (z 0.1 m, yaw π: the LiDAR faces backwards).
  - No vendor launch file starts `joy_node`. The `jetracer` node only subscribes to `/cmd_vel`.
  - `launch/joy.launch` and `scripts/teleop_joy.py` in the vendor folder are **local, untracked files** added by the team, not vendor code. `mapping.launch` uses `teleop_joy.py`.
  - The vendor `package.xml` doesn't declare `robot_pose_ekf`, `rplidar_ros` or `gmapping`, so `roslaunch-check` on any launch file that includes vendor launch files always fails.
- Save a map: `rosrun map_server map_saver -f ~/patroller_data/maps/<map_id>`.
- Topics:
  - `/cmd_vel`
  - `/odom`: EKF-fused, frame `odom` → `base_footprint`
  - `/odom_raw`
  - `/imu`
  - `/scan`
  - `/csi_cam_0/image_raw`
  - `/amcl_pose`
  - `/move_base/*`
- Frames: `map` → `odom` → `base_footprint`.
- **Camera TF gap:** the vendor launch files don't publish `base_footprint → csi_cam_0_link`. `patroller_bringup` must publish it from measured mount values. E2's ROI projection depends on it.
- The chassis is car-like (Ackermann), so it **can't rotate in place**, and its minimum turning radius is about 0.5 m. Every waypoint needs a reachable heading (`yaw`).
- **Base driver watchdog:** the vendor `jetracer` node zeroes the velocity if no `/cmd_vel` arrives for 1 s. Anything that drives the robot must keep publishing.
- **Leading-slash frame IDs:** vendor nodes publish `frame_id: "/odom"` (`odom_ekf.py`) and `"/csi_cam_0_link"` (camera). tf2-based consumers, such as RViz on Noetic, may reject these IDs, so use TF and `/amcl_pose` instead of the `/odom` message.
- For the robot's pose, read TF `map→base_footprint`. Don't use `/amcl_pose`, which only updates after the robot has moved about 0.2 m.
- **ROS distro: Melodic** (verified on the robot 2026-12-03: `rosversion -d` → `melodic`, ros_comm `1.14.13`).
- **JetPack 4.5.1** (L4T R32.5.1, from `cat /etc/nv_tegra_release`). Check TensorRT/`jetson-inference` support against this version (E3).
- On Melodic, `rospy` is **Python 2.7**, so robot code must avoid:
  - f-strings, type-hint syntax, `dataclasses`, the walrus operator.
  - Start each file with `from __future__ import print_function, division`.
  - ✅ `rospy.loginfo("slot=%s state=%s", slot_id, state)`
  - ❌ `rospy.loginfo(f"slot={slot_id}")`
  - Pin Python 2.7-compatible libraries, e.g. `websocket-client` 0.59.x.

## Cross-component contracts

Keep these identical in ROS messages, the AI Server, the API, PostgreSQL and the TS types.

- **Workspace key:** `slot_id`, e.g. `A-03`. It is the only way any module refers to a workspace.
- **Spatial source of truth: the `map` frame.** It holds the waypoints (where the robot stands), the desk positions and the robot's poses. Any web view is derived from `map`, and only the Backend converts frames.
- **Units and frames** follow ROS REP 103 / REP 105:
  - lengths in meters, angles in radians, time in seconds
  - `yaw` increases counter-clockwise and stays within (-π, π]
- **Time:** `stamp` / `captured_at` comes from the robot clock, as UTC epoch seconds. Every machine runs NTP (`chrony`).
- **Occupancy state:** exactly `occupied`, `vacant` or `unknown`, lowercase everywhere.
  - Use `unknown` whenever the robot can't tell (`reason`: `low_confidence`, `image_unusable`, `out_of_view`, `unreachable`, `ai_unavailable`). Never turn it into `vacant`.
  - `decided_by` says who decided: `vlm`, `edge` or `rule`. `pipeline` says which experiment variant was running: `B0`, `E1`, `E2` or `E3`.
  - "No data" (never observed) is **not** a fourth state. It just means there is no observation record yet.
- **One observation per `(patrol_session_id, slot_id)`.**
  - On the robot, the patrol executor enforces this.
  - In Stage B, the Backend upserts each incoming result (API-CONTRACTS §6.1): a higher `attempt` wins, and for the same attempt a real result beats a `rule` placeholder.
  - `patrol_finished` reconciles the Backend with the robot's final results.
  - The Backend gets observations from two sources: the AI Server for VLM results, and the bridge for `rule` and `edge` results.
- **IDs:** `patrol_session_id` = `20261203T103000Z_rows_ab` (no `:`, so it's safe in paths). The other ID formats are in DATA-SCHEMA §1.1.
- **Changing a contract:** update `API-CONTRACTS.md` / `DATA-SCHEMA.md`, the `.msg`/`.srv`, the Pydantic models and the TS types in the same PR. Breaking changes need a version bump (DATA-SCHEMA §6).

## Robot data (not in git)

- `~/patroller_data/maps/`: SLAM maps
- `~/patroller_data/waypoints.yaml`: slot → waypoint pose, plus routes (example in ARCHITECTURE §8)
- `~/patroller_data/observations/*.jsonl`: Stage A observation logs
- `~/patroller_data/captures/<patrol_session_id>/<slot_id>_<attempt>.jpg` + `.json`: Stage A captures, used for evaluation and offline replay (`ai_server/eval/replay.py`); test office only, deleted after evaluation
## Commands

When you scaffold a component, fill in its row, including a command that runs one single test:

| Component | Run | Lint | Test all | Single test |
|---|---|---|---|---|
| `robot/` | On the Jetson: `cd ~/catkin_ws && catkin_make`, then `roslaunch patroller_bringup mapping.launch` | TBD | `cd robot/patroller_patrol && python -m pytest test`. Static check: `roslaunch --nodes patroller_bringup mapping.launch` | `python -m pytest test/test_guard.py -k fit_is_high` |
| `ai_server/` | TBD | TBD | TBD | TBD |
| `backend/` | TBD | TBD | TBD | TBD |
| `frontend/` | TBD | TBD | TBD | TBD |

To deploy a robot package from a dev PC to the Jetson (code is edited on the PC; the Jetson's `~/catkin_ws/src/` is a copy):

```bash
rsync -av --delete --exclude='__pycache__/' --exclude='*.pyc' \
  robot/patroller_bringup/ <user>@<robot-ip>:catkin_ws/src/patroller_bringup/
ssh <user>@<robot-ip> 'source /opt/ros/melodic/setup.bash && cd ~/catkin_ws && catkin_make'
```

To view the robot from a dev PC (Stage A):

- Ubuntu 24.04 has no native ROS 1 packages, so the dev PC uses ROS Noetic from RoboStack in a conda env. Noetic tools work with the robot's Melodic master (verified 2026-12-11).
- One-time setup. Use the minimal package set: the full `ros-noetic-desktop` pulls in large extras and failed to download once.

  ```bash
  conda create -n ros_noetic --override-channels --strict-channel-priority -c robostack-noetic -c conda-forge \
    ros-noetic-rviz ros-noetic-roslaunch ros-noetic-rostopic ros-noetic-rosservice ros-noetic-rosnode \
    ros-noetic-tf ros-noetic-tf2-ros ros-noetic-teleop-twist-keyboard ros-noetic-std-srvs \
    ros-noetic-nav-msgs ros-noetic-geometry-msgs ros-noetic-sensor-msgs
  ```

- **Network:** the robot has a static address on the office Wi-Fi. It isn't written here: ask the team for `<robot-ip>` and the SSH `<user>`.
- **Fallback when Wi-Fi fails:** a direct LAN cable. The PC shares the link and gives the robot an address:

  ```bash
  nmcli connection add type ethernet ifname <pc-eth-iface> con-name jetson-direct ipv4.method shared
  nmcli connection up jetson-direct
  journalctl -u NetworkManager --since "-5 min" | grep DHCPACK   # robot IP
  ```

- On the robot, set `ROS_IP` **before** anything starts the ROS master. Otherwise the master advertises the robot's hostname, which the PC can't resolve. The robot's `~/.bashrc` sets both variables to the Wi-Fi IP, but only for interactive shells. Export both explicitly in `ssh <host> '<command>'` calls, and when you connect over the LAN cable:

  ```bash
  export ROS_IP=<robot-ip> ROS_MASTER_URI=http://<robot-ip>:11311
  roslaunch jetracer nav.launch map_file:=$HOME/patroller_data/maps/office_v1.yaml
  ```

- On the PC (source `ros_dev_pc.sh`, don't execute it):

  ```bash
  source robot/patroller_bringup/scripts/ros_dev_pc.sh <robot-ip>    # env, ROS_IP, QT_QPA_PLATFORM=xcb
  rviz -d robot/patroller_bringup/rviz/amcl_check.rviz                # map, scan, particles, amcl_pose
  python robot/patroller_bringup/scripts/amcl_check.py --nomotion 20  # PASS/FAIL vs Start (0,0,0)
  ```

## Git rules

Follow these for every Git operation (*proposed* until the team agrees):

@docs/rules.md

## Writing docs

- Language: English. Use short bullet points and **concrete examples**, such as topic names, JSON payloads, commands and file paths, instead of prose.
- Readers are new team members and AI coding assistants, so write conventions down explicitly.
- Label anything not yet implemented as *planned* or *proposed*.
- Put one topic per file in `docs/`. The PRD holds product scope only, with no technology. Technical design goes in `ARCHITECTURE.md` or its own contract docs.
- When a phase ships, update the roadmap status in `README.md`.
