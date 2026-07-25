from django.urls import path

from trips import views

urlpatterns = [
    path("api/trips/", views.trip_collection),
    path("api/trips/<uuid:trip_id>/", views.trip_detail),
    path("api/geocode/", views.geocode_view),
    path("api/health/", views.health),
]
