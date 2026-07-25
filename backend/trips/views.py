from datetime import datetime

from django.db import transaction
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .errors import api_error_response
from .models import LogDay, Stop, Trip
from .serializers import TripInputSerializer, serialize_trip
from .services import planner, routing


@api_view(["GET"])
def health(request):
    return Response({"status": "ok"})


@api_view(["GET"])
def geocode_view(request):
    q = request.GET.get("q", "").strip()
    if not q:
        return api_error_response("bad_request", "Missing query parameter 'q'.",
                                  "q", 400)
    try:
        result = routing.geocode(q)
    except routing.GeocodeError:
        return api_error_response(
            "geocode_failed",
            f"We couldn't find '{q}'. Try adding a city and state.", "q", 422)
    return Response(result)


@api_view(["POST"])
def trip_collection(request):
    serializer = TripInputSerializer(data=request.data)
    if not serializer.is_valid():
        field = next(iter(serializer.errors), None)
        msg = str(serializer.errors[field][0]) if field else "Invalid input."
        return api_error_response("validation", msg, field, 400)

    data = serializer.validated_data
    start_dt = serializer.validated_start()

    try:
        payload = planner.build_plan(
            data["current_location"], data["pickup_location"],
            data["dropoff_location"], data["current_cycle_used"], start_dt,
        )
    except routing.GeocodeError as e:
        return api_error_response(
            "geocode_failed",
            f"We couldn't find '{e.query}'. Try adding a city and state.",
            e.field, 422)
    except routing.RouteError:
        return api_error_response(
            "no_route",
            "No drivable route between those points - check for a typo or ocean.",
            None, 422)

    trip = _persist(data, start_dt, payload)
    body = serialize_trip(trip)
    return Response(body, status=201)


@api_view(["GET"])
def trip_detail(request, trip_id):
    try:
        trip = Trip.objects.prefetch_related("stops", "log_days").get(id=trip_id)
    except Trip.DoesNotExist:
        return api_error_response("not_found", "Trip not found.", None, 404)
    return Response(serialize_trip(trip))


@transaction.atomic
def _persist(data, start_dt, payload) -> Trip:
    geo = payload["geo"]
    trip = Trip.objects.create(
        current_location=geo["current"]["label"],
        pickup_location=geo["pickup"]["label"],
        dropoff_location=geo["dropoff"]["label"],
        current_coords=[geo["current"]["lat"], geo["current"]["lng"]],
        pickup_coords=[geo["pickup"]["lat"], geo["pickup"]["lng"]],
        dropoff_coords=[geo["dropoff"]["lat"], geo["dropoff"]["lng"]],
        current_cycle_used=round(float(data["current_cycle_used"]), 2),
        start_datetime=start_dt,
        total_miles=payload["total_miles"],
        total_duration_hrs=payload["total_duration_hrs"],
        route_geometry=payload["route"]["geometry"],
        legs=payload["route"]["legs"],
        summary=payload["summary"],
        assumptions=payload["assumptions"],
    )
    Stop.objects.bulk_create([
        Stop(trip=trip, sequence=s["sequence"], kind=s["kind"], coords=s["coords"],
             label=s["label"],
             arrive_at=datetime.fromisoformat(s["arrive_at"]),
             depart_at=datetime.fromisoformat(s["depart_at"]),
             miles_from_start=s["miles_from_start"])
        for s in payload["stops"]
    ])
    LogDay.objects.bulk_create([
        LogDay(trip=trip, day_index=d["day_index"],
               date=datetime.fromisoformat(d["date"]).date(),
               segments=d["segments"], totals=d["totals"],
               total_miles=d.get("total_miles", 0))
        for d in payload["log_days"]
    ])
    return trip
