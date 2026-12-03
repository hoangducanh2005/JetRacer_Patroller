# JetRacer Patroller

An autonomous office patrol robot that maps its environment, navigates between rows of desks, determines whether each workspace is in use with a Vision-Language Model (VLM), and publishes the results to a live semantic map on a web dashboard.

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
| **Web Dashboard** | Display robot pose, trajectory, workspace states, and patrol history in near real time. |
| **Motion Smoothing** | Produce stable, smooth velocity commands for consistent motion and image capture. |

## System Architecture

```mermaid
flowchart LR
    subgraph EDGE["Robot — Jetson Nano (Edge)"]
        SENS["Sensors<br/>LiDAR · RGB Camera · Odometry"]
        ROS["ROS Nodes<br/>SLAM · Localization · Path Planning · Control"]
        SENS --> ROS
    end

    subgraph SRV["Server (Local Network)"]
        API["Backend<br/>FastAPI · REST · WebSocket"]
        DB[("SQLite")]
        VLM["VLM Inference"]
        API <--> DB
        API <--> VLM
    end

    UI["Web Dashboard<br/>React · TypeScript"]

    ROS -- "pose, telemetry, images" --> API
    API -- "live updates" --> UI
```

| Layer | Responsibilities |
|---|---|
| **Edge (robot)** | Sensor acquisition, LiDAR SLAM, localization, path planning, obstacle avoidance, motion control. |
| **Server** | Telemetry ingestion, persistence, VLM inference, occupancy and semantic-map updates, REST/WebSocket APIs. |
| **Client** | Browser dashboard for map, robot pose, trajectory, workspace states, and patrol history. |

Offloading VLM inference keeps the Jetson Nano's limited compute and memory available for time-critical autonomy tasks.

## Tech Stack

| Area | Technologies |
|---|---|
| **Hardware** | Waveshare JetRacer ROS AI Kit, NVIDIA Jetson Nano 4GB, LiDAR, RGB camera |
| **Robotics** | ROS, LiDAR SLAM, localization, path planning |
| **AI** | Computer vision, Vision-Language Model |
| **Backend** | Python, FastAPI, REST API, WebSocket, SQLite |
| **Frontend** | React, TypeScript |
| **Architecture** | Hybrid edge–server |

## Development Roadmap

| Phase | Milestone | Status |
|:---:|---|---|
| 1 | Robot Telemetry & Web Server | 🚧 In progress |
| 2 | LiDAR SLAM & Map Visualization | Planned |
| 3 | Autonomous Patrol & Navigation | Planned |
| 4 | Computer Vision & VLM Integration | Planned |
| 5 | Semantic Mapping & Occupancy Monitoring | Planned |
| 6 | Motion Smoothing & System Evaluation | Planned |

## Current Focus — Phase 1

Phase 1 sets up the telemetry pipeline that later phases build on.

**Goal:** Stream the robot's position and heading from ROS to a server over the local network, store the pose history, and visualize the robot's current pose and trajectory on a web dashboard in near real time.

**Scope:**

- Read the robot's pose (`x`, `y`, heading) from ROS, using **wheel odometry** as the initial position source.
- Send pose data from the robot to the server over the local network.
- Persist pose history on the server.
- Render the robot's live position, orientation, and trajectory on the web dashboard.

Odometry accumulates drift over time, so it is only a starting point. It will be replaced with or complemented by map-based localization once LiDAR SLAM is introduced in Phase 2.

## Project Status

The repository is in its initial stage and contains no source code yet. Installation and usage instructions will be added as components are implemented.
