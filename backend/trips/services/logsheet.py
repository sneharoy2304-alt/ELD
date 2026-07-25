"""Slice a flat, absolute-time timeline into FMCSA daily log sheets.

Log days fall out of the segment list mechanically: iterate segments, and
whenever one crosses local midnight, split it at the boundary and start a new
day. Any day with no activity is padded with a single Off Duty segment.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from .hos import Segment, Status

_STATUS_KEY = {
    Status.OFF_DUTY: "off_duty",
    Status.SLEEPER: "sleeper",
    Status.DRIVING: "driving",
    Status.ON_DUTY: "on_duty",
}


def _minutes_of_day(dt: datetime) -> int:
    return dt.hour * 60 + dt.minute + round(dt.second / 60)


def slice_into_days(segments: list[Segment], start_dt: datetime) -> list[dict]:
    """Return a list of LogDay dicts with per-status totals summing to 24.00."""
    if not segments:
        return []

    # 1. Explode every segment at each local-midnight boundary it crosses.
    pieces: list[tuple[date, int, int, Status, str, str, float]] = []
    for seg in segments:
        cur = seg.start
        while cur.date() < seg.end.date() or (
                cur.date() == seg.end.date() and cur < seg.end):
            day_end = datetime.combine(cur.date(), datetime.min.time(),
                                       tzinfo=cur.tzinfo) + timedelta(days=1)
            piece_end = min(seg.end, day_end)
            start_min = _minutes_of_day(cur)
            end_min = 1440 if piece_end == day_end else _minutes_of_day(piece_end)
            if end_min > start_min:
                pieces.append((cur.date(), start_min, end_min, seg.status,
                               seg.location, seg.note, seg.miles))
            cur = piece_end
            if cur >= seg.end:
                break

    # 2. Group by date over the full span (padding empty days).
    first_day = segments[0].start.date()
    last_day = segments[-1].end.date()
    # if the last segment ends exactly at midnight, it belongs to the prior day
    if segments[-1].end.hour == 0 and segments[-1].end.minute == 0 and last_day > first_day:
        last_day = last_day - timedelta(days=1)

    days: list[dict] = []
    day_index = 0
    d = first_day
    while d <= last_day:
        day_pieces = [p for p in pieces if p[0] == d]
        day_pieces.sort(key=lambda p: p[1])

        segs: list[dict] = []
        cursor = 0
        for (_, s, e, status, loc, note, miles) in day_pieces:
            if s > cursor:  # pad gap with off duty (also handles pre-first-work)
                segs.append(_seg(cursor, s, Status.OFF_DUTY, "", ""))
            segs.append(_seg(s, e, status, loc, note))
            cursor = e
        if cursor < 1440:
            segs.append(_seg(cursor, 1440, Status.OFF_DUTY, "", ""))

        totals = {"off_duty": 0.0, "sleeper": 0.0, "driving": 0.0, "on_duty": 0.0}
        for sg in segs:
            totals[_STATUS_KEY[Status(sg["status"])]] += (sg["end_min"] - sg["start_min"]) / 60.0
        # Keep full precision so the four totals sum to exactly 24.00; the
        # frontend formats to 1-2 decimals for display.
        totals = {k: round(v, 10) for k, v in totals.items()}

        _assert_invariants(segs, totals, d)

        days.append({
            "day_index": day_index,
            "date": d.isoformat(),
            "segments": segs,
            "totals": totals,
        })
        day_index += 1
        d = d + timedelta(days=1)

    return days


def _seg(start_min: int, end_min: int, status: Status, loc: str, note: str) -> dict:
    return {
        "start_min": start_min,
        "end_min": end_min,
        "status": status.value,
        "location": loc,
        "note": note,
    }


def _assert_invariants(segs: list[dict], totals: dict, d: date) -> None:
    total = sum(totals.values())
    assert abs(total - 24.0) < 0.02, f"Day {d} totals sum to {total}, not 24"
    for i in range(len(segs) - 1):
        assert segs[i]["end_min"] == segs[i + 1]["start_min"], (
            f"Day {d} segments not contiguous at index {i}")


# --- mileage -> lat/lng interpolation on the route polyline -----------------
from math import radians, sin, cos, asin, sqrt


def haversine_miles(a: list[float], b: list[float]) -> float:
    lat1, lon1, lat2, lon2 = map(radians, [a[0], a[1], b[0], b[1]])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 2 * asin(sqrt(h)) * 3958.7613  # earth radius in miles


def point_at_mileage(polyline: list[list[float]], target_miles: float) -> list[float]:
    """Return the [lat, lng] on the polyline at the given cumulative mileage."""
    if not polyline:
        return [0.0, 0.0]
    acc = 0.0
    for a, b in zip(polyline, polyline[1:]):
        d = haversine_miles(a, b)
        if acc + d >= target_miles:
            frac = (target_miles - acc) / d if d else 0.0
            return [a[0] + (b[0] - a[0]) * frac, a[1] + (b[1] - a[1]) * frac]
        acc += d
    return polyline[-1]
