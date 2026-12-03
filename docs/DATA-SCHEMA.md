# JetRacer Patroller — Data and Storage Schema

> **Status:** Proposed v0.1 · 2026-12-03 · Nothing is implemented yet. This follows [`PRD.md`](PRD.md) and [`ARCHITECTURE.md`](ARCHITECTURE.md). The messages that carry this data are in [`API-CONTRACTS.md`](API-CONTRACTS.md).

**Rules**

- **The field names here are canonical.** ROS messages, Pydantic models, TS types, SQL columns and files must all use exactly these names.
- **If a field isn't listed here, it doesn't exist.** Add it here first, in the same PR as the code.
- **Detail levels:**
  - 🟢 **Detailed:** implement it as written.
  - 🟡 **High-level:** finalize it when its phase starts.
- **Server database: PostgreSQL** (README tech stack). It is only used from Stage B on.

## 1. Conventions

### 1.1 Identifiers

| ID | Format | Example | Created by |
|---|---|---|---|
| `robot_id` | `^[a-z0-9-]{3,32}$` | `jetracer-01` | Config |
| `map_id` | `^[a-z0-9_]{1,32}$` | `office_v1` | The operator, when saving a SLAM map |
| `slot_id` | `^[A-Z]{1,2}-[0-9]{2,3}$` (row, then desk number) | `A-03` | The operator |
| `route_id` | `^[a-z0-9_]{1,32}$` | `rows_ab` | The operator |
| `patrol_session_id` | `<UTC start as YYYYMMDDTHHMMSSZ>_<route_id>` | `20261203T103000Z_rows_ab` | The robot in Stage A; the Backend in Stage B |
| `layout_id` | `^[a-z0-9_]{1,32}$` | `floor3` | The operator (Option A only) |
| `id` (poses, observations) | Server-generated `bigint` | `1532` | The Backend |

- `slot_id` is the join key across every module.
- `patrol_session_id` contains no `:`, so it is safe to use in file paths, e.g. `captures/<patrol_session_id>/`.

### 1.2 Coordinate frames and units

| Frame | Origin and axes | Used for |
|---|---|---|
| `map` | The SLAM map origin. ENU: +x forward, +y left (ROS REP 103) | Waypoints, desk boxes and robot poses. **This is the source of truth.** |
| `odom` | Where the robot started. It drifts over time. | Robot poses, but only when no map is loaded |
| `layout` (Option A) | Bottom-left corner of the office layout. +x right, +y up. | OfficeLayout, a slot's `layout_geom`, and poses sent to the Frontend |
| `image` | Top-left pixel. +x right, +y down. Integer pixels. | `roi` |

- **Units:** meters, radians, seconds.
- **`yaw`:** within (-π, π], counter-clockwise positive, 0 along +x.
- **Frame conversion:** only the Backend converts `map` → `layout` (ARCHITECTURE §7).

### 1.3 Time

- **Which clock:**
  - `stamp` and `captured_at` come from the robot's clock.
  - `received_at`, `created_at` and `updated_at` come from the server's clock.
  - Every machine runs NTP (`chrony`).
- **How time is written:**

  | Where | Format |
  |---|---|
  | ROS | `time` |
  | JSON and files | UTC epoch seconds as a float, with ms precision |
  | PostgreSQL | `timestamptz` |

### 1.4 Enums

| Enum | Values |
|---|---|
| `occupancy_state` | `occupied`, `vacant`, `unknown` |
| `observation_reason` | `person_present`, `no_person`, `low_confidence`, `image_unusable`, `out_of_view`, `unreachable`, `ai_unavailable` |
| `decided_by` | `vlm`, `edge`, `rule` |
| `pipeline` | `B0`, `E1`, `E2`, `E3` |
| `patrol_status` | `in_progress`, `completed`, `stopped`, `aborted` |
| `end_reason` | `operator_stop`, `lost_position`, `internal_error` |
| `pose_frame` | `map`, `odom` (robot → Backend); `layout`, `map` (Backend → Frontend) |
| `observation_source` | `ai_server`, `robot` (server only) |

- **In PostgreSQL**, store enums as `text` with a `CHECK` constraint. That's easier to extend than native `ENUM` types.
- **UI labels** such as "Occupied", "Vacant" and "Unknown" are for display only and are never stored.

### 1.5 Type mapping

| Logical type | JSON | ROS | PostgreSQL | TypeScript |
|---|---|---|---|---|
| string | string | `string` | `text` | `string` |
| int | number | `uint8` / `uint16` | `int2` / `int4` / `int8` | `number` |
| float | number | `float32` / `float64` | `float4` / `float8` | `number` |
| bool | boolean | `bool` | `bool` | `boolean` |
| time | number (epoch seconds) | `time` | `timestamptz` | `number` |
| object | object | — | `jsonb` | `interface` |

## 2. Entity Relationships

```mermaid
erDiagram
    ROBOT ||--o{ ROBOT_POSE : reports
    ROBOT ||--o{ PATROL_SESSION : runs
    PATROL_ROUTE ||--o{ PATROL_SESSION : "is run as"
    PATROL_ROUTE }o--o{ WORKSPACE_SLOT : "visits in order"
    PATROL_SESSION |o--o{ ROBOT_POSE : "trail"
    PATROL_SESSION ||--o{ OCCUPANCY_OBSERVATION : produces
    WORKSPACE_SLOT ||--o{ OCCUPANCY_OBSERVATION : "observed in"
    WORKSPACE_SLOT ||--|| PATROL_WAYPOINT : "same slot_id (robot side)"
    OFFICE_LAYOUT |o--o{ WORKSPACE_SLOT : "draws (Option A)"
```

- A **PatrolWaypoint lives only on the robot**, in a file. It is linked to the server's data only through `slot_id`.

## 3. Entities

The columns below are: Field | Type | Req | Default | Notes. In the Req column, "server" means the server sets the value.

### 3.1 Robot 🟡 (Stage B)

- **Stored in:** PostgreSQL `robots`. In the MVP there is exactly one row. Stage A doesn't store it.

| Field | Type | Req | Default | Notes |
|---|---|---|---|---|
| `robot_id` | string | ✓ | — | **PK**, e.g. `jetracer-01` |
| `display_name` | string | ✓ | `robot_id` | |
| `map_id` | string | — | `null` | From the latest `hello` |
| `pipeline` | `pipeline` | — | `null` | From the latest `hello` |
| `software_version` | string | — | `null` | From the latest `hello` |
| `last_seen_at` | time | — | `null` | When the robot's last message arrived |
| `created_at` | time | server | `now()` | |

- `online` is **worked out, not stored**: the robot is online if `last_seen_at` is within the last 3 s (API-CONTRACTS §5).

### 3.2 RobotPose 🟢

- **Stored in:** PostgreSQL `robot_poses`, from Stage B. In Stage A, poses aren't stored; you look at them in RViz.

| Field | Type | Req | Default | Notes |
|---|---|---|---|---|
| `id` | int | server | identity | **PK** |
| `robot_id` | string | ✓ | — | **FK** → `robots` |
| `patrol_session_id` | string | — | `null` | **FK** → `patrol_sessions`; null when there is no active patrol |
| `stamp` | time | ✓ | — | Robot clock, the time the pose was measured |
| `frame_id` | `pose_frame` | ✓ | — | `map` or `odom` |
| `x`, `y` | float | ✓ | — | Meters, finite, `|v| ≤ 1000` |
| `yaw` | float | ✓ | — | Radians, within (-π, π] |
| `received_at` | time | server | `now()` | |

- **Indexes:**
  - `(robot_id, stamp)`
  - `(patrol_session_id, stamp)`
- **Volume:** at 5 Hz, about 18,000 rows per hour while the robot is running. How long to keep them is PRD Q6.

### 3.3 PatrolWaypoint 🟢 (robot only)

- **Stored in:** `~/patroller_data/waypoints.yaml` on the robot. It is not in git, and it's **never stored on the server** (ARCHITECTURE D5).

| Field | Type | Req | Default | Notes |
|---|---|---|---|---|
| `version` | int | ✓ | `1` | At file level. The file's schema version. |
| `map_id` | string | ✓ | — | At file level. Must match the map that's loaded, or `MAP_MISMATCH` |
| `waypoints[].slot_id` | string | ✓ | — | Unique within the file |
| `waypoints[].pose` | object `{x, y, yaw}` | ✓ | — | `map` frame. Where the robot stands, facing the desk. |
| `waypoints[].alt_pose` | object `{x, y, yaw}` | — | `null` | Second viewpoint, used by E1 |
| `waypoints[].desk` | object `{x, y, w, d}` | E2, E3 | `null` | Desk box: its center in `map`, plus `w` across the robot's view and `d` along it. The box is aligned with `pose.yaw`. The defaults are `w: 1.2` and `d: 0.7`. If there's no box, the marker is drawn 0.8 m ahead of `pose`. |
| `routes` | map of `route_id` → `slot_id[]` | — | `{}` | At file level. Stage A routes only. |

```yaml
version: 1
map_id: office_v1
waypoints:
  - slot_id: A-03
    pose: {x: 2.10, y: 3.45, yaw: 1.57}
    alt_pose: {x: 2.60, y: 3.40, yaw: 1.80}
    desk: {x: 2.10, y: 4.25, w: 1.2, d: 0.7}
routes:
  rows_ab: [A-01, A-02, A-03, A-04, B-04, B-03, B-02, B-01]
```

### 3.4 WorkspaceSlot 🟢 core fields / 🟡 view fields

- **Stored in:** PostgreSQL `workspace_slots`, from Stage B. In Stage A, a slot exists only as `slot_id` in `waypoints.yaml`.

| Field | Type | Req | Default | Notes |
|---|---|---|---|---|
| `slot_id` | string | ✓ | — | **PK** |
| `label` | string | ✓ | `slot_id` | Display name |
| `active` | bool | ✓ | `true` | Deleting a slot sets this to `false`, so its history is kept |
| `layout_id` | string | — | `null` | 🟡 **FK** → `office_layouts` (Option A) |
| `layout_geom` | object `{x, y, w, h, rotation}` | — | `null` | 🟡 `layout` frame, in meters and radians (Option A) |
| `created_at`, `updated_at` | time | server | `now()` | |

- For Option B, the server would need desk positions from the robot. How it gets them is undecided (§7).

### 3.5 PatrolRoute 🟡

- **Stored in:**
  - Stage A: `routes:` in `waypoints.yaml`
  - Stage B: PostgreSQL `patrol_routes` + `patrol_route_stops`

| Table | Field | Type | Req | Notes |
|---|---|---|---|---|
| `patrol_routes` | `route_id` | string | ✓ | **PK** |
| | `name` | string | ✓ | E.g. "Rows A–B" |
| | `created_at`, `updated_at` | time | server | |
| `patrol_route_stops` | `route_id` | string | ✓ | **FK**; **PK** `(route_id, seq)` |
| | `seq` | int | ✓ | Starts at 0 and sets the visiting order |
| | `slot_id` | string | ✓ | **FK**. `UNIQUE (route_id, slot_id)`: a slot appears at most once per route |

### 3.6 PatrolSession 🟢

- **Stored in:**
  - Stage A: `~/patroller_data/patrol_sessions.jsonl`, one line written when the session ends
  - Stage B: PostgreSQL `patrol_sessions`

| Field | Type | Req | Default | Notes |
|---|---|---|---|---|
| `patrol_session_id` | string | ✓ | — | **PK** (§1.1) |
| `robot_id` | string | ✓ | — | **FK** (Stage B) |
| `route_id` | string | ✓ | — | **FK** (Stage B) |
| `slot_ids` | string[] | ✓ | — | A **snapshot** of the route taken at the start, so later edits to the route don't change history |
| `pipeline` | `pipeline` | ✓ | — | |
| `status` | `patrol_status` | ✓ | `in_progress` | |
| `started_at` | time | ✓ | — | |
| `ended_at` | time | — | `null` | Set when the status becomes terminal |
| `end_reason` | `end_reason` | — | `null` | Required for `stopped` (`operator_stop`) and for `aborted` |

- **Lifecycle:** `in_progress` → `completed` | `stopped` | `aborted`. A session in a terminal state never changes.
- **Derived values:** `total = len(slot_ids)`, and the count of each state comes from the observations.

### 3.7 OccupancyObservation 🟢

- **Stored in:**
  - Stage A: ROS `Observation.msg`, plus `~/patroller_data/observations/YYYY-MM-DD.jsonl`, one object per line
  - Stage B: PostgreSQL `occupancy_observations`

| Field | Type | Req | Default | Notes |
|---|---|---|---|---|
| `id` | int | server | identity | **PK**, PostgreSQL only |
| `patrol_session_id` | string | ✓ | — | **FK** |
| `slot_id` | string | ✓ | — | **FK** |
| `state` | `occupancy_state` | ✓ | — | |
| `confidence` | float | ✓ | `0.0` | 0.0–1.0. Always 0 when `decided_by = rule`. |
| `reason` | `observation_reason` | ✓ | — | Must fit the state (§5) |
| `decided_by` | `decided_by` | ✓ | — | |
| `attempt` | int | ✓ | `1` | 1–5: the attempt that decided |
| `pipeline` | `pipeline` | ✓ | — | |
| `prompt_version` | string | — | `null` | Set when `decided_by = vlm` |
| `captured_at` | time | ✓ | — | Robot clock, from the attempt that decided |
| `received_at` | time | server | `now()` | PostgreSQL only |
| `source` | `observation_source` | server | — | PostgreSQL only: which channel delivered it |

- **Constraints:**
  - `UNIQUE (patrol_session_id, slot_id)`
  - Index `(slot_id, captured_at DESC)`, used for each slot's latest state and its history
- **Latest state of a slot** (PRD F7): the row with the newest `captured_at` for that `slot_id`. **No data** means the slot has no rows.

```json
{"v": 1, "patrol_session_id": "20261203T103000Z_rows_ab", "slot_id": "A-03", "state": "occupied",
 "confidence": 0.91, "reason": "person_present", "decided_by": "vlm", "attempt": 2,
 "pipeline": "E1", "prompt_version": "occupancy_v1", "captured_at": 1764757842.4}
```

### 3.8 OfficeLayout 🟡 (Option A only, and only if it's chosen, PRD §7)

- **Stored in:** PostgreSQL `office_layouts`.

| Field | Type | Req | Default | Notes |
|---|---|---|---|---|
| `layout_id` | string | ✓ | — | **PK** |
| `name` | string | ✓ | — | |
| `version` | int | ✓ | `1` | Goes up by one on every edit |
| `width_m`, `height_m` | float | ✓ | — | Size of the floor |
| `elements` | object | ✓ | — | Walls, doors and desk rows as polylines or polygons in the `layout` frame |
| `alignment` | object | — | `null` | `{map_id, tx, ty, theta, ref_points: [{name, layout: {x, y}, map: {x, y}}]}`. Only valid for its `map_id`. |
| `created_at`, `updated_at` | time | server | `now()` | |

- **Option B alternative, MapSnapshot:** `{map_id (PK), image (PNG), resolution_m_per_px, origin {x, y, yaw}, uploaded_at}`.
  - The values come from the `map_server` YAML file.
  - It is uploaded once per map and never streamed.

## 4. Storage Strategy

**Robot (Jetson Nano)**

| Data | Location | In git |
|---|---|---|
| SLAM maps | `~/patroller_data/maps/<map_id>.yaml` + `.pgm` | No |
| Navigation config | `robot/patroller_bringup/config/*.yaml` (move_base and AMCL overrides, `patrol.yaml`) | Yes |
| Patrol waypoints and Stage A routes | `~/patroller_data/waypoints.yaml` (§3.3) | No |
| Stage A observations | `~/patroller_data/observations/YYYY-MM-DD.jsonl` (§3.7) | No |
| Stage A patrol sessions | `~/patroller_data/patrol_sessions.jsonl` (§3.6) | No |
| Stage A captures | `~/patroller_data/captures/<patrol_session_id>/<slot_id>_<attempt>.jpg` + `.json` (CaptureResult plus `model` and `latency_ms`) | No; deleted after evaluation |

**Server (Stage B, PostgreSQL)**

| Table | Entity | Notes |
|---|---|---|
| `robots` | Robot | One row in the MVP |
| `robot_poses` | RobotPose | The largest table. Retention is PRD Q6. |
| `workspace_slots` | WorkspaceSlot | |
| `patrol_routes`, `patrol_route_stops` | PatrolRoute | |
| `patrol_sessions` | PatrolSession | |
| `occupancy_observations` | OccupancyObservation | |
| `office_layouts` (Option A) / `map_snapshots` (Option B) | OfficeLayout / MapSnapshot | Only the table for the chosen view is created |

- **Never stored on the server:**
  - images
  - waypoint poses
  - SLAM maps, apart from the read-only Option B snapshot

## 5. Data Consistency Rules

1. **Slot ↔ waypoint is 1:1, through `slot_id`.** The server never stores waypoint poses, and the robot never stores layout geometry.
2. **Routes must be consistent:**
   - Every slot on a route exists (FK).
   - Every slot has a waypoint on the robot. This is checked when a patrol starts, and a missing one gives `WAYPOINT_MISSING`.
   - A slot appears at most once per route.
3. **One observation per `(patrol_session_id, slot_id)`.** On the robot, the patrol executor enforces this. In the Backend, the upsert rule does (API-CONTRACTS §6.1).
4. **Allowed combinations of state, reason and `decided_by`:**

   | `state` | Allowed `reason` | Allowed `decided_by` |
   |---|---|---|
   | `occupied` | `person_present` | `vlm`, `edge` |
   | `vacant` | `no_person` | `vlm`, `edge` |
   | `unknown` | `low_confidence`, `image_unusable`, `out_of_view` | `vlm`, `edge` |
   | `unknown` | `unreachable`, `ai_unavailable` | `rule`, which always has `confidence = 0` |

5. **`unknown` is never turned into `vacant`.** "No data" means there is no row. It is not a stored state.
6. **SLAM maps are independent of the office UI:**
   - No server table refers to SLAM files or map pixels, except the read-only Option B snapshot.
   - Layout coordinates never reach the robot.
   - Editing the layout never touches the waypoints.
7. **Data is tied to one map:**
   - `waypoints.yaml.map_id` must equal the map that's loaded.
   - `OfficeLayout.alignment.map_id` must equal the robot's `map_id` from `hello`. If it doesn't, the alignment is stale and the Backend stops sending poses in `layout` until someone re-aligns.
   - A new SLAM map means teaching the waypoints again.
8. **A session in a terminal state never changes.** A `completed` session has exactly one observation for each entry in `slot_ids`.

## 6. Migration Notes

| Artifact | Version marker | How it changes |
|---|---|---|
| PostgreSQL schema | Alembic revision in `backend/migrations/` | One revision per PR that changes a table. Run `alembic upgrade head` on deploy. Never edit a revision that has already been applied. |
| REST / WS contracts | `/api/v1`, `/v1`, WS `"v": 1` | Additive changes go in place. A breaking change goes in `v2`, which runs alongside `v1` until every sender has moved. |
| ROS msgs and srvs | `patroller_msgs` package version | Only add fields. Rebuild and redeploy every robot package together (catkin). |
| `waypoints.yaml` | `version: 1` | The loader accepts the current version and the one before. Write an upgrade script when v2 is needed. |
| JSONL logs | `"v": 1` on every line | Never rewritten; readers handle every version |

**Backward compatibility:**

- **Only add.**
  - New fields must be optional and have a default.
  - Readers ignore fields they don't know (API-CONTRACTS §1).
- **Never rename a field or change its type or unit.** Add a new field, mark the old one deprecated, and remove it in the next major version.
- **New enum values:**
  - Add them here first.
  - Update the consumers before any producer starts sending the new value, because unknown enum values are rejected.
- **Moving from Stage A to Stage B:** the JSONL field names are the same as the PostgreSQL column names. Stage A logs can therefore be imported into `occupancy_observations` and `patrol_sessions` without any mapping, with `source = robot`.

## 7. Open Items

| # | Item | Linked to |
|---|---|---|
| 1 | Option B: how desk positions reach the server, e.g. the robot sends a read-only copy of its desk boxes | PRD Q1 (web view) |
| 2 | How long `robot_poses` and observations are kept | PRD Q6 |
| 3 | What happens to an `in_progress` session while the robot is offline | PRD Q4 |
