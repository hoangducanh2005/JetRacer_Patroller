from __future__ import print_function, division

import copy
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from patroller_patrol.route_file import RouteError, cut_after, load_route, parse_route  # noqa: E402

GOOD = {
    "version": 1, "map_id": "office_v1",
    "waypoints": [{"slot_id": "T-01", "pose": {"x": 1, "y": 2.5, "yaw": 1.57}},
                  {"slot_id": "T-02", "pose": {"x": 3.0, "y": 4.0, "yaw": -1.0}, "desk": {"x": 0, "y": 0}}],
    "routes": {"a_to_b": ["T-02", "T-01"]},
}


def broken(edit):
    data = copy.deepcopy(GOOD)
    edit(data)
    return data


def test_keeps_route_order():
    route = parse_route(GOOD, "a_to_b")
    assert route.map_id == "office_v1"
    assert [w.slot_id for w in route.waypoints] == ["T-02", "T-01"]
    assert route.waypoints[1][1:] == (1.0, 2.5, 1.57)


def test_cut_after():
    route = parse_route(GOOD, "a_to_b")
    assert [w.slot_id for w in cut_after(route, "T-02").waypoints] == ["T-02"]
    with pytest.raises(RouteError):
        cut_after(route, "T-09")


@pytest.mark.parametrize("edit, message", [
    (lambda d: d.update(version=2), "version"),
    (lambda d: d.pop("map_id"), "map_id"),
    (lambda d: d["routes"].clear(), "UNKNOWN_ROUTE"),
    (lambda d: d["routes"].update(a_to_b=["T-01", "T-07"]), "WAYPOINT_MISSING: T-07"),
    (lambda d: d["routes"].update(a_to_b=[]), "empty"),
    (lambda d: d["routes"].update(a_to_b=["T-01", "T-01"]), "twice"),
    (lambda d: d["waypoints"].append(d["waypoints"][0]), "twice"),
    (lambda d: d["waypoints"][0].update(slot_id="desk 1"), "slot_id"),
    (lambda d: d["waypoints"][0]["pose"].update(yaw=75), "radians"),
    (lambda d: d["waypoints"][0]["pose"].update(x=float("nan")), "finite"),
    (lambda d: d["waypoints"][0]["pose"].pop("y"), "pose.y"),
])
def test_rejects_bad_files(edit, message):
    with pytest.raises(RouteError) as e:
        parse_route(broken(edit), "a_to_b")
    assert message in str(e.value)


def test_load_reports_missing_and_broken_files(tmpdir):
    with pytest.raises(RouteError):
        load_route(str(tmpdir.join("nope.yaml")), "a_to_b")
    bad = tmpdir.join("bad.yaml")
    bad.write("version: [1")
    with pytest.raises(RouteError):
        load_route(str(bad), "a_to_b")
