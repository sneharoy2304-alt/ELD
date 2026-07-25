from datetime import datetime, timezone

from rest_framework import serializers


class TripInputSerializer(serializers.Serializer):
    current_location = serializers.CharField(max_length=255)
    pickup_location = serializers.CharField(max_length=255)
    dropoff_location = serializers.CharField(max_length=255)
    current_cycle_used = serializers.FloatField(min_value=0.0, max_value=70.0)
    start_datetime = serializers.DateTimeField(required=False, default=None)

    def validated_start(self):
        dt = self.validated_data.get("start_datetime")
        if dt is None:
            dt = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        return dt


def serialize_trip(trip) -> dict:
    """Rehydrate a stored Trip into the same payload shape as trip creation."""
    return {
        "id": str(trip.id),
        "inputs": {
            "current_location": trip.current_location,
            "pickup_location": trip.pickup_location,
            "dropoff_location": trip.dropoff_location,
            "current_cycle_used": float(trip.current_cycle_used),
            "start_datetime": trip.start_datetime.isoformat(),
        },
        "geo": {
            "current": {"lat": trip.current_coords[0], "lng": trip.current_coords[1],
                        "label": trip.current_location},
            "pickup": {"lat": trip.pickup_coords[0], "lng": trip.pickup_coords[1],
                       "label": trip.pickup_location},
            "dropoff": {"lat": trip.dropoff_coords[0], "lng": trip.dropoff_coords[1],
                        "label": trip.dropoff_location},
        },
        "summary": trip.summary,
        "route": {"geometry": trip.route_geometry, "legs": trip.legs},
        "stops": [
            {
                "sequence": s.sequence,
                "kind": s.kind,
                "coords": s.coords,
                "label": s.label,
                "arrive_at": s.arrive_at.isoformat(),
                "depart_at": s.depart_at.isoformat(),
                "miles_from_start": float(s.miles_from_start),
            }
            for s in trip.stops.all()
        ],
        "log_days": [
            {
                "day_index": d.day_index,
                "date": d.date.isoformat(),
                "segments": d.segments,
                "totals": d.totals,
                "total_miles": float(d.total_miles),
            }
            for d in trip.log_days.all()
        ],
        "assumptions": trip.assumptions,
    }
