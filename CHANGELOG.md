# Changelog

Newest entries first. Update this file in the same PR as the change it describes.

## Current: v0.1.0 (docs only, 2026-12-03)

- **State:** no source code yet. The repo holds `CLAUDE.md` and `docs/`: PRD, ARCHITECTURE, API-CONTRACTS and DATA-SCHEMA.
- **Active goal:** Stage A, Phase 1. LiDAR mapping (gmapping) and AMCL localization on the robot. This is W1 of [`docs/DEVELOPMENT-PLAN.md`](docs/DEVELOPMENT-PLAN.md) (starting 2026-12-07; MVP acceptance at G5 on 2027-01-22).
- **In progress (W1):** the AMCL check after a restart at `Start`, viewed in RViz on a dev PC.
  - `robot/patroller_bringup/rviz/amcl_check.rviz`: an RViz config showing the map, scan, AMCL particles and `amcl_pose` with covariance.
  - `robot/patroller_bringup/scripts/ros_dev_pc.sh`: sets up the dev PC environment (RoboStack Noetic, `ROS_IP`, Wayland fix).
  - `robot/patroller_bringup/scripts/amcl_check.py`: PASS/FAIL on AMCL convergence and the offset from `Start`. The thresholds are proposed values.
  - `patroller_bringup` is not a catkin package yet (no `package.xml`). These files run directly from the repo.
- **AMCL acceptance run (2026-12-11):** map `office_v1`, vendor `nav.launch`, RViz on the dev PC over a direct LAN cable.
  - ✅ **Converges:** after a 2D Pose Estimate and 48 updates while stationary (`/request_nomotion_update`), σ fell from 0.50 m / 14.7° to **0.031 m / 0.044 m / 2.0°**. The threshold is 0.10 m / 5°.
  - ✅ **Scan matches the map:** walls and desks line up in RViz.
  - ✅ **Repeatable:** two independent runs, at 16:35 and 17:05, converged within about **5 cm / 1.3°** of each other, at `(0.04, -0.06, 74.9°)` and `(-0.01, -0.07, 73.6°)`.
  - ✅ **Noetic ↔ Melodic interop works**, and the robot and dev PC clocks differ by about 0.12 s (issue 7).
  - ❌ **Not yet:** AMCL doesn't localize by itself after a restart. The robot stood about 74° off the heading used when mapping started, while AMCL starts at `(0, 0, 0°)`, so a manual 2D Pose Estimate was needed. Waiting on a definition of the `Start` pose (keep yaw 0 and mark the heading on the floor, or set the AMCL initial pose from a `start_pose.yaml`).
  - Screenshots are kept outside the repo (§9 of `docs/rules.md`), on the dev PC in `~/Pictures/JetRacer_Patroller/2026-12-11_amcl_check/`.
  - Gamepad teleop works: `roslaunch jetracer joy.launch` reads a SHANWAN gamepad at `/dev/input/js0`. Hold button 6 (deadman) to drive.
- **Next:**
  - Phase 2: autonomous patrol
  - Phase 3: occupancy experiments B0 → E3 (ARCHITECTURE §14)

## Completed

- **No features implemented yet.** Don't assume any code, package or endpoint exists.
- Docs baseline v0.1, which sets the scope, architecture, contracts and schema.
- Git rules in `docs/rules.md` (*proposed*), imported by `CLAUDE.md`.
- Root `.gitignore` for secrets, robot data, model weights and build output.
- Shared `.claude/settings.json`, which enables the `superpowers` plugin for the whole team.
- Robot software verified (2026-12-03): ROS **Melodic** (ros_comm 1.14.13), so robot code is Python 2.7; **JetPack 4.5.1** (L4T R32.5.1). Recorded in `CLAUDE.md` and ARCHITECTURE §3.

## Known Issues and Open Items

| # | Issue | Blocks |
|---|---|---|
| 1 | ~~The ROS distro hasn't been checked.~~ **Resolved 2026-12-03:** Melodic (ros_comm 1.14.13), Python 2.7. | — |
| 2 | The vendor launch files don't publish the camera TF `base_footprint → csi_cam_0_link` | E2 |
| 3 | No VLM model or GPU host has been chosen | Phase 3 |
| 4 | The web view (custom office view or semantic map) isn't decided | Phase 5 |
| 5 | What happens on connection loss mid-patrol is PRD Q4. Until it's decided, the default is to keep patrolling. | Phase 4 |
| 6 | Vendor nodes use frame IDs with a leading slash (`/odom` in `odom_ekf.py`, `/csi_cam_0_link` for the camera). tf2 consumers may reject them. | RViz `/odom` display, E2 |
| 7 | ~~The dev PC (Ubuntu 24.04) has no native ROS 1. It uses RoboStack Noetic in conda (`ros_noetic`), so Noetic ↔ Melodic interop has to be confirmed on the real robot.~~ **Resolved 2026-12-11:** RViz, `rostopic` and `/initialpose` all work against the robot's Melodic master. | — |
| 8 | **LiDAR hang.** At 16:47 on 2026-12-11, `rplidarNode` stopped publishing `/scan` for about 13 minutes while the robot was being driven. The process stayed alive at about 100% CPU, and the USB device was not lost. AMCL froze, `map` disappeared from TF, and nothing raised an alert. Restarting only `rplidarNode` fixed it. A possible cause is a supply dip under motor load (not verified). A `/scan` watchdog is needed. | W2 patrol |
| 9 | **Wi-Fi IP conflict.** The robot's `wlan0` uses a static `192.168.20.36/18`, but the office network is `/22` with DHCP. Another device (MAC `06:7c:1e:…`) also answers on `.36`, so the dev PC can't reach the robot over Wi-Fi. Workaround: a direct LAN cable (NetworkManager `ipv4.method shared`, which gives the robot `10.42.0.x`). | Driving without the cable while watching RViz |
| 10 | The robot's `~/.bashrc` sets `ROS_MASTER_URI=http://192.168.20.36:11311` but `ROS_IP=$(hostname -I \| awk '{print $1}')`. With the LAN cable in, `ROS_IP` becomes `10.42.0.146` and no longer matches the master. Workaround: export both explicitly before `roslaunch`. | Dev PC connection |
| 11 | **Code that exists only on the robot.** `~/catkin_ws/src/patroller_bringup` (`mapping.launch`) isn't in the repo. `joy.launch` and `teleop_joy.py` live **inside the vendor package** `jetracer_ros`, which breaks the "never edit vendor" rule. The edit on 2026-11-06 raised the maximum speed from 0.5 to 1.0 m/s and flipped the steering sign. | Reproducibility |
| 12 | The vendor `jetracer` base driver uses about 100% of one CPU core (its main loop never sleeps). It can't be edited, so CPU has to be measured whenever `patroller_*` nodes are added. | Phase 2–3 load |

## Major Changes

### v0.1.0 (2026-12-03): planning decisions

- **Priority:** "telemetry and web first" became **Stage A first**, a local validation of map → patrol → detect. The web comes later.
- **Web output:** the office view became **undecided**: Option A or B (PRD §7).
- **Database:** SQLite became **PostgreSQL**.
- **Occupancy flow:** became a **closed loop**. The AI Server returns each result to the robot, and in Stage B it also sends it to the Backend.
- **Edge compute:** "no inference on the Nano" became **"no VLM on the Nano"**. Light processing and the E3 detector run only while the robot is stopped.
- **IDs:** `patrol_id` became `patrol_session_id`, e.g. `20261203T103000Z_rows_ab`.
