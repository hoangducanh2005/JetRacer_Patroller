# Tutorial

Step-by-step guides for running the robot. Each section does one job and can be followed on its own.

Replace `<robot-ip>` and `<user>` with the robot's address and SSH user. Ask the team for them: they aren't written down here.

| # | Guide |
|---|---|
| 1 | [Open RViz and watch the robot map](#1-open-rviz-and-watch-the-robot-map) |
| 2 | [Open a saved map and find the robot on it](#2-open-a-saved-map-and-find-the-robot-on-it) |




see coordinate : 

bash : rosrun tf tf_echo map base_footprint


## 1. Open RViz and watch the robot map

**Result:** RViz on your PC shows the map growing while the robot drives.

You need two terminals: one on the robot, which runs the mapping, and one on your PC, which runs RViz.

### Before you start

- The robot is on and on the office Wi-Fi. `ping <robot-ip>` gets replies.
- The gamepad receiver is plugged into the Jetson.
- Nobody else is running ROS on the robot. A second `roslaunch` replaces nodes with the same name and breaks the first session.
- Your PC has the `ros_noetic` conda env. This is a one-time setup: see [`CLAUDE.md`](../CLAUDE.md) → Commands.
- Your repo is up to date: `git switch main && git pull`.

### Step 1: start mapping (on the robot)

Put the robot at its start point first, because the map's origin is where the robot stands when mapping starts.

```bash
ssh <user>@<robot-ip>
nohup roslaunch patroller_bringup mapping.launch > ~/mapping.log 2>&1 &
tail -f ~/mapping.log
```

- Wait about 15 s, until the log repeats `Registering Scans:Done`.
- `Ctrl-C` only closes the log view. Mapping keeps running, even if Wi-Fi drops.

### Step 2: open RViz (on your PC)

Run these from the repo root, in a new terminal:

```bash
source robot/patroller_bringup/scripts/ros_dev_pc.sh <robot-ip>
rviz -d robot/patroller_bringup/rviz/amcl_check.rviz
```

- Use `source` for the first command. It must print `OK: reached the ROS master on the robot.`
- If a "ROS Noetic goes end-of-life" window appears, click **OK**.

### Step 3: watch the map

| In RViz | Meaning |
|---|---|
| Light grey area | Free floor the robot has seen |
| Black lines | Walls, desk legs, chairs |
| Dark background | Not seen yet |
| Red dots | What the LiDAR sees right now (`/scan`) |
| Small coloured axes, `base_footprint` | The robot |

- Drive with the gamepad. The controls are in the [`patroller_bringup` README](../robot/patroller_bringup/README.md#make-a-map).
- **Good map:** each wall is one straight line, and the red dots lie on the black lines.
- **Bad map:** walls are doubled or bent. Drive slowly back through an area that looks right.
- **Move the view:** scroll to zoom, drag with the middle button to pan.
- **Follow the robot:** in the **Views** panel, set **Target Frame** to `base_footprint`.
- `AMCL particles` and `AMCL pose` stay empty. They are only used for localization, not for mapping.
- **Expect a delay over Wi-Fi.** The robot publishes `/map` about every 3 s, but each message is about 4 MB. On 2026-12-15 the PC received one only every 10 s or more. The map on the robot isn't affected.

### Step 4: save the map and stop (on the robot)

Save **before** you stop, or the map is lost:

```bash
ls ~/patroller_data/maps/                                          # names already used
rosrun map_server map_saver -f ~/patroller_data/maps/<map_id>      # e.g. office_v3
pkill -INT -f "roslaunch patroller_bringup"
```

- Pick a new `<map_id>`. `map_saver` overwrites an existing map without asking.

### If something goes wrong

| Problem | Fix |
|---|---|
| `WARN: no ROS master at ...` | Mapping isn't running yet. Check `~/mapping.log` on the robot, then run the `source` command again. |
| `rviz: command not found` | `ros_dev_pc.sh` was run instead of sourced, or this is a new terminal. Run the `source` command again. |
| RViz opens but there is no map | Wait 30 s. If it's still empty, run `rostopic hz /map` **on the robot**; it should show about 0.3 Hz. |
| The map stops changing | Run `rostopic hz /scan` **on the robot**; it should show about 8 Hz. If nothing arrives, the LiDAR has hung (`CHANGELOG.md`, issue 9). Save the map, then restart from step 1. |
| `Permission denied` from `ssh` | Check the user name and the password with the team. The robot's host name isn't the user name. |
| `ping` gets no reply | Check that the robot is on and on Wi-Fi. Fallback: a direct LAN cable (`CLAUDE.md` → Commands). |

## 2. Open a saved map and find the robot on it

**Result:** RViz shows the saved map `office_v1` with the robot's live position on it, and you can read that position as numbers.

- The taped mark on the office floor is called **`Start`**. On `office_v1` it is at x = -0.01 m, y = -0.07 m, heading 75°.
  - That is almost exactly the map origin, in the aisle between the two leftmost desk rows, with the robot facing up the aisle.
- AMCL works out the position by matching the LiDAR scan to the map.
- `localization.launch` is installed on the robot, but it isn't on `main` yet (branch `feat/robot-amcl-start-pose`). Deploying `main` with `rsync --delete` would remove it from the robot.

### Step 1: put the robot on the mark

1. Put the robot on the tape, facing the marked arrow.
2. Switch it on, and don't touch it until its screen shows the IP. Moving it while it boots can make the IMU report a false rotation (`patroller_bringup` README on that branch).

### Step 2: load the map (on the robot)

```bash
ssh <user>@<robot-ip>
pkill -INT -f "roslaunch patroller_bringup"; sleep 10   # stop mapping first
nohup roslaunch patroller_bringup localization.launch > ~/localization.log 2>&1 &
```

- Mapping and localization can't run together, because both publish `/map`. If the mapping session has a map you want, save it first ([guide 1, step 4](#step-4-save-the-map-and-stop-on-the-robot)).
- It loads `office_v1` and starts AMCL at `Start`. Another map needs its own `Start` values.

### Step 3: open RViz (on your PC)

From the repo root:

```bash
source robot/patroller_bringup/scripts/ros_dev_pc.sh <robot-ip>
rviz -d robot/patroller_bringup/rviz/amcl_check.rviz
```

| In RViz | Meaning |
|---|---|
| Blue arrow (`AMCL pose`) | Where the robot is and which way it faces |
| Green arrows (`AMCL particles`) | AMCL's guesses. A tight cluster means it is sure. |
| Red dots (`/scan`) | The live LiDAR scan. They must lie on the black walls. |

- The map can take 10 s or more to appear over Wi-Fi.
- If the red dots don't lie on the walls, the position is wrong. Click **2D Pose Estimate**, press on the robot's real position, and drag the way it faces.

### Step 4: read the position as numbers (on the robot)

```bash
rosrun tf tf_echo map base_footprint
```

```text
- Translation: [-0.010, -0.070, 0.000]        <- x, y in meters
            in RPY (degree) [0.000, 0.000, 75.000]   <- the last number is the heading
```

- To find any other mark on the floor, drive the robot onto it, wait a few seconds, and read `x`, `y` and the heading.
- Cell in the grid map (0.05 m per cell, origin -50, -50):
  - `column = floor((x + 50) / 0.05)`, `row = floor((y + 50) / 0.05)`, with row 0 at the bottom
  - `Start` is column 999, row 998. In the `.pgm` image, which counts from the top, that is pixel (999, 985).

### Step 5: check and stop

With the robot still on `Start`, run this on your PC. It prints PASS or FAIL:

```bash
python robot/patroller_bringup/scripts/amcl_check.py --nomotion 20 \
  --start-x -0.01 --start-y -0.07 --start-yaw-deg 75
```

Stop it on the robot:

```bash
pkill -INT -f "roslaunch patroller_bringup"
```

### If something goes wrong

| Problem | Fix |
|---|---|
| `localization.launch` is not found | It was removed from the robot by a deploy from `main`. Deploy `patroller_bringup` again from a branch that has it. |
| The red dots are turned or shifted from the walls | The robot isn't on `Start`, or it faces the wrong way. Use **2D Pose Estimate**, or put it back on the mark and run step 2 again. |
| The robot spins in RViz while it stands still | The IMU reports a false rotation. `rostopic echo -n1 /imu/angular_velocity` on the robot should show `z` near 0. If it doesn't, switch the robot off and on, and keep it still while it boots. |
| `tf_echo` says `map` doesn't exist | AMCL isn't running or gets no scan. Check `~/localization.log`, and check that `rostopic hz /scan` shows about 8 Hz. |

- More problems, such as `ssh`, `ping` and the ROS master: see the table in [guide 1](#if-something-goes-wrong).
