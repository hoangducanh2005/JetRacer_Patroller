# JetRacer Patroller

An autonomous office patrol robot that maps its environment, navigates between rows of desks, determines whether each workspace is in use with a Vision-Language Model (VLM), and publishes the results to an office map on a web dashboard.

**Docs:** [`docs/PRD.md`](docs/PRD.md) sets the MVP scope · [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) has the technical design · [`docs/API-CONTRACTS.md`](docs/API-CONTRACTS.md) has the interfaces · [`docs/DATA-SCHEMA.md`](docs/DATA-SCHEMA.md) has the data model · [`docs/DEVELOPMENT-PLAN.md`](docs/DEVELOPMENT-PLAN.md) has the 7-week schedule · [`docs/TUTORIAL.md`](docs/TUTORIAL.md) has step-by-step guides for running the robot · [`CLAUDE.md`](CLAUDE.md) has the conventions for contributors and AI assistants.

> **Status:** Early development — Phase 1. The features, architecture, and tech stack described below are the **planned scope** of the project, not completed functionality.

---

## Overview

Monitoring desk utilization in shared offices is usually manual or relies on fixed sensors installed at each seat. JetRacer Patroller explores a mobile alternative: a single small robot that periodically patrols the office, observes each workstation with its onboard camera, and reports occupancy on a shared digital floor map.

The system follows a **hybrid edge–server** design. Real-time autonomy (sensing, SLAM, localization, planning, control) runs on the robot, while compute-heavy VLM inference, data storage, and the dashboard are hosted on an external server on the local network.

## Objectives

- Build a 2D map of the office and localize the robot within it.
- Patrol a set of designated workspace locations autonomously while avoiding obstacles.
- Classify each workspace as **Occupied**, **Vacant**, or **Unknown** using a VLM.
- Anchor every observation to its corresponding location on the map (semantic mapping).
- Provide a web dashboard for monitoring the robot, its trajectory, workspace states, and patrol history.
- Ensure stable, smooth robot motion during patrols.

## Planned Features

| Feature | Description |
|---|---|
| **Mapping & Localization** | Build a 2D occupancy map of the office with LiDAR SLAM and estimate the robot's pose within it. |
| **Autonomous Patrol** | Navigate through a sequence of designated workspace waypoints with obstacle avoidance. |
| **Workspace Occupancy Detection** | Infer the state of each workspace — Occupied, Vacant, or Unknown — from camera images using a VLM. |
| **Semantic Mapping** | Associate each observation with its workspace on the map. |
| **Web Dashboard** | Display robot pose, trajectory, workspace states, and patrol history in near real time. The view type (custom office view or semantic map) is an R&D decision made after local validation. |
| **Motion Smoothing** | Produce stable, smooth velocity commands for consistent motion and image capture. |

## System Architecture

```mermaid
flowchart LR
    subgraph EDGE["Robot — Jetson Nano (Edge)"]
        SENS["Sensors<br/>LiDAR · RGB Camera · Odometry"]
        ROS["ROS Nodes<br/>SLAM · Localization · Path Planning · Control · Patrol"]
        SENS --> ROS
    end

    VLM["AI Server (Local Network)<br/>CV · VLM Inference"]

    subgraph SRV["Server (Local Network)"]
        API["Backend<br/>FastAPI · REST · WebSocket"]
        DB[("PostgreSQL")]
        API <--> DB
    end

    UI["Web Dashboard<br/>React · TypeScript · Vite"]

    ROS -- "image + slot ID" --> VLM
    VLM -- "occupancy state" --> ROS
    VLM -. "results (Stage B)" .-> API
    ROS -- "pose, robot-decided observations" --> API
    API -- "live updates" --> UI
```

| Layer | Responsibilities |
|---|---|
| **Edge (robot)** | Sensor acquisition, LiDAR SLAM, localization, path planning, obstacle avoidance, motion control, patrol execution, image capture, local semantic map. |
| **AI Server** | Image analysis and the workspace occupancy decision (VLM inference). |
| **Server** | Robot communication, telemetry ingestion, workspace management, persistence, REST/WebSocket APIs. |
| **Client** | Browser dashboard: robot tracking, workspace status, patrol management, and history. |

Offloading VLM inference keeps the Jetson Nano's limited compute and memory available for time-critical autonomy tasks.

## Tech Stack

| Area | Technologies |
|---|---|
| **Hardware** | Waveshare JetRacer ROS AI Kit, NVIDIA Jetson Nano 4GB, LiDAR, RGB camera |
| **Robotics** | ROS 1, Python, C++, LiDAR SLAM (gmapping), AMCL, move_base |
| **AI** | Computer vision, Vision-Language Model (offboard inference) |
| **Backend** | Python, FastAPI, REST API, WebSocket |
| **Database** | PostgreSQL |
| **Frontend** | React, TypeScript, Vite |
| **Architecture** | Hybrid edge–server |

## Development Roadmap

| Phase | Milestone | Status |
|:---:|---|---|
| | **Stage A — Local validation (robot + AI server, no web)** | |
| 1 | LiDAR SLAM Mapping & Localization | 🚧 In progress |
| 2 | Autonomous Patrol & Navigation | Planned |
| 3 | VLM Occupancy Detection & Local Semantic Map | Planned |
| | **Stage B — Server & web** | |
| 4 | Backend, Telemetry & Storage | Planned |
| 5 | Web Dashboard (custom office view or semantic map) | Planned |
| 6 | Motion Smoothing & System Evaluation | Planned |

## Current Focus — Stage A: Local Validation

Before building any web interface, prove on the real robot that the core capabilities work.

**Goal:** the robot maps the office, patrols workspace waypoints on its own, and decides whether each workspace is occupied. The results are reviewed locally as a semantic map in RViz.

**Scope:**

- **Phase 1:** build and save a 2D map with LiDAR SLAM, then localize on it with AMCL.
- **Phase 2:** teach one observation waypoint per workspace, and run patrol routes with obstacle avoidance.
- **Phase 3:** capture an image at each waypoint, classify it on the AI server (VLM), and attach the result to its workspace on the local semantic map.

The web dashboard comes in Stage B. Its view type, a custom office view or a semantic map, will be chosen using the results of Stage A. See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) §11 for each phase's exit criteria.

## Project Status

The repository is in its initial stage and contains no source code yet. Installation and usage instructions will be added as components are implemented.
