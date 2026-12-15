# patroller_patrol

Drives the robot along a prepared list of waypoints. First step towards the patrol executor (`docs/ARCHITECTURE.md` §4.1), which isn't built yet: no pictures, no occupancy, no `/patroller/*` topics or services.

| File | Purpose |
|---|---|
| `scripts/run_route.py` | Sends the waypoints of a route to `move_base` one by one, and stops the robot when something is wrong. |
| `src/patroller_patrol/route_file.py` | Reads and checks the route file. |
| `src/patroller_patrol/guard.py` | Decides when the robot must stop. |
| `launch/sim.launch`, `scripts/sim_car.py` | Simulation: the saved map, a pretend car and the real `move_base` settings. No hardware. |

## Needs

- `patroller_bringup/launch/navigation.launch` and `config/move_base.yaml`. They are on branch `feat/robot-nav-settings`, not on `main` yet.
- The `navfn` route planner: `patroller_bringup/config/move_base_navfn.yaml`. With the default `GlobalPlanner` the simulated car can't leave `Start` on the test route (`NO PATH!`, also seen on the real robot on 2026-12-15).

## Route file

- Same format as `waypoints.yaml` (`docs/DATA-SCHEMA.md` §3.3). Keep it in `~/patroller_data/`, never in git (`docs/rules.md` §9).
- `T-01`, `T-02`… are test points in the aisles, not desks. Keep them in their own file, so that they never mix with real `slot_id`s.

```yaml
version: 1
map_id: office_v1
waypoints:
  - slot_id: T-01
    pose: {x: 1.00, y: 2.00, yaw: 1.571}   # map frame, meters and radians
routes:
  a_to_b: [T-01]
```

- Put waypoints 3–5 m apart, in the middle of the aisle, with `yaw` along the direction of travel.

## Drive a route (on the robot)

Robot on `Start`, facing the arrow:

```bash
roslaunch patroller_bringup navigation.launch nav_config:=$(rospack find patroller_bringup)/config/move_base_navfn.yaml
```

In a second terminal:

```bash
R="rosrun patroller_patrol run_route.py $HOME/patroller_data/test_route.yaml a_to_b"
$R --check        # position and plans only, nothing drives
$R --to T-03      # first part of the route
$R                # whole route
```

- It asks you to type `go` before it drives.
- **Walk next to the robot.** The gamepad is off during navigation. `Ctrl-C` in this terminal stops the robot.
- The robot passes the waypoints on the way within 0.6 m without stopping, and stops at the last one.

It stops the robot and ends the route when:

| Reason | Default |
|---|---|
| No `/scan`, or no TF `map → base_footprint` | for more than 1 s |
| AMCL is unsure | σ over 0.25 m or 0.26 rad (15°) |
| The scan doesn't match the map (robot lost) | less than 55% of the hits within 0.25 m of a wall, for more than 3 s |
| A waypoint can't be reached | `move_base` gives up, or 120 s pass. It clears the costmaps and tries once more first. |
| Somebody cancels the goal or sends another one | at once |
| `Ctrl-C`, or the terminal / SSH session closes | at once |

- The limits are proposed values. On the recorded drives of 2026-12-14, a good position had 69–92% of the scan on walls, and a lost one 22–48%.
- **Keep the aisles clear.** The LiDAR sees only desk and chair legs. With an aisle blocked, the simulated car squeezed between the desk legs with 5 cm to spare. Stop the robot if it turns in under the desks.
- If Wi-Fi drops, the robot's SSH server may notice only after minutes. The robot then keeps driving the route, so stay next to it.

## Simulation

Use a separate ROS master, so that it can't mix with a real session. Don't run it on the robot while someone is driving: it needs the CPU that navigation uses.

```bash
export ROS_MASTER_URI=http://127.0.0.1:11312 ROS_IP=127.0.0.1
roslaunch -p 11312 patroller_patrol sim.launch x:=-0.01 y:=-0.07 yaw:=1.309 \
  nav_config:=$(rospack find patroller_bringup)/config/move_base_navfn.yaml obstacles:="[[9.3, 3.7, 0.3]]"     # x, y, radius: not on the map
```

Then, in a second terminal with the same two exports, use `run_route.py` as above. Try a fault while it drives:

```bash
rosparam set /sim_car/fault scan    # the LiDAR hangs
rosparam set /sim_car/fault lost    # AMCL believes a wrong position
```

- It can't show wheel slip, AMCL drift, people, glass, or chair legs that the LiDAR misses. A clean run here doesn't replace walking next to the robot.

## Test

```bash
cd robot/patroller_patrol
python -m pytest test                                  # all
python -m pytest test/test_guard.py -k fit_is_high     # one
```
