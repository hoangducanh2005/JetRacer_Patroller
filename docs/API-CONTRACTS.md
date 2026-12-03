# JetRacer Patroller — API Contracts

> **Status:** Proposed v0.1 · 2026-12-03 · Nothing is implemented yet. This follows [`PRD.md`](PRD.md) and [`ARCHITECTURE.md`](ARCHITECTURE.md). Field definitions, types and enums are in [`DATA-SCHEMA.md`](DATA-SCHEMA.md).

**Rules**

- **If an endpoint, event or field isn't in this file, it doesn't exist.** Add it here and in `DATA-SCHEMA.md` in the same PR as the code.
- **Detail levels:**
  - 🟢 **Detailed:** implement it exactly as written.
  - 🟡 **High-level:** finalize it when its phase starts (Stage B, Phases 4–5).
- "VLM Server" in older notes means the **AI Server**.

## 1. Conventions

| Topic | Rule |
|---|---|
| Transport | REST over HTTP with JSON (`application/json`). Images go as `multipart/form-data`. WebSocket uses JSON text frames. |
| Base URLs (proposed) | AI Server: `http://<ai-host>:8001/v1`. Backend: `http://<backend-host>:8000/api/v1` and `ws://<backend-host>:8000/ws/...`. They come from config and are never hard-coded. |
| Keys | `snake_case` |
| Time | UTC epoch seconds as a JSON number with millisecond precision, e.g. `1764757800.125`. Event fields end in `_at`; pose samples use `stamp`. |
| Units and frames | Meters and radians. Every pose carries `frame_id` (DATA-SCHEMA §1.2). |
| IDs and enums | As defined in DATA-SCHEMA §1.1 and §1.4. An unknown enum value is rejected with `VALIDATION_ERROR`. |
| Numbers | Finite only: no `NaN`, no `Infinity`. |
| Optional fields | Responses always include optional fields, as `null` when empty. Requests may leave them out. Receivers ignore fields they don't recognise. |
| Versioning | The version is in the path (`/v1`) and in the WS envelope (`"v": 1`). A breaking change means a new version (DATA-SCHEMA §6). |
| Security | LAN only, with no authentication in the MVP (PRD §3 excludes accounts). |

## 2. Contract Index

| ID | Channel | Endpoint / event | Sender → Receiver | Phase | Level |
|---|---|---|---|---|---|
| R-1…R-7 | ROS | `/patroller/*` services and topics | Robot-internal | 2–3 | 🟢 |
| A-1 | REST | `POST /v1/occupancy` | Robot → AI Server | 3 | 🟢 |
| T-1 | WS `/ws/robot` | `hello` / `hello_ack` | Robot ↔ Backend | 4 | 🟢 |
| T-2 | WS `/ws/robot` | `pose` | Robot → Backend | 4 | 🟢 |
| T-3 | REST | `GET /api/v1/robot/status` | Frontend → Backend | 4 | 🟢 |
| T-4 | REST | `GET /api/v1/robot/poses` | Frontend → Backend | 4 | 🟢 |
| O-1 | REST | `POST /api/v1/observations` | AI Server → Backend | 4 | 🟢 |
| O-2 | WS `/ws/robot` | `observation` | Robot → Backend | 4 | 🟢 |
| O-3 | REST | `GET /api/v1/observations` | Frontend → Backend | 5 | 🟡 |
| P-1 | REST | `POST /api/v1/patrols`, `POST /api/v1/patrols/{id}/stop` | Frontend → Backend | 4–5 | 🟡 |
| P-2 | WS `/ws/robot` | `start_patrol`, `stop_patrol` → `command_ack` | Backend ↔ Robot | 4 | 🟡 |
| P-3 | WS `/ws/robot` | `patrol_progress`, `patrol_finished` | Robot → Backend | 4 | 🟡 |
| P-4 | REST | `GET /api/v1/patrols`, `GET /api/v1/patrols/{id}` | Frontend → Backend | 5 | 🟡 |
| L-1 | REST | `/api/v1/slots`, `/api/v1/routes` | Frontend → Backend | 5 | 🟡 |
| L-2 | REST | `/api/v1/layout` (Option A) or `/api/v1/map-snapshot` (Option B) | Frontend → Backend | 5 | 🟡 |
| D-1 | WS `/ws/dashboard` | `snapshot`, `robot_status`, `robot_pose`, `patrol_progress`, `slot_status` | Backend → Frontend | 5 | 🟡 |

## 3. Standard Response Format

**REST: every response from the Backend and the AI Server**

```json
{ "ok": true, "data": { "...": "..." }, "error": null }
```

```json
{ "ok": false, "data": null,
  "error": { "code": "VALIDATION_ERROR", "message": "yaw must be within (-pi, pi]", "details": { "field": "yaw" } } }
```

- Lists return `"data": { "items": [ ... ], "next_cursor": "..." | null }`.
- The HTTP status matches the error code (§9.1).
- `code` is stable and meant for code to read. `message` is for people and may change.

**WebSocket: every message, in both directions**

```json
{ "v": 1, "type": "pose", "id": "3f2a9c1e-5b7d-4e0a-9c55-0d6f1b2a7e10", "ts": 1764757800.130, "data": { "...": "..." } }
```

| Field | Rule |
|---|---|
| `v` | Contract version, currently `1` |
| `type` | One of the types in §5–§8 |
| `id` | A UUID4 for each message, used for acks and de-duplication |
| `ts` | The sender's send time, not the measurement time |

- **WS error:** `{"v": 1, "type": "error", "id": "…", "ts": …, "data": {"code": "VALIDATION_ERROR", "message": "…", "ref": "<id of the bad message>"}}`

## 4. Robot-internal ROS Interfaces 🟢 (Stage A, Phases 2–3)

| ID | Name | Type | From → To |
|---|---|---|---|
| R-1 | `/patroller/start_patrol` | srv `patroller_msgs/StartPatrol` | operator CLI or `patroller_bridge` → `patroller_patrol` |
| R-2 | `/patroller/stop_patrol` | srv `std_srvs/Trigger` | operator CLI or bridge → `patroller_patrol` (cancels the `move_base` goal) |
| R-3 | `/patroller/capture` | srv `patroller_msgs/Capture` | `patroller_patrol` → `patroller_perception` (returns immediately) |
| R-4 | `/patroller/capture_result` | msg `patroller_msgs/CaptureResult` | perception → patrol executor (one per attempt) |
| R-5 | `/patroller/observation` | msg `patroller_msgs/Observation` | executor → semantic map, bridge (exactly one per slot per session) |
| R-6 | `/patroller/patrol_status` | msg `patroller_msgs/PatrolStatus` (latched) | executor → bridge, RViz/CLI (published on every change) |
| R-7 | `/patroller/semantic_map` | `visualization_msgs/MarkerArray` (latched) | semantic map → RViz |

```
# StartPatrol.srv
string route_id              # "rows_ab"
string patrol_session_id     # empty → the robot generates one (Stage A); set by the Backend in Stage B
string[] slot_ids            # empty → use the route in waypoints.yaml; set by the Backend in Stage B
---
bool accepted
string patrol_session_id
string error_code            # "" | PATROL_ALREADY_RUNNING | UNKNOWN_ROUTE | WAYPOINT_MISSING | MAP_MISMATCH
string message
```

```
# Capture.srv
string patrol_session_id
string slot_id
uint8 attempt
---
bool accepted
```

```
# CaptureResult.msg — one per attempt
string patrol_session_id
string slot_id
uint8 attempt
string state             # occupied | vacant | unknown
float32 confidence
string reason
string decided_by        # vlm | edge
string prompt_version    # "" unless decided_by = vlm
time captured_at
```

```
# Observation.msg — final; exactly one per (patrol_session_id, slot_id). Fields: DATA-SCHEMA §3.7
string patrol_session_id
string slot_id
string state
float32 confidence
string reason
string decided_by        # vlm | edge | rule
uint8 attempt            # the attempt that decided, which is also the number of attempts made
string pipeline          # B0 | E1 | E2 | E3
string prompt_version
time captured_at
```

```
# PatrolStatus.msg — latched. Fields: DATA-SCHEMA §3.6
string patrol_session_id
string route_id
string status            # in_progress | completed | stopped | aborted
string current_slot_id   # "" when there is none
uint16 done
uint16 total
string end_reason        # "" | operator_stop | lost_position | internal_error
```

- A ROS `time` becomes JSON epoch seconds with `stamp.to_sec()`. An empty string `""` in a ROS message becomes `null` in JSON.

## 5. Robot Telemetry and Connection Status 🟢 (Phase 4)

- In Stage A there is no network contract for telemetry. The pose is TF `map→base_footprint`, viewed in RViz.
- These contracts are written in full now so that Phase 4 can start without more design work.

### T-1 Connect and handshake

- The robot (`patroller_bridge`) opens `ws://<backend>:8000/ws/robot?robot_id=jetracer-01`.
- Its first message must be `hello`, sent within 5 s. Otherwise the Backend closes the connection with code `4400`.

```json
{ "v": 1, "type": "hello", "id": "…", "ts": 1764757800.000,
  "data": { "robot_id": "jetracer-01", "software_version": "0.3.0", "map_id": "office_v1", "pipeline": "E2" } }
```

| Field | Type | Req | Validation |
|---|---|---|---|
| `robot_id` | string | ✓ | Same as the query parameter; format in DATA-SCHEMA §1.1 |
| `software_version` | string | ✓ | SemVer, e.g. `0.3.0` |
| `map_id` | string | ✓ | The map currently loaded on the robot |
| `pipeline` | enum | ✓ | `B0` \| `E1` \| `E2` \| `E3` |

```json
{ "v": 1, "type": "hello_ack", "id": "…", "ts": 1764757800.020,
  "data": { "server_time": 1764757800.020, "offline_after_s": 3.0 } }
```

- If `|server_time − robot clock| > 0.5 s`, the robot logs a warning about NTP. It never changes its own stamps.
- Only one robot connection is allowed. A new connection with the same `robot_id` replaces the old one, which is closed with `4409`.
- **Close codes:**
  - `4400`: bad handshake
  - `4409`: replaced by a newer connection
  - `4426`: unsupported `v`

### T-2 `pose` (Robot → Backend)

- Sent at a fixed 5 Hz, **even when the robot is standing still**. This makes it the heartbeat as well.
- Taken from TF `map→base_footprint`. `frame_id: "odom"` is used only when no map is loaded, i.e. during a mapping session.
- Fire-and-forget: there's no ack and nothing is buffered while offline, so poses are dropped.

```json
{ "v": 1, "type": "pose", "id": "…", "ts": 1764757800.131,
  "data": { "stamp": 1764757800.125, "frame_id": "map", "x": 3.214, "y": 1.082, "yaw": 1.5708,
            "patrol_session_id": "20261203T103000Z_rows_ab" } }
```

| Field | Type | Req | Validation |
|---|---|---|---|
| `stamp` | time | ✓ | Finite. A pose that isn't newer than the last accepted one is silently dropped. |
| `frame_id` | enum | ✓ | `map` \| `odom` |
| `x`, `y` | float (m) | ✓ | Finite, and `|value| ≤ 1000` |
| `yaw` | float (rad) | ✓ | Within (-π, π] |
| `patrol_session_id` | string \| null | — | If it names an unknown session, the pose is stored with `null` and a warning is logged |

- **The Backend then:**
  1. stores a RobotPose (DATA-SCHEMA §3.2)
  2. updates `Robot.last_seen_at`
  3. converts the pose to the view frame
  4. emits a D-1 `robot_pose`, at most 5 Hz

### Connection status (derived; never sent by the robot)

| State | Rule |
|---|---|
| `online` | At least one message from the robot in the last `offline_after_s` (3 s) |
| `offline` | Otherwise, or as soon as the socket closes |

- On every change between the two, the Backend emits a D-1 `robot_status`.

### T-3 `GET /api/v1/robot/status`

- Poses sent to the Frontend are **always in the view frame**: `layout` for Option A, `map` for Option B.

```json
{ "ok": true, "error": null,
  "data": { "robot_id": "jetracer-01", "online": true, "last_seen_at": 1764757800.131,
            "map_id": "office_v1", "pipeline": "E2",
            "last_pose": { "stamp": 1764757800.125, "frame_id": "layout", "x": 12.41, "y": 6.02, "yaw": 0.12 },
            "active_patrol_session_id": "20261203T103000Z_rows_ab" } }
```

### T-4 `GET /api/v1/robot/poses`

- This is the trail for PRD F3.
- Query parameters:
  - `patrol_session_id` (optional)
  - `since` (epoch, optional)
  - `limit` (1–5000, default 1000)
- Items come oldest first, in the view frame: `{"items": [{"stamp", "frame_id", "x", "y", "yaw"}], "next_cursor": null}`.

## 6. Occupancy Observation Results 🟢 (A-1: Phase 3 · O-1/O-2: Phase 4)

### A-1 `POST /v1/occupancy` (Robot → AI Server)

| Part | Content type | Req | Validation |
|---|---|---|---|
| `image` | `image/jpeg` | ✓ | 640×480, at most 500 KB |
| `meta` | `application/json` | ✓ | Fields below |

| `meta` field | Type | Req | Validation |
|---|---|---|---|
| `patrol_session_id` | string | ✓ | Format in DATA-SCHEMA §1.1 |
| `slot_id` | string | ✓ | Format in DATA-SCHEMA §1.1 |
| `attempt` | int | ✓ | 1–5 |
| `captured_at` | time | ✓ | Finite |
| `pipeline` | enum | ✓ | `B0` \| `E1` \| `E2` \| `E3` |
| `roi` | int[4] \| null | E2, E3 | `[x1, y1, x2, y2]` in the image frame, with `0 ≤ x1 < x2 ≤ 640` and `0 ≤ y1 < y2 ≤ 480` |

```json
{ "patrol_session_id": "20261203T103000Z_rows_ab", "slot_id": "A-03", "attempt": 1,
  "captured_at": 1764757842.400, "pipeline": "E2", "roi": [212, 140, 436, 330] }
```

```json
{ "ok": true, "error": null,
  "data": { "slot_id": "A-03", "attempt": 1, "state": "occupied", "confidence": 0.91,
            "reason": "person_present", "decided_by": "vlm",
            "prompt_version": "occupancy_roi_v1", "model": "<vlm-id>", "latency_ms": 850 } }
```

- **Any answer is a `200`, sure or not.** When the AI Server is unsure, it returns `state: "unknown"` with `reason: "low_confidence"`. HTTP errors are only for bad requests and server faults (§9.1).
- `model` and `latency_ms` are kept only in the Stage A capture metadata, for R&D comparison. They aren't part of an observation.
- **Robot timeout: 4 s, with no HTTP retry.** Trying again is a new `attempt`, and the patrol executor (E1) decides whether to make one.
- **Stage B:** after responding, the AI Server sends O-1.

### O-1 `POST /api/v1/observations` (AI Server → Backend, Stage B)

The body is an OccupancyObservation without the server-only fields (DATA-SCHEMA §3.7):

```json
{ "patrol_session_id": "20261203T103000Z_rows_ab", "slot_id": "A-03", "attempt": 1,
  "state": "occupied", "confidence": 0.91, "reason": "person_present", "decided_by": "vlm",
  "pipeline": "E2", "prompt_version": "occupancy_roi_v1", "captured_at": 1764757842.400 }
```

- Response: `{"ok": true, "error": null, "data": {"applied": true, "observation_id": 1532}}`. `applied` is `false` when the stored row wins under the upsert rule (§6.1).
- **Validation:** field rules and the allowed `state` / `reason` / `decided_by` combinations are in DATA-SCHEMA §5. An unknown `patrol_session_id` or `slot_id` gives `404 NOT_FOUND`.
- **Timeout and retries:** 3 s timeout and 3 retries, with backoff of 1, 2 and 4 s. After that the AI Server drops the result and logs it, and `patrol_finished` reconciles (§6.2).

### O-2 `observation` (Robot → Backend, WS, Stage B)

- The `data` has the same shape as O-1.
- **It is sent only when `decided_by` is `rule` or `edge`.** VLM results already arrive through O-1.
- The Backend sends no reply unless the message is invalid, in which case it sends `error`.

### 6.1 Upsert rule (Backend)

There is only one observation per `(patrol_session_id, slot_id)`. An incoming observation **replaces** the stored one if:

1. nothing is stored yet, or
2. `incoming.attempt > stored.attempt`, or
3. the attempt is the same, `stored.decided_by = rule` and `incoming.decided_by ≠ rule`.

Otherwise it is ignored and the response says `applied: false`. Every applied change emits a D-1 `slot_status`.

- **Example:** the robot timed out (`ai_unavailable`, `rule`) on attempt 2, and the VLM's answer for attempt 2 arrives later. The VLM answer wins.

### 6.2 Reconciliation at the end of a patrol

- `patrol_finished` (P-3) carries the robot's final observation for every slot in the session.
- The Backend applies each one with the same rule as §6.1.
- Together, the live path (O-1/O-2) and this reconciliation guarantee PRD §5: a `completed` patrol has exactly one observation per slot.

### O-3 `GET /api/v1/observations` 🟡

- Query parameters:
  - `slot_id`
  - `patrol_session_id`
  - `limit`
  - `before` (cursor)
- Results come newest first. They serve PRD F8: history by workspace and by patrol.

## 7. Patrol Commands and Mission Status 🟡 (Phases 4–5)

### P-1 REST (Frontend → Backend)

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| `POST` | `/api/v1/patrols` | `{"route_id": "rows_ab"}` | `201`, `{patrol_session_id, status: "in_progress"}`, sent after the robot acks | `409 PATROL_ALREADY_RUNNING`, `422 UNKNOWN_ROUTE` / `WAYPOINT_MISSING` / `MAP_MISMATCH`, `503 ROBOT_OFFLINE`, `504 ROBOT_TIMEOUT` |
| `POST` | `/api/v1/patrols/{id}/stop` | — | `202` | `404 NOT_FOUND`, `409 PATROL_NOT_RUNNING`, `503 ROBOT_OFFLINE` |

### P-2 Commands (Backend → Robot) and ack

```json
{ "v": 1, "type": "start_patrol", "id": "c1d2…", "ts": 1764757799.900,
  "data": { "patrol_session_id": "20261203T103000Z_rows_ab", "route_id": "rows_ab",
            "slot_ids": ["A-01", "A-02", "A-03", "A-04"] } }
```

```json
{ "v": 1, "type": "command_ack", "id": "…", "ts": 1764757800.050,
  "data": { "ref": "c1d2…", "accepted": true, "error_code": null, "message": null } }
```

- `stop_patrol` data: `{"patrol_session_id": "…"}`.
- The robot must ack within 5 s. The `error_code` values are the same as in `StartPatrol.srv`.
- **Commands are never retried automatically**, so a patrol can't be started twice by accident. The operator retries instead.

### P-3 Mission status (Robot → Backend)

- **`patrol_progress`:** its `data` holds the `PatrolStatus.msg` fields. It is sent on every change.
- **`patrol_finished`:** `{patrol_session_id, status, end_reason, ended_at, observations: [Observation, …]}`.
  - It is the **only** message the bridge buffers across a disconnect. It sits in a queue until the Backend receives it.
- **Status lifecycle:** `in_progress` → `completed` | `stopped` | `aborted`. These three are terminal: a session never changes status again.

### P-4 History

- `GET /api/v1/patrols`: newest first, with the count of each state.
- `GET /api/v1/patrols/{id}`: one session, with its observations.

## 8. Office Layout, Workspace Slots and Dashboard 🟡 (Phase 5)

### L-1 Slots and routes

| Method | Path | Notes |
|---|---|---|
| `GET`, `POST` | `/api/v1/slots` | Create with `{slot_id, label?, layout_geom?}` |
| `PATCH`, `DELETE` | `/api/v1/slots/{slot_id}` | `DELETE` deactivates the slot (`active = false`) so its history is kept |
| `GET`, `POST` | `/api/v1/routes` | `{route_id, name, slot_ids[]}` |
| `PUT`, `DELETE` | `/api/v1/routes/{route_id}` | |

- Every slot must have a waypoint on the robot with the same `slot_id`. The Backend can't check this until a patrol starts, when a missing one gives `WAYPOINT_MISSING`.

### L-2 View background (depends on the web view decision, PRD §7)

- **Option A:** `GET` and `PUT /api/v1/layout` return or replace the OfficeLayout.
- **Option B:** `GET /api/v1/map-snapshot` returns the MapSnapshot. It is uploaded once per `map_id` and **never streamed**.

### D-1 `/ws/dashboard` (Backend → Frontend)

| `type` | When | `data` |
|---|---|---|
| `snapshot` | First message after connecting | `{robot_status, slots: [{slot_id, label, latest: Observation \| null}], active_patrol: PatrolStatus \| null}` |
| `robot_status` | On a change between online and offline | `{online, last_seen_at}` |
| `robot_pose` | At most 5 Hz | `{stamp, frame_id: "layout" \| "map", x, y, yaw}`, in the view frame |
| `patrol_progress` | On every change | The `PatrolStatus` fields |
| `slot_status` | When an observation is applied | `{slot_id, state, reason, captured_at, patrol_session_id}` |

- The Frontend doesn't send on this socket; it's read-only. Commands go over REST (P-1).
- When `latest: null`, the slot shows **No data** (PRD F7).

## 9. Error Handling

### 9.1 Error codes

| Code | HTTP | WS | Meaning |
|---|---|---|---|
| `VALIDATION_ERROR` | 422 | `error` | The payload breaks a rule in this file or in DATA-SCHEMA |
| `PAYLOAD_TOO_LARGE` | 413 | — | The image is over 500 KB |
| `NOT_FOUND` | 404 | — | Unknown ID |
| `UNKNOWN_ROUTE` | 422 | ack | The `route_id` isn't known |
| `WAYPOINT_MISSING` | 422 | ack | A slot on the route has no waypoint on the robot (`details.slot_ids`) |
| `MAP_MISMATCH` | 422 | ack | The `map_id` in `waypoints.yaml` isn't the map that's loaded |
| `PATROL_ALREADY_RUNNING` | 409 | ack | Only one patrol can run at a time (PRD F4) |
| `PATROL_NOT_RUNNING` | 409 | ack | Stop was requested for a session that has already ended |
| `ROBOT_OFFLINE` | 503 | — | No robot is connected |
| `ROBOT_TIMEOUT` | 504 | — | The robot didn't ack within 5 s |
| `MODEL_UNAVAILABLE` | 503 | — | The AI Server can't run the VLM |
| `INFERENCE_TIMEOUT` | 504 | — | The VLM didn't answer in time on the AI Server |
| `UNSUPPORTED_VERSION` | 400 | close `4426` | Unknown `v` or path version |
| `INTERNAL_ERROR` | 500 | `error` | An unexpected fault. The details are logged but not exposed. |

### 9.2 Timeouts and retries

| Link | Timeout | Retry | When it gives up |
|---|---|---|---|
| Robot → AI Server (A-1) | 4 s | None. A new attempt is E1's job. | Final `unknown` with reason `ai_unavailable`, or the edge result in E3 |
| AI Server → Backend (O-1) | 3 s | 3 times, with backoff of 1, 2 and 4 s | Drop and log; `patrol_finished` reconciles |
| Robot ↔ Backend WS | 5 s to connect | Reconnects forever, with backoff of 1, 2, 4 … 30 s | Poses are dropped and `patrol_finished` is queued |
| Backend → Robot command (P-2) | 5 s for the ack | None | REST `504 ROBOT_TIMEOUT` |
| Frontend ↔ Backend WS | — | Reconnects with backoff of 1 … 10 s | On reconnect it receives `snapshot` again |
| Frontend → Backend REST | 10 s | None for `POST`; a `GET` may retry once | Show the error |

### 9.3 Connection loss

- **Robot:** navigation and safety never depend on any of these links (ARCHITECTURE D3, D4).
  - What should happen to a patrol while the Backend is unreachable is PRD open question #4.
  - **Until that's decided, the robot keeps patrolling**, and the Backend catches up through `patrol_finished`.
- **Backend:** after 3 s with no messages, the robot is marked `offline`. An `in_progress` session stays `in_progress` until `patrol_finished` arrives (also PRD Q4).
- **Duplicates:** after a reconnect, the same WS message may arrive twice.
  - Receivers de-duplicate on `id`, keeping the last 1000 IDs.
  - Observations are idempotent anyway, because of the upsert rule (§6.1).

## 10. Changing a Contract

- Update this file, `DATA-SCHEMA.md` and the code in the same PR.
- Breaking changes (renaming, removing, or changing a type or unit) need a new version: `/v2`, `"v": 2`. See DATA-SCHEMA §6.
