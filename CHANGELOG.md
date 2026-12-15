# Changelog

Newest entries first. Update this file in the same PR as the change it describes.

## Current: v0.1.0 (docs only, 2026-12-03)

- **State:** the only code is `robot/patroller_bringup` (mapping launch, dev PC AMCL check tools), `robot/patroller_msgs` and `robot/patroller_patrol` (test route runner and simulation). The rest of the repo is `CLAUDE.md` and `docs/`: PRD, ARCHITECTURE, API-CONTRACTS, DATA-SCHEMA, DEVELOPMENT-PLAN and rules.
- **Active goal:** Stage A, Phase 1. LiDAR mapping (gmapping) and AMCL localization on the robot. This is W1 of [`docs/DEVELOPMENT-PLAN.md`](docs/DEVELOPMENT-PLAN.md) (starting 2026-12-07; MVP acceptance at G5 on 2027-01-22).
- **In progress (W1):** the AMCL check after a restart at `Start`, viewed in RViz on a dev PC.
  - Tools in `robot/patroller_bringup`:
    - `rviz/amcl_check.rviz`: map, scan, AMCL particles, and `amcl_pose` with covariance.
    - `scripts/ros_dev_pc.sh`: sets up the dev PC environment (RoboStack Noetic, `ROS_IP`, Wayland fix).
    - `scripts/amcl_check.py`: PASS/FAIL on convergence and on the offset from `Start`. The thresholds are proposed values.
  - **Acceptance run (2026-12-11):** map `office_v1`, vendor `nav.launch`, RViz on the dev PC over a direct LAN cable.
    - ✅ **Converges:** after a 2D Pose Estimate and 48 updates while stationary (`/request_nomotion_update`), σ fell from 0.50 m / 14.7° to **0.031 m / 0.044 m / 2.0°**. The threshold is 0.10 m / 5°.
    - ✅ **Scan matches the map:** walls and desks line up in RViz.
    - ✅ **Repeatable:** two independent runs, at 16:35 and 17:05, converged within about **5 cm / 1.3°** of each other, at `(0.04, -0.06, 74.9°)` and `(-0.01, -0.07, 73.6°)`.
    - ✅ **Noetic ↔ Melodic interop works**, and the robot and dev PC clocks differ by about 0.12 s.
    - ❌ **Not yet:** AMCL doesn't localize by itself after a restart. The robot stood about 74° off the heading used when mapping started, while AMCL starts at `(0, 0, 0°)`, so a manual 2D Pose Estimate was needed. Waiting on a definition of the `Start` pose (keep yaw 0 and mark the heading on the floor, or set the AMCL initial pose from a `start_pose.yaml`).
    - Screenshots are kept outside the repo (§9 of `docs/rules.md`), on the dev PC in `~/Pictures/JetRacer_Patroller/2026-12-11_amcl_check/`.
- **Phase 2 (W2), started:**
  - `robot/patroller_msgs`: the messages and services in API-CONTRACTS §4. Built on the robot (Melodic) 2026-12-14.
- **Next:**
  - Phase 2: autonomous patrol
  - Phase 3: occupancy experiments B0 → E3 (ARCHITECTURE §14)

## Completed

- **`docs/JETRACER_SYSTEM_AUDIT.md`, 2026-12-15:** read-only audit of the robot: sensors, SLAM, localization, navigation, control, perception, and how the code on the robot differs from Git. In Vietnamese for now.
- **`robot/patroller_patrol`, 2026-12-15:** `scripts/run_route.py` drives a prepared list of waypoints with `move_base`, and stops the robot when the LiDAR hangs, the robot is lost, a waypoint can't be reached, or the operator stops it. `launch/sim.launch` runs it without hardware. It is a test tool, not the patrol executor.
  - Test route: `Start` → the far end of the office, 11 waypoints, 44 m, on `office_v1`. The file is on the robot (`~/patroller_data/test_route.yaml`), not in git.
  - **Simulation** (ROS Noetic on a dev PC, car model fitted to the recorded drives):

    | Case | Result |
    |---|---|
    | Full route, `navfn` planner | ✅ 11/11 in 198 s, 2 cm from the last waypoint |
    | Same, with 3 obstacles that aren't on the map | ✅ 11/11 in 201 s, at least 28 cm clear |
    | Same, with the committed `GlobalPlanner` | ❌ never left `Start`: `NO PATH!` (also logged 3 times on the real robot the same day) |
    | LiDAR hangs / robot lost / Ctrl-C / terminal closed | ✅ stopped each time |
    | Aisle blocked near `Start` | ⚠️ it squeezed between the desk legs, 5 cm clear, instead of giving up |

  - **First real drive, 2026-12-15, `navfn`:** ⚠️ 8/11 waypoints, about 35 m, no `NO PATH!`. The guard stopped the robot twice because AMCL was unsure:
    - After about 17 m: σ 0.26 m. A scan-to-map match put the robot 26 cm from where it believed it was. 20 standing updates (`/request_nomotion_update`) brought that down to 6 cm, and the drive went on from T-04 by hand.
    - Between T-08 and T-09: σ 0.52 m. Not re-localized: the Wi-Fi was too weak there.
    - Both stops came right after sharp steering, and someone blocked the robot with a foot during the drive. The effect of that isn't separated yet.
  - Next: when AMCL is unsure, stop, re-localize while standing, and go on if the scan fits the map.
  - Config: `patroller_bringup/config/move_base_navfn.yaml`, the exact set driven that day.
  - Proposed: switch `move_base` to `navfn` after a real comparison. In simulation it also removed most full-lock steering and all reversing from `Start` to goal 2. The small left-right weave remains.
- **`docs/TUTORIAL.md`, 2026-12-15:** step-by-step guides for running the robot. Guide 2: open the saved map `office_v1` and find the robot on it (needs `localization.launch` from `feat/robot-amcl-start-pose`; not yet run end to end). Guide 1: open RViz on the dev PC and watch the robot map. Its launch and RViz steps were checked on the real robot over Wi-Fi with the robot standing still (`joy:=false`).
- **`robot/patroller_bringup` (W1, Phase 1), 2026-12-08:** `launch/mapping.launch` starts the chassis + EKF, LiDAR, gmapping and the gamepad in one command. The camera stays off. It includes the vendor `jetracer.launch`, `lidar.launch` and `gmapping.launch`, and overrides gmapping from `config/gmapping.yaml`. Maps are saved to `~/patroller_data/maps/`. Nothing else exists yet: don't assume any other package or endpoint.
  - Verified on the robot with the robot standing still:
    - TF tree `map → odom → base_footprint → laser_frame`, plus `base_imu_link`
    - `/scan` ~8 Hz, `/odom` ~22 Hz, `/map` ~0.3 Hz, `/joy` → `/cmd_vel` 20 Hz
    - no ERROR in the logs
  - Not yet verified: driving with the gamepad, and a full map of the office (`office_v1`).
  - Update 2026-12-11: `~/patroller_data/maps/office_v1.yaml` exists on the robot (saved 2026-12-09; origin `-50,-50`, 0.05 m/cell) and AMCL localizes on it (see In progress). Gamepad driving works with `jetracer/joy.launch`, which uses the same `teleop_joy.py`.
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
| 6 | `mapping.launch` runs `jetracer/scripts/teleop_joy.py`, which is a local file the team added to the vendor folder and is untracked in any git repo. Proposed: move it into a `patroller_*` package. Note: compared with `teleop_joy.py.bak` on the robot, the current file (edited 2026-11-06) raises the maximum speed from 0.5 to **1.0 m/s** and **flips the steering sign**. Check both before moving it. | Reinstalling the vendor package |
| 7 | CPU on the Nano while mapping: the vendor `jetracer` node uses ~95% of one core, and gmapping with 60 particles ~95% of another. Check the budget again when Phase 2 adds AMCL, `move_base` and the camera. Measured with `nav.launch` on 2026-12-11: `jetracer` ~100%, `gscam` ~35%, `amcl` ~2%, `move_base` ~2% (`rplidarNode` was at ~99% while hung, issue 9). | Phase 2 |
| 8 | Vendor nodes use frame IDs with a leading slash (`/odom` in `odom_ekf.py`, `/csi_cam_0_link` for the camera). tf2 consumers may reject them. | RViz `/odom` display, E2 |
| 9 | **LiDAR hang.** At 16:47 on 2026-12-11, `rplidarNode` stopped publishing `/scan` for about 13 minutes while the robot was being driven. The process stayed alive at about 100% CPU, and the USB device was not lost. AMCL froze, `map` disappeared from TF, and nothing raised an alert. Restarting only `rplidarNode` fixed it. A possible cause is a supply dip under motor load (not verified). A `/scan` watchdog is needed. | W2 patrol |
| 10 | ~~**Wi-Fi IP conflict.** The robot's static address was also used by another device.~~ **Resolved 2026-12-15:** the robot has a new static address. It survives a reboot, and SSH and ROS topics work from the dev PC over Wi-Fi. Still open: ask IT to reserve the address, or the conflict could come back. | — |
| 11 | ~~In the robot's `~/.bashrc`, `ROS_IP` changed when the LAN cable was plugged in and no longer matched `ROS_MASTER_URI`.~~ **Resolved 2026-12-15:** both now use the robot's static Wi-Fi address. | — |

## Major Changes

### v0.1.0 (2026-12-03): planning decisions

- **Priority:** "telemetry and web first" became **Stage A first**, a local validation of map → patrol → detect. The web comes later.
- **Web output:** the office view became **undecided**: Option A or B (PRD §7).
- **Database:** SQLite became **PostgreSQL**.
- **Occupancy flow:** became a **closed loop**. The AI Server returns each result to the robot, and in Stage B it also sends it to the Backend.
- **Edge compute:** "no inference on the Nano" became **"no VLM on the Nano"**. Light processing and the E3 detector run only while the robot is stopped.
- **IDs:** `patrol_id` became `patrol_session_id`, e.g. `20261203T103000Z_rows_ab`.

# Third-party skills
- ros1, robotics-design-patterns, robotics-testing
  - Source: https://github.com/arpitg1304/robotics-agent-skills @ b470698
  - License: Apache-2.0 (LICENSE in each folder)
  - Local change: added a "Project override" note for ROS Melodic / Python 2.7