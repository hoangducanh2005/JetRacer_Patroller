# JetRacer Patroller — Product Requirements Document (MVP)

> **Status:** Draft v0.3 · 2026-12-03 · None of this is built yet. This document sets out what the MVP must do.

**Scope at a glance**

- **One** robot, **one** office floor.
- **Current priority, Milestone 1 (robot validation, no web):** prove that the robot can **map** the office, **patrol on its own** and **detect occupancy**. Results must be tied to the right workspaces, and the team reviews them locally.
- **Milestone 2 (web dashboard):** show the results in a web dashboard. The **web view isn't decided yet**: a custom office view or a semantic map. This is an R&D decision made after Milestone 1 (see §7).
- **Scope rule:** a feature not listed in §2 is not part of the MVP. To change scope, update this document first.

**Key terms**

| Term | Meaning | Example |
|---|---|---|
| Robot map | The map the robot builds and uses to find its way | — |
| Semantic map | The robot map with each workspace's state placed on it. The robot builds it in Milestone 1. | Desk `A-03` marked Occupied on the robot map |
| Web view | The main dashboard screen. It will be either a **custom office view** or the **semantic map**, to be decided (§7). | — |
| Custom office view | A top-down, to-scale, floor-plan-style drawing of the real office | Row A drawn as six desks, `A-01` to `A-06` |
| Workspace | A desk the robot checks | `A-03` (Row A, desk 3) |
| Patrol route | A named list of workspaces in the order the robot visits them | "Rows A–B": `A-01 → … → A-06 → B-01 → … → B-06` |
| Patrol | One run of a route by the robot | Patrol #12, started 2026-12-03 10:30 |
| Observation | One occupancy result for one workspace, with the time it was observed | `A-03` · Occupied · 10:42 |

---

## 1. Problem Statement

**Problem**

- In shared and hot-desk offices, it's hard to see which desks are in use at any given moment.
- Checking desks on foot by hand is slow, gets skipped, and doesn't leave a record.
- Installing a sensor at every desk is expensive to set up and maintain, and the sensors have to be moved whenever the layout changes.

**Solution**

- A single mobile robot patrols the office floor and checks each workspace.
- It shows each workspace's status (Occupied, Vacant or Unknown) on an office map in a web dashboard.

**Target users**

| User | Goal | Main tasks |
|---|---|---|
| **Facility / office manager** (primary) | Know which workspaces are in use, now and in past patrols | View the web view and the observation history |
| **Robot operator** (facility staff or the R&D team) | Set up the robot and run patrols reliably | Create the robot map, define workspaces and routes, start and stop patrols |
| **Office employees** (affected, not users) | Work safely alongside the robot without being personally monitored | None. The robot must avoid them and must not identify them. |

---

## 2. Core Features (MVP)

| ID | Feature | Milestone |
|---|---|---|
| F1 | Single-floor office mapping (robot map) | **M1** |
| F2 | Web view (custom office view or semantic map) | M2 |
| F3 | Robot position tracking | M2 (the team checks it locally in M1) |
| F4 | Patrol management | **M1** with robot-side tools → M2 in the dashboard |
| F5 | Autonomous patrol and obstacle avoidance | **M1** |
| F6 | Workspace occupancy detection | **M1** |
| F7 | Map status update | **M1** on the robot's semantic map → M2 in the web view |
| F8 | Observation history | **M1** recorded → M2 browsable on the web |

- **M1** works on the robot, and the development team reviews it locally.
- **M2** works in the web dashboard for managers and operators.

### F1 — Single-floor office mapping (robot map)

- The operator creates the robot map by driving the robot by hand through every aisle once.
- The robot uses this map to find its way.
- Whether the map appears on the web depends on the web view decision (F2, §7).
- When the office layout changes significantly, the operator makes a new robot map.

### F2 — Web view (M2, type to be decided)

- The web view is the main dashboard screen. It will be either a **custom office view** or the **semantic map** (see §7).
- **Both options must:**
  - show every workspace as a desk labelled with its name, e.g. `A-03`
  - place every workspace and the robot where they really are in the office
  - be readable without training, so a manager can spot desk `A-03` at a glance

### F3 — Robot position tracking

- The robot appears in the web view as an icon at its current position, pointing the way it faces.
- The path it has taken since the current patrol started is drawn as a trail.
- The position updates in near real time (target: no more than 2 s behind the robot).
- The dashboard shows whether the robot is **Online** or **Offline**. When it is Offline, it shows the robot's last known position and when that was.
- In M1, the team checks the robot's position with local tools instead of the dashboard.

### F4 — Patrol management

- **Workspaces:** the operator defines each workspace with a unique name, e.g. `A-03`, at its real location.
- **Routes:** the operator creates, edits and deletes named routes by picking workspaces in the order they should be visited.
- **Start and Stop:** the operator picks a route and starts a patrol. A running patrol can be stopped at any time.
- Only one patrol can run at a time.
- **Progress** shown while a patrol runs:
  - patrol status
  - the current workspace
  - how many workspaces are done, e.g. "4 of 12 done"
- **Patrol status** is one of:
  - `In progress`
  - `Completed`
  - `Stopped`: the operator stopped it.
  - `Aborted`: the robot could not continue. The reason is shown.
- **In M1,** the team does all of this with robot-side tools. **In M2,** the operator does it in the dashboard.

### F5 — Autonomous patrol and obstacle avoidance

- The robot visits the route's workspaces in order without anyone controlling it.
- It goes around fixed obstacles, such as a chair or box in the aisle, and around people.
- It never touches people or furniture.
- If a person steps into its path, the robot stops and waits or goes around them.
- If it cannot reach a workspace, it skips it, records **Unknown** and moves on to the next one.

### F6 — Workspace occupancy detection

At each workspace, the robot picks exactly one of three states:

| State | Meaning | Example |
|---|---|---|
| **Occupied** | A person is at the workspace when it's observed | Someone is sitting at `A-03` |
| **Vacant** | No person is at the workspace | Empty chair at `B-05` |
| **Unknown** | The robot can't decide reliably | The view is blocked by a passer-by, the area is too dark, or the robot couldn't reach the desk |

- The state depends only on **whether a person is present**. The robot never identifies **who** is there.
- When the robot isn't sure, it records **Unknown** and never guesses Occupied or Vacant.

### F7 — Map status update

- Each observation is attached to its own workspace location. A result for `A-03` is never shown on `A-04`.
- **M1:** the robot's semantic map shows the latest state of each workspace, and the team reviews it locally.
- **M2:** the web view shows each workspace's latest state and when it was observed, e.g. `A-03 · Occupied · 10:42`.
- Results appear while the patrol is running, as each workspace is observed, rather than all at the end.
- A workspace that has never been observed shows **No data**. This is different from **Unknown**, which means the robot looked but couldn't decide.
- Each state has its own colour and a text label, e.g. Occupied in red, Vacant in green, Unknown in grey and No data as an outline.

### F8 — Observation history

- Every observation is saved with its workspace, state, observation time and patrol.

  | Patrol | Workspace | State | Observed at |
  |---|---|---|---|
  | #12 | A-03 | Occupied | 2026-12-03 10:42 |

- **M2, by patrol:**
  - A list of patrols with:
    - start time
    - route
    - status
    - counts of each state, e.g. "7 Occupied · 4 Vacant · 1 Unknown"
  - Opening a patrol shows the result for each of its workspaces.
- **M2, by workspace:** the past observations of one workspace, newest first.
- History is a plain list of records. It has no charts, trends or utilisation percentages (see §3).

---

## 3. Out of Scope

These are **not** part of the MVP. Don't design or build them.

- Navigating more than one floor
- Facial recognition or identifying employees
- Monitoring employee productivity
- Coordinating more than one robot
- Automatic charging (the operator charges the robot by hand)
- Delivery or transport tasks
- Advanced workspace analytics, e.g. utilisation rates, heatmaps, trends or forecasts

**Also excluded, because §2 doesn't list them:**

- Scheduled or recurring patrols. The operator starts every patrol by hand.
- Notifications outside the dashboard, such as email or chat alerts
- User accounts, login and permissions

---

## 4. Main User Flow

Steps 1–2 are one-time setup. Steps 3–5 happen on every patrol. In **M1**, the team runs this flow with robot-side tools and reviews the results locally. In **M2**, the operator and the manager run it in the dashboard.

| # | Step | Who | Action | What the user sees |
|---|---|---|---|---|
| 1 | Create the robot map | Operator | Drives the robot through the floor and saves the map | "Robot map: Saved" (F1) |
| 2 | Define workspaces and routes | Operator | Defines the workspaces at their real locations, then builds a route | Workspaces showing **No data**, and the saved route (F4) |
| 3 | Start a patrol | Operator | Picks a route and presses **Start** | Status `In progress`, with the robot moving live (F3, F4) |
| 4 | Observe workspaces | Robot | Visits each workspace in order and picks its state | Progress such as "4 of 12 done" (F5, F6) |
| 5 | Update and display results | System → Manager | Results are attached to their workspaces and saved | Workspaces update as results come in, the patrol ends `Completed`, and the results appear in history (F7, F8) |

---

## 5. Expected Behavior

| Situation | Expected behavior |
|---|---|
| A person walks in front of the robot | The robot stops, waits or goes around, then carries on. It never touches them. |
| An aisle is fully blocked | The robot tries another way. If none exists, it marks the workspaces it can't reach **Unknown** and carries on. |
| A workspace can't be seen clearly | It is recorded as **Unknown**. |
| The operator presses **Stop** | The robot stops moving straight away and the patrol ends as `Stopped`. Results already observed are kept. |
| The robot loses track of where it is | The robot stops, and the patrol ends as `Aborted` with the reason "Robot lost its position". |
| The dashboard loses its connection to the robot (M2) | The robot shows as **Offline** with its last known position and time. Avoiding obstacles never depends on the connection. What happens to the patrol is an open question (see §8). |
| Furniture is moved slightly | The robot avoids it like any other obstacle. |
| Desks are rearranged | The operator updates the workspaces. After a major change, the operator also makes a new robot map (F1). |
| A patrol is `Completed` | Every workspace on the route has exactly **one** observation for that patrol. |

---

## 6. MVP Acceptance Criteria

**Milestone 1 — Robot validation (current priority)**

- [ ] The robot map covers every aisle of the test floor.
- [ ] The robot patrols every workspace on a test route with no collisions and nobody stepping in, 3 runs in a row (proposed).
- [ ] Every `Completed` patrol has exactly one observation per workspace on its route.
- [ ] Every observation is attached to the right workspace on the robot's semantic map.
- [ ] Occupancy accuracy is measured against a manual check and meets the agreed target (to be set, see §8).
- [ ] Nothing in the product identifies or names a person.

**Milestone 2 — Web dashboard**

- [ ] The web view type has been decided (§7).
- [ ] An operator can complete the whole user flow (steps 1–5) using only the robot and the dashboard, with no help from a developer and no file editing.
- [ ] When the robot stands at desk `A-01`, the web view shows it at `A-01`.
- [ ] The web view shows the robot's live position and heading no more than 2 s behind the robot (proposed target).
- [ ] Every observation appears on the right workspace in the web view and in the history, with its observation time.

---

## 7. Web View Decision (R&D, after Milestone 1)

The web view will be one of these two options. Decide using real maps and results from Milestone 1.

| | **Option A — Custom office view** | **Option B — Semantic map** |
|---|---|---|
| What the user sees | A simplified floor-plan drawing of the office, with desks, rows and walls | The robot's map, with each workspace's state placed on it |
| Readability for managers | High, because it looks like the real office | Lower, because the map is drawn from robot scans |
| Setup effort | The office layout has to be drawn and lined up with the real office | None beyond creating the robot map |
| When the layout changes | The drawing must be updated | A new robot map is enough |

**Decision criteria:**

- Can a manager find desk `A-03` and read its state without training?
- How much setup does the operator have to do?
- Does each workspace appear in the right place?

---

## 8. Open Questions

| # | Question | Current assumption |
|---|---|---|
| 1 | Which web view: Option A or Option B (§7)? | Decided after Milestone 1 |
| 2 | Option A only: is the office layout drawn in the dashboard, or imported from an existing floor plan such as an image? | To be decided |
| 3 | What occupancy accuracy is needed, compared with a manual check? | To be decided before Milestone 1 ends |
| 4 | If the robot loses its connection during a patrol, should it keep going and upload results later, or pause until the connection is back? | To be decided |
| 5 | A desk has someone's belongings (laptop, bag) but no person. Is it Occupied or Vacant? | **Vacant**. Only a person being present counts. |
| 6 | How long is observation history kept? | To be decided |
| 7 | When a patrol ends, should the robot go back to its start point or stay at the last workspace? | To be decided |
