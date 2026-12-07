# Changelog

Newest entries first. Update this file in the same PR as the change it describes.

## Current: v0.1.0 (docs only, 2026-12-03)

- **State:** no source code yet. The repo holds `CLAUDE.md` and `docs/`: PRD, ARCHITECTURE, API-CONTRACTS and DATA-SCHEMA.
- **Active goal:** Stage A, Phase 1. LiDAR mapping (gmapping) and AMCL localization on the robot. This is W1 of [`docs/DEVELOPMENT-PLAN.md`](docs/DEVELOPMENT-PLAN.md) (starting 2026-12-07; MVP acceptance at G5 on 2027-01-22).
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