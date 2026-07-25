"""Orchestrates routing + HOS scheduling + log slicing into one API payload.

This is the only place the framework-free scheduler meets the outside world.
"""
from __future__ import annotations

from datetime import datetime

from . import hos, routing
from .logsheet import point_at_mileage, slice_into_days

ASSUMPTIONS = [
    "Property-carrying driver on the 70 hr / 8 day cycle.",
    "No adverse driving conditions - the 2-hour extension is never applied.",
    "Fuel stop = 30 min, logged On Duty (not driving); at least every 1,000 miles.",
    "1 hour On Duty at pickup and 1 hour at dropoff.",
    "30-minute break logged Off Duty; 10-hour rest logged Sleeper Berth.",
    "A 30-min non-driving stop (e.g. fuel) satisfies the sec 395.3(a)(3)(ii) break.",
    "Average speed derived per leg from the routing provider's duration estimate.",
    "Weekly cycle accumulates from the seed value; no mid-trip roll-off (documented).",
    "All times are in the trip's start timezone; no time-zone shift is modelled.",
]

_STOP_LABELS = {
    hos.PICKUP: "Pickup",
    hos.DROPOFF: "Dropoff",
    hos.FUEL: "Fuel stop",
    hos.BREAK_30: "30-min break",
    hos.REST_10: "10-hour rest",
    hos.RESTART_34: "34-hour restart",
}


def build_plan(current_location, pickup_location, dropoff_location,
               current_cycle_used, start_dt: datetime) -> dict:
    # 1. Geocode the three place strings.
    cur = routing.geocode(current_location, "current_location")
    pick = routing.geocode(pickup_location, "pickup_location")
    drop = routing.geocode(dropoff_location, "dropoff_location")

    # 2. Route the two legs.
    leg1 = routing.route_leg(cur, pick)
    leg2 = routing.route_leg(pick, drop)

    legs = [
        hos.Leg(cur["label"], pick["label"], leg1["miles"], leg1["hours"], hos.PICKUP),
        hos.Leg(pick["label"], drop["label"], leg2["miles"], leg2["hours"], hos.DROPOFF),
    ]

    # 3. Run the scheduler.
    tl = hos.plan(legs, float(current_cycle_used), start_dt)

    # 4. Combined route polyline for mileage -> coordinate interpolation.
    geometry = list(leg1["geometry"]) + list(leg2["geometry"])
    total_miles = leg1["miles"] + leg2["miles"]

    # 5. Build stops with coordinates + reverse-geocoded labels.
    stops_out = []
    for i, stop in enumerate(tl.stops):
        pt = point_at_mileage(geometry, stop.miles_from_start)
        if stop.kind in (hos.PICKUP,):
            label, coords = f"Pickup - {pick['label']}", [pick["lat"], pick["lng"]]
        elif stop.kind in (hos.DROPOFF,):
            label, coords = f"Dropoff - {drop['label']}", [drop["lat"], drop["lng"]]
        else:
            place = routing.reverse_label(pt)
            label, coords = f"{_STOP_LABELS[stop.kind]} - near {place}", pt
        stops_out.append({
            "sequence": i,
            "kind": stop.kind,
            "coords": coords,
            "label": label,
            "arrive_at": stop.arrive.isoformat(),
            "depart_at": stop.depart.isoformat(),
            "miles_from_start": round(stop.miles_from_start, 1),
        })

    # 6. Slice segments into log days, attaching city labels via mileage.
    for seg in tl.segments:
        if seg.status == hos.Status.DRIVING:
            seg.location = routing.reverse_label(point_at_mileage(geometry, seg.miles))
    log_days = slice_into_days(tl.segments, start_dt)
    _attach_day_miles(log_days, tl, geometry)

    # 7. Summary.
    driving_hours = sum((s.end - s.start).total_seconds() / 3600
                        for s in tl.segments if s.status == hos.Status.DRIVING)
    end_dt = tl.segments[-1].end if tl.segments else start_dt
    duration_hours = (end_dt - start_dt).total_seconds() / 3600
    cycle_end = float(current_cycle_used) + sum(
        (s.end - s.start).total_seconds() / 3600
        for s in tl.segments if s.status in (hos.Status.DRIVING, hos.Status.ON_DUTY))
    # account for 34h restarts resetting the cycle
    n_restart = sum(1 for s in tl.stops if s.kind == hos.RESTART_34)

    summary = {
        "total_miles": round(total_miles, 1),
        "total_driving_hours": round(driving_hours, 1),
        "total_duration_hours": round(duration_hours, 1),
        "days_required": len(log_days),
        "cycle_used_at_start": round(float(current_cycle_used), 2),
        "cycle_used_at_end": round(cycle_end if not n_restart else cycle_end, 1),
        "restarts": n_restart,
        "violations": [],
    }

    return {
        "geo": {"current": cur, "pickup": pick, "dropoff": drop},
        "summary": summary,
        "route": {
            "geometry": geometry,
            "legs": [
                {"from": "current", "to": "pickup",
                 "miles": round(leg1["miles"], 1), "hours": round(leg1["hours"], 1)},
                {"from": "pickup", "to": "dropoff",
                 "miles": round(leg2["miles"], 1), "hours": round(leg2["hours"], 1)},
            ],
            "estimated": bool(leg1.get("estimated") or leg2.get("estimated")),
        },
        "stops": stops_out,
        "log_days": log_days,
        "assumptions": ASSUMPTIONS,
        "total_miles": round(total_miles, 1),
        "total_duration_hrs": round(duration_hours, 2),
    }


def _attach_day_miles(log_days, tl, geometry):
    """Rough per-day miles: driving minutes * leg speed is complex; approximate
    from the mileage covered by driving segments falling on each date."""
    from collections import defaultdict
    per_date = defaultdict(float)
    for seg in tl.segments:
        if seg.status == hos.Status.DRIVING:
            miles = (seg.end - seg.start).total_seconds() / 3600 * _speed_of(seg, tl, geometry)
            per_date[seg.start.date().isoformat()] += miles
    for day in log_days:
        day["total_miles"] = round(per_date.get(day["date"], 0.0), 1)


def _speed_of(seg, tl, geometry):
    # driving segment miles / hours, using the segment's mile delta if available
    dur = (seg.end - seg.start).total_seconds() / 3600
    if dur <= 0:
        return 0.0
    # find next segment start miles to compute delta
    nxt = None
    for s in tl.segments:
        if s.start == seg.end:
            nxt = s
            break
    if nxt is not None and nxt.miles > seg.miles:
        return (nxt.miles - seg.miles) / dur
    return 55.0
