# JetRacer Patroller — Architecture

> **Status:** Proposed v0.2 · 2026-12-03 · Nothing is built yet. Scope comes from [`PRD.md`](PRD.md). If this document and the PRD disagree, the PRD wins. Contracts: [`API-CONTRACTS.md`](API-CONTRACTS.md) · Data: [`DATA-SCHEMA.md`](DATA-SCHEMA.md).

## 0. At a Glance

- **Four modules:** Robot, AI Server, Backend and Frontend. They share only data contracts (§6), never code.
- **Two delivery stages:**
  - **Stage A — Local validation (now).** Uses the Robot and the AI Server only. It must show that the robot can **map**, **patrol on its own** and **detect occupancy**. Results are viewed as a semantic map in RViz. There is no backend and no web in this stage.
  - **Stage B — Server and web (later).** Adds the Backend (FastAPI + PostgreSQL) and the Frontend (React). Whether the web shows a **custom office view** or a **semantic map** is decided after Stage A (§4.4).
- **Closed loop:** the AI Server sends every result back to the robot. The robot then decides whether to move on or look again.
  - In Stage B, the AI Server also pushes each result to the Backend.
- **Experiments in Stage A:** the occupancy pipeline is chosen by running the R&D experiments B0 → E1 → E2 → E3 (§14).
- **Join key everywhere:** `slot_id`, e.g. `A-03`. Every module refers to a workspace by this ID.
- **Canonical spatial frame:** `map`, the robot's SLAM map. Every web view is derived from it.

## 1. Architecture Principles

| Principle | How it is applied |
|---|---|
| Modular, feature-based | Each feature is its own ROS package, backend feature folder or frontend feature folder (§12). |
| Loosely coupled | Modules talk only through the messages in §6. A module can be replaced without touching the others. |
| Robot, AI, Backend and Frontend are separate | They are deployed and versioned separately, and nothing is imported across modules. |
| Resource-efficient on the Jetson Nano | No VLM and no video streaming on the robot. Light image processing, plus a small detector in E3, runs **only while the robot is stopped**. Only the nodes a phase needs are running (§9). |
| Navigation maps are independent of the UI | The SLAM map and waypoints live on the robot. The UI never edits them and is never needed to navigate. |
| Safety is independent of the VLM and the network | Obstacle avoidance and motion control run entirely on the robot. The robot waits for a result only while it is standing at a stop, for at most 5 s, and `move_base` keeps running the whole time. |
| Driven by experiments (R&D) | Each change to the occupancy pipeline is a variant you switch on in config (`pipeline: B0\|E1\|E2\|E3`) and measure against the B0 baseline (§14). |
| Keep it simple | No message brokers or task queues, and one process per module. Add infrastructure only when a measurement shows it's needed. |

## 2. System Overview

```mermaid
flowchart LR
    subgraph ROBOT["Robot — Jetson Nano (ROS 1)"]
        SENS["LiDAR · CSI camera · IMU · wheel encoders"]
        NAV["Navigation<br/>gmapping · AMCL · move_base"]
        PAT["Patrol executor<br/>(decides final observation)"]
        PER["Perception<br/>quality check · ROI · edge detector"]
        SEM["Semantic map<br/>(slot → state)"]
        BRG["Bridge (Stage B)"]
        SENS --> NAV --> PAT
        PAT <--> PER
        PAT --> SEM
        PAT --> BRG
    end

    AI["AI Server (GPU, LAN)<br/>VLM"]
    RVIZ["Dev PC · RViz (Stage A)"]

    subgraph SERVER["Stage B"]
        BE["Backend<br/>FastAPI · REST · WS"]
        DB[("PostgreSQL")]
        FE["Frontend<br/>React · TS · Vite"]
        BE <--> DB
        BE -- WS / REST --> FE
    end

    PER -- "image + slot_id + ROI" --> AI
    AI -- "state + confidence" --> PER
    AI -. "results (Stage B)" .-> BE
    SEM -. "markers" .-> RVIZ
    BRG -- "pose, robot-decided observations (WS)" --> BE
    BE -- "start / stop patrol (WS)" --> BRG
```

| Module | Runs on | Owns | Must not |
|---|---|---|---|
| **Robot** | Jetson Nano 4GB | Mapping, localization, patrol, obstacle avoidance, motion control, image capture, edge pre-processing, the **final observation decision**, the local semantic map, telemetry | Run a VLM, or stream video or the SLAM map |
| **AI Server** | A GPU machine on the LAN | VLM inference and the occupancy result for each capture. In Stage B, it also pushes results to the Backend. | Store state or send commands to the robot |
| **Backend** (Stage B) | A server on the LAN | Robot link, workspace and route management, storage, live status push | Run inference or control motion directly |
| **Frontend** (Stage B) | Browser | The web view (§4.4), robot tracking, workspace status, patrol management, history | Talk to the robot or the AI Server directly |

## 3. Robot Platform (Verified)

The details below come from Waveshare's [product page](https://www.waveshare.com/jetracer-ros-ai-kit.htm) and its official ROS package, [`waveshare/jetracer_ros`](https://github.com/waveshare/jetracer_ros). The wiki refused automated access, so the entries marked *verify* still need checking on the robot.

**Hardware**

| Part | Detail |
|---|---|
| Compute | NVIDIA Jetson Nano 4GB (B01 dev kit, or Waveshare's 16GB eMMC variant) |
| Chassis | Ackermann-like: servo steering at the front and differential drive at the rear. **It can't turn in place**; the TEB config sets a minimum turning radius of 0.5 m. |
| Footprint | About 0.20 × 0.16 m (from `costmap_common_params.yaml`) |
| Drive | 37-520 DC gear motors with encoders, giving wheel odometry |
| Sub-controller | RP2040 MCU, reached over serial at `/dev/ttyACM0`, 115200 baud |
| IMU | ICM20948 or MPU9250 |
| LiDAR | RPLIDAR A1 (360°), on `/dev/ttyACM1` at 115200 baud |
| Camera | IMX219-160: 8 MP, 160° FOV, CSI. The vendor launch file streams 640×480 at 20 fps, and the calibration file is `config/camera_calibration/cam_640x480.yaml`. |
| Network | AC8265 Wi-Fi |
| Extras | Gamepad (for manual driving during mapping), 64 GB TF card |

**Vendor software** (ROS 1, catkin package `jetracer`)

- ROS distro: **Melodic** on Ubuntu 18.04, i.e. Python 2.7 (verified on the robot 2026-12-03: ros_comm 1.14.13).
- JetPack: **4.5.1** (L4T R32.5.1, verified 2026-12-03 with `cat /etc/nv_tegra_release`).

| Purpose | Command / file |
|---|---|
| Base driver + EKF | `roslaunch jetracer jetracer.launch` (runs the `jetracer` node, `robot_pose_ekf` and `odom_ekf.py`) |
| LiDAR | `roslaunch jetracer lidar.launch` (`rplidar_ros`) |
| Camera | `roslaunch jetracer csi_camera.launch` (`gscam` with `nvarguscamerasrc`) |
| Mapping | `roslaunch jetracer slam.launch map_type:=gmapping` (the alternatives are `hector`, `karto` and `cartographer`) |
| Save map | `rosrun map_server map_saver -f <name>` |
| Navigation | `roslaunch jetracer nav.launch map_file:=<path>.yaml` (`map_server`, `amcl`, then `move_base` with `GlobalPlanner` and `TebLocalPlannerROS`) |

| Topic / frame | Meaning |
|---|---|
| `/cmd_vel` | Velocity command, consumed by the base driver |
| `/odom_raw` | Wheel odometry, the driver's `/odom` remapped |
| `/imu` | IMU data |
| `/odom` | EKF-fused odometry (`nav_msgs/Odometry`, frame `odom` → `base_footprint`) |
| `/scan` | LiDAR scan, frame `laser_frame` |
| `/csi_cam_0/image_raw` | Camera image, frame `csi_cam_0_link` |
| `/amcl_pose`, `/map`, `/move_base/*` | Localization, the map and the navigation action |
| Frames | `map` → `odom` → `base_footprint` → `laser_frame` / `base_imu_link` |

- **Gap in the vendor TF tree:** no vendor launch file publishes `base_footprint → csi_cam_0_link`. Measure where the camera is mounted (x, z, pitch) and publish it from `patroller_bringup`. E2 depends on this transform.

## 4. Modules

### 4.1 Robot (ROS 1: Python 2.7, plus C++ only where it's needed)

- **Wrap the vendor package, don't fork it.** Our launch files `include` the vendor launch files and override their arguments.
- **Project packages** live under `robot/`, one feature per package:

| Package | Stage | Responsibility | Interface |
|---|---|---|---|
| `patroller_msgs` | A | Shared message and service definitions (API-CONTRACTS §4) | `CaptureResult.msg`, `Observation.msg`, `PatrolStatus.msg`, `Capture.srv`, `StartPatrol.srv` |
| `patroller_bringup` | A | Launch files and config (including the camera TF and `patrol.yaml`) | `mapping.launch`, `patrol.launch` |
| `patroller_patrol` | A | Waypoint teaching, the patrol executor, and the decision on each slot's final observation | srv `/patroller/start_patrol`, `/patroller/stop_patrol`; topics `/patroller/observation`, `/patroller/patrol_status` |
| `patroller_perception` | A | Captures a frame, does the edge pre-processing (quality check, ROI for E2, detector for E3) and calls the AI Server from a worker thread | srv `/patroller/capture` → topic `/patroller/capture_result` |
| `patroller_semantic_map` | A | Keeps the latest state per slot and publishes RViz markers and a log | topic `/patroller/semantic_map` (`MarkerArray`, latched) |
| `patroller_bridge` | B | The **only** robot node that talks to the Backend: pose, robot-decided observations, commands | WS client to `/ws/robot` |

- **Patrol executor** (`patroller_patrol`), for each stop:
  1. Send the waypoint to `move_base` through actionlib and wait for the result, with a timeout of about 120 s.
  2. If it ends `ABORTED`, retry once. If that fails too, the final result is `unknown` with reason `unreachable` and `decided_by: rule`. Go to step 6.
  3. If it ends `SUCCEEDED`, settle for `settle_s` (1 s), then call `/patroller/capture {patrol_session_id, slot_id, attempt}`. The call returns immediately.
  4. Wait up to `result_timeout_s` (5 s) for the matching `/patroller/capture_result`. The robot is stationary while it waits, and `move_base` keeps running.
     - On timeout, the result is `unknown` with reason `ai_unavailable`. In E3, the edge detector's result is used instead if there is one.
  5. **E1 and later:** if the result is `unknown` with reason `low_confidence`, `image_unusable` or `out_of_view`, and `attempt < max_attempts` (2):
     - wait `retry_delay_s` (2 s) and capture again,
     - or drive to the slot's `alt_pose` if one is defined.
  6. Publish **exactly one** final `/patroller/observation` for the slot, then go to the next stop.
  7. Stop the patrol with `Aborted: lost position` if AMCL's covariance goes over the threshold set in `patrol.yaml`.
- **Perception pipeline** (`patroller_perception`), for each capture:

| Step | Variant | What it does |
|---|---|---|
| a. Grab | all | Take the latest 640×480 frame from `/csi_cam_0/image_raw` |
| b. Quality check | E1+ | Check brightness and blur (OpenCV, a few ms). If the check fails, return `unknown` with reason `image_unusable` straight away, with no network call. |
| c. ROI | E2+ | Project the desk box (map frame) into the image using TF `map→csi_cam_0_link` and the camera intrinsics, with lens distortion handled. Output `roi: [x1, y1, x2, y2]`. If the desk isn't in the frame, return `out_of_view`. |
| d. Edge detector | E3 | A small person detector (TensorRT) runs on the ROI. A confident result is decided on the robot (`decided_by: edge`). Anything ambiguous goes on to the VLM. |
| e. VLM call | all | JPEG plus metadata go to `POST /v1/occupancy` from a worker thread, with a 4 s timeout. The result is published on `/patroller/capture_result`. |

- **Car-like chassis:** each waypoint carries a heading (`yaw`). Place waypoints where the robot can arrive facing the desk without having to turn in place.

### 4.2 AI Server (Python 3, FastAPI)

- Stateless. It takes one request per capture and returns that attempt's result.
- **Pipeline:**
  1. If an `roi` is sent, prepare the ROI input. **E2 compares two variants:** (a) crop to the ROI with a 20% margin, (b) the full frame with the ROI box drawn on it.
  2. Run the VLM with a versioned prompt (`ai_server/prompts/occupancy_v1.txt`, `occupancy_roi_v1.txt`) and a constrained answer.
  3. Output that can't be parsed, or confidence below `0.6` (configurable), becomes `unknown` with reason `low_confidence`.
- The VLM sits behind one adapter module, `vlm_client.py`. The model and the GPU host are not decided yet (§15).
- The state depends only on whether a person is present. Identity is never inferred (PRD F6).
- **Stage B:** after answering the robot, push the result to `POST /api/v1/observations` on the Backend. This is fire-and-forget, with 3 retries.
- **Replay harness:** `ai_server/eval/replay.py` re-runs the saved captures and their metadata against different prompt and ROI variants, without driving the robot (§14).

### 4.3 Backend (Stage B: Python 3, FastAPI, PostgreSQL)

- Organised by feature under `backend/app/features/`:
  - `robot_link`: the `/ws/robot` endpoint
  - `telemetry`
  - `slots`
  - `routes`
  - `patrols`
  - `observations`
  - `views`: layout data or the map snapshot, depending on the choice in §4.4
- **Each feature owns its router, schemas, service and DB models.** A feature may import from `app/core/` (config, DB session, WS hub) and from another feature's `service.py` only.
- **Observations come in from two sources:**
  - the AI Server, for VLM results
  - the robot bridge, for results decided by a rule or by the edge detector
- **The Backend keeps one observation per `(patrol_session_id, slot_id)`.**
  - It upserts each incoming result: a higher `attempt` wins.
  - A real result beats a `rule` placeholder such as `ai_unavailable` for the same attempt.
  - `patrol_finished` carries the robot's final results, and the Backend reconciles against them (API-CONTRACTS §6.1–6.2).
- It pushes live events to the browser over `/ws/dashboard` and serves CRUD and history over REST under `/api/v1`.
- The robot is marked **Offline** when nothing arrives for 3 s.

### 4.4 Frontend (Stage B: React, TypeScript, Vite)

- Organised by feature under `frontend/src/features/`:
  - `map-view`
  - `robot-tracking`
  - `workspace-status`
  - `patrols`
  - `history`
- Shared API and WS clients and types live in `src/shared/`.
- **Which web view to use is an open R&D decision.** It's made after Stage A, using real maps and results. Both options use the same data: slots, robot pose and observations, all keyed by `slot_id`.

| | **Option A — Custom office view** | **Option B — Semantic map view** |
|---|---|---|
| Background | A predefined office layout (walls, desk rows) drawn in meters | A static snapshot of the SLAM map (PNG plus the map YAML's origin and resolution), uploaded once per map version and **never streamed** |
| Slot position | From the layout | From the slot's desk pose in the `map` frame |
| Robot pose | Converted `map` → layout using 2 reference points | Drawn directly in the `map` frame |
| Setup effort | Draw the layout and align it | None beyond mapping |
| Strength / risk | Easy for managers to read / can drift out of alignment | Matches exactly what the robot sees / harder for non-technical users to read |

- The design keeps both options open. `map-view` is a single swappable component that receives `{slots, robotPose, background}` in one coordinate space and draws them as SVG.

## 5. Data Flows

**Navigation (robot only)**
`LiDAR /scan` → `gmapping` (mapping) **or** `map_server` + `AMCL` (patrol) → `move_base` (GlobalPlanner + TEB) → `/cmd_vel` → base driver → motors

**Occupancy (closed loop, with an E1 retry shown)**

```mermaid
sequenceDiagram
    participant P as patroller_patrol
    participant MB as move_base
    participant C as patroller_perception
    participant AI as AI Server
    participant S as patroller_semantic_map
    participant BE as Backend (Stage B)
    P->>MB: goal = waypoint(A-03)
    MB-->>P: SUCCEEDED
    P->>C: /patroller/capture {A-03, attempt 1}
    Note over C: edge: quality check · ROI (E2) · detector (E3)
    C->>AI: POST /v1/occupancy (JPEG + meta)
    AI-->>C: {state: unknown, reason: low_confidence}
    AI--)BE: push result (Stage B)
    C-->>P: /patroller/capture_result
    Note over P: E1: wait 2 s, retry (robot waits ≤ 5 s per attempt)
    P->>C: /patroller/capture {A-03, attempt 2}
    C->>AI: POST /v1/occupancy
    AI-->>C: {state: occupied, confidence: 0.91}
    AI--)BE: push result (Stage B)
    C-->>P: /patroller/capture_result
    P->>S: /patroller/observation (final, exactly one per slot)
    P->>MB: goal = waypoint(A-04)
```

**Telemetry (Stage B)**
`TF map→base_footprint`, sampled at 5 Hz → `patroller_bridge` → WS `/ws/robot` → Backend (stores the pose, converts it for the chosen view) → WS `/ws/dashboard` → Frontend
- Read the pose from TF rather than `/amcl_pose`, because AMCL only publishes after the robot has moved about 0.2 m.
- In Stage A, RViz shows the robot's pose directly.

**Patrol control**
- Stage A: `rosservice call /patroller/start_patrol "route: rows_ab"`
- Stage B: Frontend → `POST /api/v1/patrols` → Backend → WS `start_patrol` → bridge → `/patroller/start_patrol`

## 6. Interfaces and Messages

The full contracts are in [`API-CONTRACTS.md`](API-CONTRACTS.md) (endpoints, events, payloads, errors) and [`DATA-SCHEMA.md`](DATA-SCHEMA.md) (entities, fields, enums, storage). This section is only an overview.

| From → To | Channel | Stage | Contract IDs |
|---|---|---|---|
| Inside the robot | ROS services and topics `/patroller/*` | A | R-1…R-7 |
| Robot → AI Server | REST `POST /v1/occupancy` (JPEG + `meta`) | A, B | A-1 |
| AI Server → Backend | REST `POST /api/v1/observations` (upsert) | B | O-1 |
| Robot ↔ Backend | WS `/ws/robot` (robot connects out): `hello`, `pose`, `observation`, `patrol_progress`, `patrol_finished` ↔ `start_patrol`, `stop_patrol`, `command_ack` | B | T-1, T-2, O-2, P-2, P-3 |
| Backend ↔ Frontend | REST `/api/v1/*`, WS `/ws/dashboard` | B | T-3, T-4, O-3, P-1, P-4, L-1, L-2, D-1 |

## 7. Coordinate Frames

- **`map`** is the source of truth for anything spatial: waypoints, desk positions and robot poses.
- A waypoint is **where the robot stands** to look at a desk. The desk box is where the person would sit.
  - E2 needs the desk box set explicitly. Record it by clicking the desk in RViz with **Publish Point**, which publishes on `/clicked_point`.
  - Otherwise the desk position defaults to 0.8 m ahead of the waypoint along its `yaw`.
- **E2 projection chain:** `map` → `base_footprint` → `csi_cam_0_link` → image pixels. The last step uses the camera intrinsics.
  - The 160° lens distorts heavily. Check the distortion model in `cam_640x480.yaml`.
  - If the projected boxes miss the desks, recalibrate with ROS `camera_calibration` using the fisheye model.
- **Option A only:** the office layout has its own frame, in meters, with the origin at the bottom-left and +y up. The Backend converts `map` → layout with a 2D rigid transform worked out from 2 reference points. The conversion happens **only in the Backend**.
- **Option B:** no conversion is needed. The Frontend draws in `map` coordinates on the map snapshot.
- If a new SLAM map is made, the waypoints and desk boxes must be taught again. Under option A, the alignment must also be redone.

## 8. Storage Strategy

| Where | What | Format / location |
|---|---|---|
| Robot | SLAM map | `~/patroller_data/maps/office_v1.yaml` + `.pgm` (not in git, because it belongs to one site) |
| Robot | Navigation and patrol config | `robot/patroller_bringup/config/*.yaml` (in git), e.g. `patrol.yaml` below |
| Robot | Waypoints, desk boxes, routes | `~/patroller_data/waypoints.yaml` (example below) |
| Robot (Stage A) | Final observations log, patrol sessions log, latest semantic map | `~/patroller_data/observations/2026-12-03.jsonl`, `~/patroller_data/patrol_sessions.jsonl`, `~/patroller_data/semantic_map.json` |
| Robot (Stage A) | Captures and their metadata (for replay and evaluation) | `~/patroller_data/captures/<patrol_session_id>/<slot_id>_<attempt>.jpg` + `.json`, test office only, deleted once evaluated |
| Dev PC (Stage A) | Ground-truth labels | `eval/labels.csv`: `capture, slot_id, true_state, neighbour_occupied` |
| Server (Stage B) | Slots, routes, patrols, observations, robot poses, layout or map snapshot | PostgreSQL tables (DATA-SCHEMA §4): `robots`, `robot_poses`, `workspace_slots`, `patrol_routes`, `patrol_route_stops`, `patrol_sessions`, `occupancy_observations` (unique on `patrol_session_id, slot_id`), `office_layouts` (A) or `map_snapshots` (B) |
| Server (Stage B) | Images | **Not stored.** The AI Server is stateless and the Backend never receives images. |

```yaml
# ~/patroller_data/waypoints.yaml — the association between slot and waypoint
map: office_v1
waypoints:
  - slot_id: A-03
    pose: {x: 2.10, y: 3.45, yaw: 1.57}        # map frame; where the robot stands
    alt_pose: {x: 2.60, y: 3.40, yaw: 1.80}    # optional, used by E1
    desk: {x: 2.10, y: 4.25, w: 1.2, d: 0.7}   # desk box; required for E2
routes:
  rows_ab: [A-01, A-02, A-03, A-04, B-04, B-03, B-02, B-01]
```

```yaml
# robot/patroller_bringup/config/patrol.yaml — switching experiments needs no code change
pipeline: E1          # B0 | E1 | E2 | E3
settle_s: 1.0
result_timeout_s: 5.0
max_attempts: 2       # used from E1 on
retry_delay_s: 2.0
```

- Teach a waypoint by driving to the spot with the gamepad, then running `rosrun patroller_patrol save_waypoint.py A-03`. The script reads TF `map→base_footprint`.

## 9. Jetson Nano Resource Budget

- **Mapping session:** base driver, LiDAR and gmapping only. The camera is off.
- **Patrol session:** base driver, LiDAR, `map_server`, AMCL, `move_base`, the camera and our Python nodes.
- **Camera:** launch it at `fps:=5` instead of the vendor's 20, since only a few frames are needed per stop.
- **Images:** JPEG at 640×480, about 50 KB each. Nothing is streamed.
- **Inference:**
  - **No VLM on the Nano.**
  - The edge processing (the quality check, the ROI and, in E3, the detector) runs **only while the robot is stopped**. It never runs while the robot is driving.
- **E3 detector:**
  - It's a small TensorRT FP16 model, e.g. SSD-MobileNet-v2 or PeopleNet via `jetson-inference`. *Verify* that it supports the robot's JetPack version.
  - Load it once, when the patrol starts.
  - Check its RAM use against the 4 GB the CPU and GPU share.
- **Measure with:**
  - `tegrastats` for RAM, GPU and CPU
  - `rostopic hz /scan /odom` and `move_base` loop warnings, to see whether navigation is being starved
- **SLAM:** use gmapping, the vendor default, rather than Cartographer, which uses more CPU and memory.
- **Power mode:** use the max-performance mode (`sudo nvpmodel -m 0`) during patrols, *verify* thermals with the fan on.

## 10. Failure Handling

| Failure | Behavior |
|---|---|
| AI Server unreachable or slow (no result within 5 s) | `unknown` with reason `ai_unavailable`. In E3, the edge detector's result is used instead if there is one. The patrol continues. |
| Image too dark or blurry, or the desk is out of frame | `image_unusable` / `out_of_view`. Retried under E1, otherwise recorded `unknown`. |
| Waypoint unreachable | `unknown` with reason `unreachable`. The patrol continues (PRD §5). |
| Localization lost (AMCL covariance over the threshold) | The robot stops and the patrol ends `Aborted`. |
| Stop requested | Cancel the `move_base` goal, which halts the robot, and end the patrol `Stopped`. Observations already made are kept. |
| Backend unreachable (Stage B) | Navigation is unaffected. The bridge and the AI Server's push both retry with backoff (1, 2, 4 … 30 s). Poses are dropped while offline. What happens to observations is PRD open question #4. |
| Clock drift | Robot, AI Server and Backend run NTP (`chrony`). `captured_at` and `stamp` come from the robot. |

## 11. Delivery Plan

- Dates, owners and gates are in [`DEVELOPMENT-PLAN.md`](DEVELOPMENT-PLAN.md), a 7-week plan.

**Stage A — Local validation (robot + AI Server, no web)**

| Phase | Goal | Exit criteria (proposed) |
|---|---|---|
| 1 | Mapping and localization | An office map covering every aisle is saved. After a restart at `Start`, AMCL localizes correctly, as checked in RViz. |
| 2 | Autonomous patrol | Waypoints are taught. 3 full runs of a route in a row, with no collisions and no manual help. Unreachable stops show up as `unknown`. |
| 3 | Occupancy experiments and local semantic map | B0 is measured, and E1–E3 are run in order (§14). The best pipeline is chosen by the numbers. Every stop gives exactly one final observation, and the RViz semantic map shows the right states. |

- **Dev setup for Stage A:**
  - On the PC, run `export ROS_MASTER_URI=http://<robot-ip>:11311 ROS_IP=<pc-ip>`, then `rviz` to view `/map`, the robot and `/patroller/semantic_map`.
  - The AI Server runs on a GPU machine on the same LAN.

**Stage B — Server and web**

| Phase | Goal | Exit criteria (proposed) |
|---|---|---|
| 4 | Backend and storage | The AI Server pushes results and the bridge sends poses and robot-decided observations. Each `(patrol_session_id, slot_id)` ends up with exactly one row in PostgreSQL, and the history can be queried over REST. |
| 5 | Web dashboard | The view is chosen (A or B, §4.4). Robot tracking appears no more than 2 s behind, along with slot status, patrol start and stop, and history (PRD §6). |
| 6 | Motion smoothing and evaluation | Velocity limits and TEB are tuned for smooth stops at each waypoint. The final accuracy and reliability report is written. |

## 12. Repository Layout (target)

```
robot/                         # catkin packages (Python 2.7 / C++)
  patroller_msgs/  patroller_bringup/  patroller_patrol/
  patroller_perception/  patroller_semantic_map/  patroller_bridge/
ai_server/                     # FastAPI + VLM adapter (Python 3)
  app/  prompts/  eval/replay.py
backend/                       # Stage B — FastAPI + PostgreSQL (Python 3)
  app/core/  app/features/<feature>/  migrations/
frontend/                      # Stage B — React + TS + Vite
  src/features/<feature>/  src/shared/
docs/                          # PRD.md, ARCHITECTURE.md, contracts
```

- Create a module only when its phase starts. Stage A needs only `robot/` and `ai_server/`.

## 13. Key Decisions

| # | Decision | Why | Rejected / trade-off |
|---|---|---|---|
| D1 | Wrap the vendor `jetracer` package; never fork it | Vendor updates stay easy to take, and our code stays separate | Copying and editing vendor launch files |
| D2 | gmapping + AMCL + move_base (GlobalPlanner + TEB) | These are the vendor defaults, already tuned for this car-like chassis, and lighter than Cartographer | Cartographer (heavy on 4 GB), writing a custom planner |
| D3 | **Closed loop:** the AI Server returns each result to the robot, and the patrol executor makes the final call (retry, edge decision). In Stage B the AI Server also pushes results to the Backend, as the production flow requires. | The robot can act on what it sees, which is where the R&D lies. Stage A works without a backend, and images never reach the backend. | An open loop where results go only from the AI Server to the Backend (the robot couldn't react). Trade-off: in Stage B the Backend has two sources, so it upserts per slot (§4.3). |
| D4 | The robot waits at a stop for the result, for at most 5 s per attempt. HTTP runs in the perception worker thread. | E1 needs the result before the robot leaves. The robot is stationary and `move_base` keeps running, so safety isn't affected. | Moving on at once with inference running in the background (no re-observation possible) |
| D5 | `slot_id` is the join key, and `waypoints.yaml` on the robot maps slot → pose and desk box | Navigation data stays on the robot, and the UI refers to slots only | The UI storing robot poses |
| D6 | In Stage B the robot connects out to `/ws/robot`, and `patroller_bridge` is its only node talking to the Backend | No inbound ports on the robot, Stop commands arrive immediately, and there is one place for network code | `rosbridge` (exposes the whole ROS graph), REST polling (a slow Stop) |
| D7 | No Celery, Redis or broker | One robot means little traffic | A task queue |
| D8 | The web view type is chosen after Stage A | It's an R&D question that's best answered with real maps and results | Fixing it now |
| D9 | No VLM on the Nano. Light edge processing and the E3 detector run only while the robot is stopped. | Navigation keeps its CPU and GPU while driving, and the edge is still put to work | Running inference continuously, or putting the VLM on the device |
| D10 | Pipeline variants are switched in config (`pipeline:`) and measured against B0 | Experiments are cheap, comparable and reversible | One hard-coded pipeline |

## 14. R&D Experiments (Stage A, Phase 3)

**Protocol**

- **Same conditions:** the same test office, the same route and the same time window for every variant.
- **Labelled set:**
  - At least 100 captures, labelled by hand in `eval/labels.csv`.
  - Record `neighbour_occupied` for each capture so wrong-desk errors can be measured.
- **Tagging:** every observation and capture carries its `pipeline` tag. Results are compared from the JSONL logs.
- **Offline replay first:** iterate on prompt and ROI variants with `ai_server/eval/replay.py` over the saved captures. Drive the robot only to collect new data or to test the closed-loop behavior.
- **Order:** B0 → E1 → E2 → E3. Each experiment builds on the best result so far. The winner becomes the Stage B pipeline.

| ID | Hypothesis | What changes | Metrics | Success (proposed) |
|---|---|---|---|---|
| **B0** | — (baseline) | The full frame goes to the VLM, with no edge processing and no retries | Accuracy, % unknown, wrong-desk rate, latency p50/p95 | — |
| **E1** | Most unknowns are temporary, e.g. a passer-by or motion blur | Edge quality check, then up to 2 attempts (wait 2 s, or use `alt_pose`) | % unknown, extra seconds per slot | 50% fewer unknowns than B0, at no more than 5 s extra per slot |
| **E2** | The 160° frame shows several desks. Pointing the VLM at the target desk using SLAM geometry cuts wrong-desk errors. | Desk box projected to an `roi`. Two variants: crop vs. box drawn on the full frame | Wrong-desk rate, accuracy | 50% lower wrong-desk rate than B0, with accuracy no worse |
| **E3** | A small detector on the Nano can settle the clear cases, leaving only ambiguous ones for the VLM | TensorRT person detector on the ROI while stopped. Confident results are decided on the robot, the rest go to the VLM. Evaluation runs in **shadow mode**: the VLM is always called too, and both results are logged. | % of VLM calls avoided, accuracy vs. VLM-only, Nano RAM/GPU (`tegrastats`), navigation rates while inferring, accuracy when the AI Server is unavailable | At least 50% of VLM calls avoided, accuracy no more than 2 points lower, and no drop in navigation rates |

- Shadow mode exists only in Stage A. With no Backend yet, the two results can't conflict.

### 14.1 Dataset and Training Plan

**Principle: measure first, train later.** No model is trained before the robot is built.

- Phases 1–2 (mapping and patrol) use no CV at all.
- B0–E2 use a **pre-trained VLM, zero-shot**. Only the prompt and the ROI can be tuned.
- E3 starts from a **pre-trained person detector**, e.g. SSD-MobileNet-v2 (COCO) or PeopleNet.
- Fine-tune only when the §14 metrics miss their targets.

| Step | When | What |
|---|---|---|
| 0. Collect | From Phase 2, once patrols run | Patrols save captures to `~/patroller_data/captures/` (§8). **Use only the robot's own camera**: IMX219-160, 640×480, fisheye. Web images don't match its viewpoint or distortion. |
| 1. Label | Phase 3 | Fill in `eval/labels.csv` (`capture, slot_id, true_state, neighbour_occupied`). At least 100 captures, ideally 300–500. Add bounding boxes only if the detector will be fine-tuned. |
| 2. Measure zero-shot | Phase 3 | Run B0 through `ai_server/eval/replay.py`, with no driving needed |
| 3. Improve, cheapest first | Only if a target is missed | See the table below |

| Order | Method | Cost | Notes |
|---|---|---|---|
| 1 | Prompt and ROI tuning (E2) | Hours, no training | Versioned prompts in `ai_server/prompts/` |
| 2 | Fine-tune the E3 detector | Medium | `jetson-inference` pytorch-ssd. **Train on a GPU PC, not on the Nano** (it has 4 GB). Export ONNX, then run TensorRT on the Nano. *Verify* support on the robot's JetPack. Label boxes in VOC format with CVAT or Label Studio. |
| 3 | A small ROI classifier for E3 (e.g. MobileNetV2, occupied vs. vacant on the desk crop) | Medium | Learns exactly the question "is this desk in use?". Compare it against the detector inside E3. |
| 4 | Fine-tune the VLM (LoRA) | Highest | Last resort, and only possible with an open-weights VLM (§15 Q2) |

```bash
# Option 2: fine-tune the detector (GPU PC), then run it on the Nano. Verify the flags on your jetson-inference version.
python3 train_ssd.py --dataset-type=voc --data=data/office --model-dir=models/office --epochs=30
python3 onnx_export.py --model-dir=models/office
detectnet --model=models/office/ssd-mobilenet.onnx --labels=models/office/labels.txt \
          --input-blob=input_0 --output-cvg=scores --output-bbox=boxes
```

**Dataset rules**

- **Cover these scenes:**
  - a person seated
  - a person standing at the desk
  - a person partly hidden
  - an empty desk
  - **belongings but no person**, which counts as `vacant` (PRD Q5)
  - a person at the **next** desk only, to measure wrong-desk errors
  - a passer-by
- **Vary the conditions:** time of day and lighting, blinds open and closed, several different days.
- **Split by day or by patrol session, never by random frame.** Neighbouring frames are near-duplicates, so a random split would make the results look better than they are.
- **Privacy:**
  - Capture in the test office only, with the consent of the people who appear.
  - Never label identity.
  - Delete the captures after evaluation (§8).

## 15. Open Questions

| # | Question | Needed by |
|---|---|---|
| 1 | ~~Which ROS distro is on the robot?~~ **Resolved 2026-12-03:** Melodic (ros_comm 1.14.13). | — |
| 2 | Which VLM model, and which GPU machine runs it? What's the latency budget per capture? *Deferred.* | Phase 3 |
| 3 | Which detector model for E3, and does `jetson-inference`/TensorRT support it on the robot's JetPack? | Phase 3 (E3) |
| 4 | Are the success thresholds proposed in §14 the right ones? | Phase 3 |
| 5 | Which web view: Option A or B? If A, how is the layout created (PRD Q2)? | Phase 5 |
| 6 | What happens when the Backend link drops mid-patrol (PRD Q4)? | Phase 4 |
| 7 | How long are poses and observations kept (PRD Q6)? | Phase 4 |
