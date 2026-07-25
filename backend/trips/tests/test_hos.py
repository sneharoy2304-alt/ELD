"""Pure-function tests for the HOS scheduler. No Django, no DB, no HTTP.

Run with:  backend/.venv/bin/python -m pytest backend/trips/tests/test_hos.py
or plain:  backend/.venv/bin/python backend/trips/tests/test_hos.py
"""
import os
import random
import sys
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from trips.services.hos import (  # noqa: E402
    Leg, Status, plan, PICKUP, DROPOFF, FUEL, BREAK_30, REST_10, RESTART_34,
    DRIVE_LIMIT, WINDOW_LIMIT, CYCLE_LIMIT, DEFAULT_SPEED,
)
from trips.services.logsheet import slice_into_days  # noqa: E402

START = datetime(2026, 7, 25, 6, 0, tzinfo=timezone(timedelta(hours=-5)))


def _leg(miles, kind, speed=DEFAULT_SPEED):
    return Leg("A", "B", miles, miles / speed, kind)


def _driving_hours(tl):
    return sum((s.end - s.start).total_seconds() / 3600
               for s in tl.segments if s.status == Status.DRIVING)


def _kinds(tl):
    return [s.kind for s in tl.stops]


def test_short_trip_no_rests():
    # 200 miles at 55 mph ~= 3.6 h driving, plus a dropoff. No rest/break/fuel.
    tl = plan([_leg(200, DROPOFF)], 0.0, START)
    assert abs(_driving_hours(tl) - 200 / DEFAULT_SPEED) < 0.01
    assert BREAK_30 not in _kinds(tl)
    assert REST_10 not in _kinds(tl)
    assert FUEL not in _kinds(tl)
    assert DROPOFF in _kinds(tl)


def test_break_triggers_exactly_at_8h():
    # 460 continuous miles > 8h driving -> a 30-min break at the 8.0h mark.
    tl = plan([_leg(460, DROPOFF)], 0.0, START)
    assert BREAK_30 in _kinds(tl)
    brk = next(s for s in tl.stops if s.kind == BREAK_30)
    # break should arrive at exactly 8 driving hours from start
    assert abs((brk.arrive - START).total_seconds() / 3600 - 8.0) < 0.01


def test_11h_limit_before_14h():
    # Long continuous driving: the 11h limit binds before the 14h window.
    tl = plan([_leg(700, DROPOFF)], 0.0, START)
    assert REST_10 in _kinds(tl)
    # first shift never exceeds 11 driving hours
    _assert_no_violation(tl)


def test_14h_window_binds_with_loading_delays():
    # current->pickup short, then pickup->dropoff; the 1h loads eat the window.
    legs = [_leg(300, PICKUP), _leg(500, DROPOFF)]
    tl = plan(legs, 0.0, START)
    _assert_no_violation(tl)
    assert REST_10 in _kinds(tl)


def test_cycle_exhausted_triggers_restart():
    tl = plan([_leg(600, DROPOFF)], 69.5, START)
    assert RESTART_34 in _kinds(tl)
    restart = next(s for s in tl.stops if s.kind == RESTART_34)
    assert abs((restart.depart - restart.arrive).total_seconds() / 3600 - 34.0) < 0.01


def test_fuel_at_1000_miles():
    # 2400 miles -> exactly two fuel stops (at 1000 and 2000 miles).
    tl = plan([_leg(2400, DROPOFF)], 0.0, START)
    fuels = [s for s in tl.stops if s.kind == FUEL]
    assert len(fuels) == 2
    assert abs(fuels[0].miles_from_start - 1000.0) < 1.0
    assert abs(fuels[1].miles_from_start - 2000.0) < 1.0


def test_fuel_satisfies_break():
    # Construct so the fuel boundary (1000 mi) lands exactly at the 8h driving
    # mark: at 125 mph, 8h of driving == 1000 miles. The single fuel stop must
    # then satisfy the break rule, so NO separate 30-minute break is emitted.
    tl = plan([_leg(1200, DROPOFF, speed=125)], 0.0, START)
    kinds = _kinds(tl)
    assert FUEL in kinds
    assert BREAK_30 not in kinds  # the fuel stop did double duty


def test_midnight_split():
    tl = plan([_leg(1200, DROPOFF)], 0.0, START)
    days = slice_into_days(tl.segments, START)
    assert len(days) >= 2
    for day in days:
        assert abs(sum(day["totals"].values()) - 24.0) < 0.02


def _assert_no_violation(tl):
    """No DRIVING ever happens outside the 11-hour / 14-hour / 70-hour limits.

    Non-driving on-duty work (a fuel stop or the final dropoff) may legally push
    the window or cycle past their caps -- only *driving* past them is a
    violation -- so the limits are asserted at each driving segment, before and
    after the drive.
    """
    drive_since_rest = 0.0
    window = 0.0
    window_open = False
    cycle = tl_cycle_start[0]
    for seg in tl.segments:
        dur = (seg.end - seg.start).total_seconds() / 3600
        if seg.status in (Status.SLEEPER, Status.OFF_DUTY) and dur >= 9.99:
            drive_since_rest = 0.0
            window = 0.0
            window_open = False
            if dur >= 33.99:
                cycle = 0.0
            continue
        if seg.status == Status.DRIVING:
            # must be legal to drive at the start of this segment
            assert drive_since_rest < DRIVE_LIMIT + 0.02
            assert window < WINDOW_LIMIT + 0.02
            assert cycle < CYCLE_LIMIT + 0.02
            drive_since_rest += dur
            window += dur
            cycle += dur
            window_open = True
            # and still legal at the end (never drove past a cap)
            assert drive_since_rest <= DRIVE_LIMIT + 0.02, f"drive {drive_since_rest}"
            assert window <= WINDOW_LIMIT + 0.02, f"window {window}"
            assert cycle <= CYCLE_LIMIT + 0.02, f"cycle {cycle}"
        elif seg.status == Status.ON_DUTY:
            cycle += dur
            window += dur
            window_open = True
        else:  # short off-duty break burns the window but does no driving
            if window_open:
                window += dur


tl_cycle_start = [0.0]  # set per-call by property test


def test_day_totals_invariant_property():
    rng = random.Random(42)
    for _ in range(200):
        miles = rng.uniform(20, 2500)
        cycle0 = rng.uniform(0, 68)
        n_legs = rng.choice([1, 2])
        if n_legs == 1:
            legs = [_leg(miles, DROPOFF)]
        else:
            split = rng.uniform(0.2, 0.8)
            legs = [_leg(miles * split, PICKUP), _leg(miles * (1 - split), DROPOFF)]
        tl = plan(legs, cycle0, START)
        days = slice_into_days(tl.segments, START)
        for day in days:
            assert abs(sum(day["totals"].values()) - 24.0) < 0.001, day


def test_no_violation_invariant_property():
    rng = random.Random(7)
    for _ in range(200):
        miles = rng.uniform(20, 2500)
        cycle0 = rng.uniform(0, 68)
        legs = [_leg(miles, DROPOFF)]
        tl = plan(legs, cycle0, START)
        tl_cycle_start[0] = cycle0
        _assert_no_violation(tl)


if __name__ == "__main__":
    fns = [g for name, g in sorted(globals().items()) if name.startswith("test_")]
    failed = 0
    for fn in fns:
        try:
            fn()
            print(f"  PASS {fn.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"  FAIL {fn.__name__}: {e}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"  ERROR {fn.__name__}: {type(e).__name__}: {e}")
    print(f"\n{len(fns) - failed}/{len(fns)} passed")
    sys.exit(1 if failed else 0)
