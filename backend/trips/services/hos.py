"""FMCSA Hours-of-Service scheduler.

This module is the product. It imports nothing from Django, takes plain data
in and out, and can be exercised exhaustively as a pure function. Section
references are to the FMCSA Interstate Truck Driver's Guide to Hours of Service
(April 2022), 49 CFR Part 395.

Assumptions (also surfaced in the UI):
  - Property-carrying driver on the 70 hr / 8 day cycle.
  - No adverse driving conditions (the sec 395.1(b)(1) extension is never used).
  - Fuel stop = 30 min, logged On Duty (not driving); occurs at least every
    1,000 miles.
  - 1 hour On Duty at pickup and 1 hour at dropoff.
  - 30-minute break logged Off Duty; 10-hour rest logged Sleeper Berth.
  - A consecutive 30-minute non-driving period (e.g. a fuel stop) satisfies the
    sec 395.3(a)(3)(ii) break requirement regardless of duty status.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional

# --- Rule constants ---------------------------------------------------------
DRIVE_LIMIT = 11.0     # sec 395.3(a)(3) — max driving after 10 h off
WINDOW_LIMIT = 14.0    # sec 395.3(a)(2) — driving window from first work
BREAK_AFTER = 8.0      # sec 395.3(a)(3)(ii) — 30-min break after 8 h driving
CYCLE_LIMIT = 70.0     # sec 395.3(b) — 70 h on-duty in 8 days
REST_HOURS = 10.0
BREAK_HOURS = 0.5
RESTART_HOURS = 34.0   # sec 395.3(c)
FUEL_INTERVAL = 1000.0  # miles, per assessment brief
FUEL_HOURS = 0.5
LOAD_HOURS = 1.0        # pickup and dropoff, per assessment brief
DEFAULT_SPEED = 55.0    # mph fallback when a leg omits a duration
EPSILON = 1e-9


class Status(str, Enum):
    OFF_DUTY = "OFF_DUTY"
    SLEEPER = "SLEEPER"
    DRIVING = "DRIVING"
    ON_DUTY = "ON_DUTY"


# Stop kinds
PICKUP = "PICKUP"
DROPOFF = "DROPOFF"
FUEL = "FUEL"
BREAK_30 = "BREAK_30"
REST_10 = "REST_10"
RESTART_34 = "RESTART_34"


@dataclass
class Clocks:
    driving_since_rest: float = 0.0   # -> 11-hour limit
    window_elapsed: float = 0.0       # -> 14-hour window
    driving_since_break: float = 0.0  # -> 30-minute break
    cycle_used: float = 0.0           # -> 70-hour cycle
    window_open: bool = False         # 14-hour clock starts at first work


@dataclass
class Segment:
    start: datetime
    end: datetime
    status: Status
    location: str = ""
    note: str = ""
    miles: float = 0.0  # miles-from-start at segment start (for geocoding)


@dataclass
class Stop:
    kind: str
    miles_from_start: float
    arrive: datetime
    depart: datetime
    note: str = ""
    location: str = ""


@dataclass
class Leg:
    from_name: str
    to_name: str
    miles: float
    hours: float           # routing estimate, used to derive per-leg speed
    endpoint_kind: str     # PICKUP or DROPOFF — work performed at leg end

    @property
    def speed(self) -> float:
        if self.hours and self.hours > 0:
            return self.miles / self.hours
        return DEFAULT_SPEED


class Timeline:
    """Accumulates duty segments and stops as the scheduler walks the route."""

    def __init__(self, start_location: str = ""):
        self.segments: list[Segment] = []
        self.stops: list[Stop] = []
        self._current_location = start_location

    def _add(self, t: datetime, dur_hours: float, status: Status,
             miles: float, location: str, note: str) -> datetime:
        end = t + timedelta(hours=dur_hours)
        self.segments.append(Segment(
            start=t, end=end, status=status,
            location=location or self._current_location,
            note=note, miles=miles,
        ))
        return end

    def drive(self, t, dur_hours, miles, leg: Leg) -> datetime:
        loc = f"en route ({leg.from_name} -> {leg.to_name})"
        return self._add(t, dur_hours, Status.DRIVING, miles, loc, "")

    def off_duty(self, t, dur_hours, miles, note="") -> datetime:
        return self._add(t, dur_hours, Status.OFF_DUTY, miles, "", note)

    def sleeper(self, t, dur_hours, miles, note="") -> datetime:
        return self._add(t, dur_hours, Status.SLEEPER, miles, "", note)

    def on_duty(self, t, dur_hours, miles, note="") -> datetime:
        return self._add(t, dur_hours, Status.ON_DUTY, miles, "", note)

    def add_stop(self, kind, miles, arrive, depart, note=""):
        self.stops.append(Stop(kind=kind, miles_from_start=miles,
                               arrive=arrive, depart=depart, note=note))


# --- Rest selection ---------------------------------------------------------
def insert_required_rest(tl: Timeline, t: datetime, clocks: Clocks,
                         miles: float) -> datetime:
    """When available driving hits zero, exactly one constraint is binding.
    The ORDER of these checks is the correctness-critical part of the system."""
    # 1. Weekly cycle exhausted -> only a 34-hour restart helps.
    if clocks.cycle_used >= CYCLE_LIMIT - EPSILON:
        end = tl.off_duty(t, RESTART_HOURS, miles,
                          note="34-hour restart - sec 395.3(c)")
        tl.add_stop(RESTART_34, miles, t, end, "34-hour restart")
        clocks.cycle_used = 0.0
        clocks.driving_since_rest = 0.0
        clocks.driving_since_break = 0.0
        clocks.window_elapsed = 0.0
        clocks.window_open = False
        return end

    # 2. 11-hour or 14-hour binding -> 10 consecutive hours off resets both.
    if (clocks.driving_since_rest >= DRIVE_LIMIT - EPSILON or
            clocks.window_elapsed >= WINDOW_LIMIT - EPSILON):
        end = tl.sleeper(t, REST_HOURS, miles,
                         note="10-hour reset - sec 395.3(a)(1)")
        tl.add_stop(REST_10, miles, t, end, "10-hour rest")
        clocks.driving_since_rest = 0.0
        clocks.driving_since_break = 0.0
        clocks.window_elapsed = 0.0
        clocks.window_open = False
        return end

    # 3. Only the 8-hour break rule is binding -> 30 minutes suffices.
    end = tl.off_duty(t, BREAK_HOURS, miles,
                      note="30-minute break - sec 395.3(a)(3)(ii)")
    tl.add_stop(BREAK_30, miles, t, end, "30-minute break")
    clocks.driving_since_break = 0.0
    clocks.window_elapsed += BREAK_HOURS  # break does NOT pause the 14-hr clock
    return end


def insert_fuel_stop(tl: Timeline, t: datetime, clocks: Clocks,
                     miles: float) -> datetime:
    end = tl.on_duty(t, FUEL_HOURS, miles, note="Fuel stop")
    tl.add_stop(FUEL, miles, t, end, "Fuel stop")
    clocks.window_elapsed += FUEL_HOURS
    clocks.cycle_used += FUEL_HOURS      # on-duty time counts toward 70
    # A 30-min on-duty stop satisfies the sec 395.3(a)(3)(ii) break requirement.
    clocks.driving_since_break = 0.0
    return end


def insert_load_unload(tl: Timeline, t: datetime, clocks: Clocks,
                       miles: float, kind: str) -> datetime:
    label = "Pickup" if kind == PICKUP else "Dropoff"
    end = tl.on_duty(t, LOAD_HOURS, miles, note=f"{label} - 1 hour")
    tl.add_stop(kind, miles, t, end, f"{label} (1 h on duty)")
    clocks.window_elapsed += LOAD_HOURS
    clocks.cycle_used += LOAD_HOURS
    clocks.window_open = True
    return end


# --- Main loop --------------------------------------------------------------
def plan(legs: list[Leg], cycle_used_at_start: float,
         start_dt: datetime) -> Timeline:
    """Walk the legs, emitting duty segments and stops in order."""
    clocks = Clocks(cycle_used=cycle_used_at_start)
    t = start_dt
    tl = Timeline(start_location=legs[0].from_name if legs else "")
    miles_since_fuel = 0.0
    total_miles = 0.0

    for leg in legs:
        speed = leg.speed
        remaining = leg.miles
        while remaining > EPSILON:
            # ---- how much driving is legal right now? ----
            avail = min(
                DRIVE_LIMIT - clocks.driving_since_rest,
                WINDOW_LIMIT - clocks.window_elapsed,
                BREAK_AFTER - clocks.driving_since_break,
                CYCLE_LIMIT - clocks.cycle_used,
            )
            if avail <= EPSILON:
                t = insert_required_rest(tl, t, clocks, total_miles)
                continue  # re-evaluate with fresh clocks

            # ---- cap the stint at the next hard boundary ----
            hours_to_fuel = (FUEL_INTERVAL - miles_since_fuel) / speed
            hours_to_end = remaining / speed
            stint = min(avail, hours_to_fuel, hours_to_end)

            t = tl.drive(t, stint, total_miles, leg)
            driven = stint * speed
            remaining -= driven
            miles_since_fuel += driven
            total_miles += driven
            clocks.driving_since_rest += stint
            clocks.driving_since_break += stint
            clocks.window_elapsed += stint
            clocks.cycle_used += stint
            clocks.window_open = True

            # Fuel only when there is still driving left to do.
            if (miles_since_fuel >= FUEL_INTERVAL - EPSILON
                    and remaining > EPSILON):
                t = insert_fuel_stop(tl, t, clocks, total_miles)
                miles_since_fuel = 0.0

        t = insert_load_unload(tl, t, clocks, total_miles, leg.endpoint_kind)

    return tl
