"""Two integration tests covering the view layer with routing mocked.

The Django layer is thin by design, so this is sufficient: one happy path
asserting 201 and payload shape, and one unresolvable location asserting 422
with the correct field name.

Run: backend/.venv/bin/python manage.py test trips.tests.test_api
"""
from unittest.mock import patch

from django.test import Client, TestCase

from trips.services import routing

_COORDS = {
    "Chicago, IL": {"lat": 41.88, "lng": -87.63, "label": "Chicago, IL", "query": "Chicago, IL"},
    "St. Louis, MO": {"lat": 38.62, "lng": -90.19, "label": "St. Louis, MO", "query": "St. Louis, MO"},
    "Dallas, TX": {"lat": 32.78, "lng": -96.80, "label": "Dallas, TX", "query": "Dallas, TX"},
}


def _fake_geocode(q, field="location"):
    if q not in _COORDS:
        raise routing.GeocodeError(field, q)
    return _COORDS[q]


def _fake_route(a, b):
    miles = routing.haversine_miles([a["lat"], a["lng"]], [b["lat"], b["lng"]]) * 1.18
    return {"miles": miles, "hours": miles / 60.0,
            "geometry": [[a["lat"], a["lng"]], [b["lat"], b["lng"]]], "estimated": True}


def _fake_reverse(pt):
    return "Somewhere, US"


class TripApiTests(TestCase):
    def setUp(self):
        self.client = Client()

    @patch("trips.services.planner.routing.reverse_label", _fake_reverse)
    @patch("trips.services.planner.routing.route_leg", _fake_route)
    @patch("trips.services.planner.routing.geocode", _fake_geocode)
    def test_happy_path_returns_201_and_shape(self):
        resp = self.client.post("/api/trips/", data={
            "current_location": "Chicago, IL",
            "pickup_location": "St. Louis, MO",
            "dropoff_location": "Dallas, TX",
            "current_cycle_used": 14.5,
            "start_datetime": "2026-07-25T06:00:00-05:00",
        }, content_type="application/json")

        self.assertEqual(resp.status_code, 201)
        body = resp.json()
        self.assertIn("id", body)
        for key in ("summary", "route", "stops", "log_days", "assumptions"):
            self.assertIn(key, body)
        # every log day's four status totals sum to exactly 24
        for day in body["log_days"]:
            self.assertAlmostEqual(sum(day["totals"].values()), 24.0, places=3)
        kinds = [s["kind"] for s in body["stops"]]
        self.assertIn("PICKUP", kinds)
        self.assertIn("DROPOFF", kinds)
        self.assertEqual(body["summary"]["violations"], [])

        # GET rehydration works (shareable URL)
        detail = self.client.get(f"/api/trips/{body['id']}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["id"], body["id"])

    @patch("trips.services.planner.routing.route_leg", _fake_route)
    @patch("trips.services.planner.routing.geocode", _fake_geocode)
    def test_unresolvable_location_returns_422_with_field(self):
        resp = self.client.post("/api/trips/", data={
            "current_location": "Nowhere Atlantis 9000",
            "pickup_location": "St. Louis, MO",
            "dropoff_location": "Dallas, TX",
            "current_cycle_used": 10,
        }, content_type="application/json")

        self.assertEqual(resp.status_code, 422)
        err = resp.json()["error"]
        self.assertEqual(err["code"], "geocode_failed")
        self.assertEqual(err["field"], "current_location")

    def test_cycle_out_of_range_returns_400(self):
        resp = self.client.post("/api/trips/", data={
            "current_location": "Chicago, IL",
            "pickup_location": "St. Louis, MO",
            "dropoff_location": "Dallas, TX",
            "current_cycle_used": 85,
        }, content_type="application/json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["error"]["field"], "current_cycle_used")
