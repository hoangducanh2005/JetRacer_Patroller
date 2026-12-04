# JetRacer Patroller — 7-Week Development Plan

> **Status:** Proposed v0.1 · 2026-12-03. Scope: [`PRD.md`](PRD.md) · Design: [`ARCHITECTURE.md`](ARCHITECTURE.md) · Progress: [`../CHANGELOG.md`](../CHANGELOG.md).

**Assumptions** (change these first if they're wrong)

- **Dates:** W1 starts Mon **2026-12-07**. W7 ends Fri **2027-01-22**. W4 has 4 working days because of the 01/01 holiday.
- **Team:** 3 people, one per stream.
  - 🤖 **Robot:** ROS
  - 🧠 **AI:** VLM and evaluation
  - 🌐 **Web:** Backend and Frontend
  - With fewer people, apply the cut order in §5 early.
- **Hardware:** 1 JetRacer, 1 GPU machine on the LAN, and access to the test office.
- **Goal by W7:**
  - **Milestone 1** (robot validation) **and Milestone 2** (web dashboard) are met, as set out in PRD §6.
  - The occupancy pipeline is chosen through the R&D experiments in ARCHITECTURE §14.

## 1. Timeline

```mermaid
gantt
    dateFormat YYYY-MM-DD
    axisFormat %d/%m
    excludes weekends
    section Stage A
    Ph1 Mapping and localization      :a1, 2026-12-07, 5d
    Ph2 Autonomous patrol             :a2, 2026-12-14, 10d
    Ph3 Occupancy pipeline B0-E2      :a3, 2026-12-21, 15d
    E3 edge detector (stretch)        :a4, 2027-01-04, 5d
    section Stage B
    Ph4 Backend and telemetry         :b1, 2026-12-21, 10d
    Ph5 Web dashboard                 :b2, 2027-01-04, 10d
    section Wrap-up
    Ph6 Smoothing and evaluation      :c1, 2027-01-18, 5d
    section Gates
    G1 Patrol works                   :milestone, 2026-12-18, 0d
    G2 VLM chosen                     :milestone, 2026-12-25, 0d
    G3+G4 Stage A done, view chosen   :milestone, 2027-01-08, 0d
    G5 MVP acceptance                 :milestone, 2027-01-22, 0d
```

## 2. Before W1 (2026-12-03 → 12-04)

- [x] On the robot, run `rosversion -d` and record the result in `CLAUDE.md`. Melodic means Python 2.7. *(Done 2026-12-03: Melodic, ros_comm 1.14.13.)*
- [ ] Run the vendor launch files (`jetracer.launch`, `lidar.launch`, `csi_camera.launch`) to confirm that the motors, LiDAR and camera all work.
- [ ] Set up NTP (`chrony`) on the robot, the GPU machine and the dev PCs.
- [ ] Test office:
  - [ ] Book access.
  - [ ] Take a photo of the floor plan.
  - [ ] **Get consent** from the people who will appear in captures (ARCHITECTURE §14.1).
- [ ] Shortlist 2–3 VLM candidates. The decision is made at gate G2.

## 3. Weekly Plan

Each week ends with a **demo on Friday on the real robot**.

### W1 · 12-07 → 12-11 · Phase 1: Mapping and localization

- 🤖 Scaffold `patroller_bringup` with `mapping.launch`.
- 🤖 Map the test office with gmapping and save it as `office_v1`.
- 🤖 Restart at `Start` and check that AMCL localizes correctly.
- 🤖 Measure the camera mount and publish the TF `base_footprint → csi_cam_0_link`.
- 🧠 Scaffold `ai_server`: `POST /v1/occupancy` (A-1), returning a stub.
- 🧠 Run the shortlisted VLMs on 20 frames taken by hand from the robot's camera, to get a first feel for accuracy and latency.
- 🌐 Help the AI stream:
  - write `ai_server/eval/replay.py`
  - prepare the `labels.csv` template
  - write the metrics script
- **Done when:** the map covers every aisle, AMCL localizes after a restart, and RViz works from a dev PC.

### W2 · 12-14 → 12-18 · Phase 2: Autonomous patrol

- 🤖 Write `patroller_msgs` (API-CONTRACTS §4).
- 🤖 Write `save_waypoint.py`, then teach 8–12 waypoints across 2 desk rows.
- 🤖 Build the patrol executor: actionlib goals to `move_base`, start and stop services, `PatrolStatus`, the unreachable path (→ `unknown`) and the lost-position abort.
- 🧠 Scaffold `patroller_perception`: capture a frame on request and save it to `captures/`, with no AI call yet. This starts the dataset.
- 🌐 Keep helping the AI stream. Read API-CONTRACTS §5–6 and DATA-SCHEMA §3 to prepare for W3.
- **Gate G1 (Fri):** one full route runs with no manual help. **Stage B may start.**

### W3 · 12-21 → 12-25 · Harden Phase 2, start Phase 3 and Phase 4

- 🤖 Hit the Phase 2 exit: **3 full routes in a row** with no collisions.
- 🤖 Finish the perception pipeline: quality check, async AI client, `CaptureResult`, and the executor's wait of up to 5 s.
- 🤖 Build `patroller_semantic_map`: RViz markers and the JSONL logs.
- 🧠 **Collect data:** capture sessions covering all 7 scenes in §14.1, for a total of at least 100 labelled captures.
- 🧠 Run **B0** through replay with 2 VLM candidates.
- 🌐 Backend: FastAPI, PostgreSQL and Alembic, with the `robots` and `robot_poses` tables, T-1/T-2 over WS, and T-3/T-4 over REST.
- 🌐 Write `patroller_bridge` with `hello` and `pose`.
- **Gate G2 (Fri):** the **VLM is chosen** using the B0 numbers, and the baseline is recorded.

### W4 · 12-28 → 12-31 (4 days) · Phase 3: E1 and E2

- 🤖 **E1:** retries and `alt_pose`.
- 🤖 **E2:** project the ROI using TF and the camera intrinsics. Check the fisheye calibration and recalibrate if the boxes miss the desks.
- 🤖 Add the `pipeline:` switch in config.
- 🧠 Evaluate E1 and E2. For E2, compare the crop variant against the box-on-frame variant.
- 🌐 Backend: O-1/O-2 with the upsert and `patrol_finished` reconciliation, `patrol_sessions`, and P-2/P-3 commands.
- 🌐 Write `backend/tools/fake_robot.py`. It replays recorded poses and observations over `/ws/robot`, so web work doesn't have to wait for the robot.
- **Done when:** E1 and E2 have been measured against B0.

### W5 · 01-04 → 01-08 · Finish Phase 3, start Phase 5

- 🧠🤖 **E3 (stretch):** a pre-trained detector through `jetson-inference`, run in shadow mode. Skip it if W4 slipped.
- 🧠🤖 Choose the final pipeline and run the Phase 3 exit checks.
- 🌐 Scaffold the frontend with Vite, React and TS, then build the features that don't depend on the view type: shared clients, `robot-tracking`, `workspace-status`, `patrols`, `history`.
- 🌐 Build **two quick prototypes**:
  - Option A: an office view
  - Option B: the map snapshot
  - Both use real Stage A data. Show them to 2–3 managers and score them against the criteria in PRD §7.
- **Gate G3 (Fri):** Stage A is done. Milestone 1 meets the criteria in PRD §6, and the pipeline is frozen.
- **Gate G4 (Fri):** the **web view is chosen**. Record the decision in PRD §7 and ARCHITECTURE §4.4.

### W6 · 01-11 → 01-15 · Phase 5: Web dashboard

- 🌐 Build the chosen `map-view`, the slot and route management (L-1, L-2), start and stop (P-1), history (P-4, O-3), and the D-1 live events.
- 🤖 Finish the bridge: commands, slot lists sent from the Backend, and the `patrol_finished` queue.
- 🧠 The AI Server pushes results to the Backend (O-1). Freeze the prompt.
- **Done when:** an operator completes the whole user flow from the dashboard (PRD §4), and the robot appears no more than 2 s behind.

### W7 · 01-18 → 01-22 · Phase 6: Smoothing, evaluation and acceptance

- 🤖 Tune TEB and the velocity limits so the robot stops smoothly at each waypoint.
- **All:** 5 or more full patrols over 2 days, then write the evaluation report:
  - accuracy
  - % unknown
  - wrong-desk rate
  - latency
  - reliability
- **All:** run the PRD §6 checklist, update `CHANGELOG.md` and the README roadmap, and give the demo.
- About half of this week is **buffer** for slips.
- **Gate G5 (Fri):** MVP acceptance.

## 4. Gates

| Gate | When | Decision | Input |
|---|---|---|---|
| G1 | End of W2 | Start Stage B | One full autonomous route |
| G2 | End of W3 | Choose the VLM model and host | B0 results for each candidate |
| G3 | End of W5 | Close Stage A and freeze the pipeline | Results for B0–E2, and E3 if it was run |
| G4 | End of W5 | Choose web view A or B | Prototypes scored against the PRD §7 criteria |
| G5 | End of W7 | Accept the MVP | The PRD §6 checklist and the evaluation report |

## 5. Priorities and Cut Order

| Priority | Items |
|---|---|
| **Must** | Phases 1–2. Phase 3 with B0, E1 and **E2**, the most novel experiment. Phase 4 telemetry and observations. Phase 5 with the chosen view and every PRD F2–F8 feature. |
| **Should** | Basic Phase 6 tuning and the evaluation report |
| **Could** | E3 edge detector, a side-by-side prototype of A and B, fine-tuning (ARCHITECTURE §14.1 options 2–3) |
| **Won't (this plan)** | VLM LoRA fine-tuning, and anything in PRD §3 |

**If the plan is behind, cut in this order:**

1. E3
2. The A/B prototype. Choose the view by judgment at G4 instead.
3. Phase 6 work beyond basic tuning
4. Fine-tuning

Never cut a PRD MVP feature. If it's still late after these cuts, **add a week**.

## 6. Risks

| Risk | Mitigation |
|---|---|
| The robot runs Melodic with Python 2.7, which slows development and leaves libraries unavailable | Keep the robot nodes thin and put heavy logic on the AI Server. Pin libraries that support 2.7 (`CLAUDE.md`). |
| Poor fisheye calibration makes the E2 ROI miss the desk | Recalibrate in W4. Fall back to a larger crop margin. |
| The VLM takes more than 4 s over Wi-Fi | Weigh latency at G2. Use smaller JPEGs or a quantized or smaller model. |
| The car-like chassis can't reach some desks | Teach `alt_pose`, adjust the route, and let unreachable desks become `unknown`. |
| With one robot shared by 3 streams, the robot is a bottleneck | Use replay (AI) and `fake_robot.py` (Web). Give the robot fixed time slots, e.g. mornings for runs and afternoons for data capture. |
| Consent or office access comes late | Sort it out before W1. Capture sessions are scheduled for W3. |
| Holiday week (W4) | W4 has a light scope, and W7 has buffer. |

## 7. Working Rhythm

- **Monday:** 30 min to plan the week, assigning tasks per stream from §3.
- **Daily:** a 10-min sync, including who has the robot and when.
- **Friday:**
  - a demo on the real robot
  - metrics from the JSONL logs
  - gate decisions
  - update `CHANGELOG.md`
- **Every PR:**
  - follows the contracts in `API-CONTRACTS.md` and `DATA-SCHEMA.md`
  - updates the docs together with the code
