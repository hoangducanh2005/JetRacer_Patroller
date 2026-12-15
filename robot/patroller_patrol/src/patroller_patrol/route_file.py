"""Read a route from a file in the waypoints.yaml format (docs/DATA-SCHEMA.md, section 3.3). No ROS here."""
from __future__ import print_function, division

import collections
import io
import math
import re

import yaml

VERSION = 1
SLOT_ID = re.compile(r"^[A-Z]{1,2}-[0-9]{2,3}$")

Waypoint = collections.namedtuple("Waypoint", "slot_id x y yaw")
Route = collections.namedtuple("Route", "route_id map_id waypoints")


class RouteError(Exception):
    """The file can't be used. The message says what to fix."""


def _number(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or abs(value) == float("inf"):
        raise RouteError("%s must be a finite number, got %r" % (what, value))
    return float(value)


def _waypoint(entry):
    slot_id = entry.get("slot_id") if isinstance(entry, dict) else None
    if not isinstance(slot_id, str) or not SLOT_ID.match(slot_id):
        raise RouteError("bad slot_id %r (expected e.g. A-03)" % (slot_id,))
    pose = entry.get("pose")
    if not isinstance(pose, dict):
        raise RouteError("%s has no pose" % slot_id)
    x, y, yaw = [_number(pose.get(k), "%s pose.%s" % (slot_id, k)) for k in ("x", "y", "yaw")]
    if not -math.pi < yaw <= math.pi:
        raise RouteError("%s yaw %.2f is outside (-pi, pi]: use radians, not degrees" % (slot_id, yaw))
    return Waypoint(slot_id, x, y, yaw)


def parse_route(data, route_id):
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise RouteError("expected 'version: %d' at the top of the file" % VERSION)
    if not data.get("map_id"):
        raise RouteError("map_id is missing")

    waypoints = {}
    for entry in data.get("waypoints") or []:
        wp = _waypoint(entry)
        if wp.slot_id in waypoints:
            raise RouteError("%s is listed twice" % wp.slot_id)
        waypoints[wp.slot_id] = wp

    routes = data.get("routes") or {}
    if route_id not in routes:
        raise RouteError("UNKNOWN_ROUTE: %r, the file has: %s" % (route_id, ", ".join(sorted(routes)) or "none"))
    slot_ids = routes[route_id] or []
    missing = [s for s in slot_ids if s not in waypoints]
    if missing:
        raise RouteError("WAYPOINT_MISSING: %s" % ", ".join(str(s) for s in missing))
    if not slot_ids:
        raise RouteError("route %r is empty" % route_id)
    if len(set(slot_ids)) != len(slot_ids):
        raise RouteError("route %r visits a slot twice" % route_id)
    return Route(route_id, data["map_id"], [waypoints[s] for s in slot_ids])


def load_route(path, route_id):
    try:
        with io.open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except (IOError, OSError) as e:
        raise RouteError("can't read %s: %s" % (path, e))
    except yaml.YAMLError as e:
        raise RouteError("%s is not valid YAML: %s" % (path, e))
    return parse_route(data, route_id)


def cut_after(route, slot_id):
    """The same route, ending at slot_id."""
    ids = [w.slot_id for w in route.waypoints]
    if slot_id not in ids:
        raise RouteError("%s is not on route %s (%s)" % (slot_id, route.route_id, ", ".join(ids)))
    return route._replace(waypoints=route.waypoints[:ids.index(slot_id) + 1])
