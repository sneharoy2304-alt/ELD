from uuid import uuid4

from django.db import models


class Trip(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    current_location = models.CharField(max_length=255)
    pickup_location = models.CharField(max_length=255)
    dropoff_location = models.CharField(max_length=255)
    current_coords = models.JSONField()   # [lat, lng]
    pickup_coords = models.JSONField()
    dropoff_coords = models.JSONField()
    current_cycle_used = models.DecimalField(max_digits=4, decimal_places=2)
    start_datetime = models.DateTimeField()
    total_miles = models.DecimalField(max_digits=8, decimal_places=1)
    total_duration_hrs = models.DecimalField(max_digits=6, decimal_places=2)
    route_geometry = models.JSONField()    # [[lat,lng], ...]
    legs = models.JSONField(default=list)
    summary = models.JSONField(default=dict)
    assumptions = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)


class Stop(models.Model):
    PICKUP = "PICKUP"
    DROPOFF = "DROPOFF"
    FUEL = "FUEL"
    BREAK_30 = "BREAK_30"
    REST_10 = "REST_10"
    RESTART_34 = "RESTART_34"
    KIND_CHOICES = [(k, k) for k in (PICKUP, DROPOFF, FUEL, BREAK_30, REST_10, RESTART_34)]

    trip = models.ForeignKey(Trip, related_name="stops", on_delete=models.CASCADE)
    sequence = models.PositiveIntegerField()
    kind = models.CharField(max_length=16, choices=KIND_CHOICES)
    coords = models.JSONField()
    label = models.CharField(max_length=255)
    arrive_at = models.DateTimeField()
    depart_at = models.DateTimeField()
    miles_from_start = models.DecimalField(max_digits=8, decimal_places=1)

    class Meta:
        ordering = ["sequence"]


class LogDay(models.Model):
    trip = models.ForeignKey(Trip, related_name="log_days", on_delete=models.CASCADE)
    day_index = models.PositiveIntegerField()
    date = models.DateField()
    segments = models.JSONField()   # [{start_min, end_min, status, location}, ...]
    totals = models.JSONField()     # {"off_duty":..,"sleeper":..,"driving":..,"on_duty":..}
    total_miles = models.DecimalField(max_digits=8, decimal_places=1, default=0)

    class Meta:
        ordering = ["day_index"]
