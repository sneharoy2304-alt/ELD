"""Geocoding + routing behind one small interface.

Provider order:
  1. OpenRouteService  (if ORS_API_KEY is set) — geocode + directions.
  2. Nominatim + OSRM demo servers (keyless) — the review-day fallback.
  3. Geodesic estimate (offline) — guarantees the app still produces a plan
     even with no network, so a demo never hard-fails.

Results are returned as plain dicts/lists so the caller stays framework-free.
Geocode results are cached in-process by normalised query string.
"""
from __future__ import annotations

import os
from functools import lru_cache
from math import radians, sin, cos, asin, sqrt

import requests

ORS_API_KEY = os.environ.get("ORS_API_KEY", "").strip()
_TIMEOUT = 12
_HEADERS = {"User-Agent": "eld-trip-planner/1.0 (assessment build)"}


class GeocodeError(Exception):
    def __init__(self, field: str, query: str):
        self.field = field
        self.query = query
        super().__init__(f"Could not geocode '{query}'")


class RouteError(Exception):
    pass


def _norm(q: str) -> str:
    return " ".join(q.strip().lower().split())


def haversine_miles(a, b) -> float:
    lat1, lon1, lat2, lon2 = map(radians, [a[0], a[1], b[0], b[1]])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 2 * asin(sqrt(h)) * 3958.7613


# --- Geocoding --------------------------------------------------------------
@lru_cache(maxsize=512)
def _geocode_cached(norm_query: str) -> tuple[float, float, str]:
    if ORS_API_KEY:
        try:
            return _geocode_ors(norm_query)
        except Exception:
            pass
    try:
        return _geocode_nominatim(norm_query)
    except Exception:
        raise GeocodeError("location", norm_query)


def geocode(query: str, field: str = "location") -> dict:
    if not query or not query.strip():
        raise GeocodeError(field, query)
    try:
        lat, lng, label = _geocode_cached(_norm(query))
    except GeocodeError as e:
        raise GeocodeError(field, query) from e
    return {"lat": lat, "lng": lng, "label": label, "query": query}


def _geocode_ors(query: str) -> tuple[float, float, str]:
    r = requests.get(
        "https://api.openrouteservice.org/geocode/search",
        params={"api_key": ORS_API_KEY, "text": query, "size": 1},
        headers=_HEADERS, timeout=_TIMEOUT,
    )
    r.raise_for_status()
    feats = r.json().get("features") or []
    if not feats:
        raise GeocodeError("location", query)
    lng, lat = feats[0]["geometry"]["coordinates"]
    label = feats[0]["properties"].get("label", query)
    return float(lat), float(lng), label


def _geocode_nominatim(query: str) -> tuple[float, float, str]:
    r = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": query, "format": "json", "limit": 1,
                "countrycodes": "us,ca,mx"},
        headers=_HEADERS, timeout=_TIMEOUT,
    )
    r.raise_for_status()
    data = r.json()
    if not data:
        # retry without country restriction
        r = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": query, "format": "json", "limit": 1},
            headers=_HEADERS, timeout=_TIMEOUT,
        )
        r.raise_for_status()
        data = r.json()
    if not data:
        raise GeocodeError("location", query)
    top = data[0]
    return float(top["lat"]), float(top["lon"]), top.get("display_name", query)


# --- Reverse geocoding (stop labels only, cached) ---------------------------
@lru_cache(maxsize=512)
def reverse_geocode(lat_q: str, lng_q: str) -> str:
    lat, lng = float(lat_q), float(lng_q)
    try:
        r = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat, "lon": lng, "format": "json", "zoom": 10},
            headers=_HEADERS, timeout=_TIMEOUT,
        )
        r.raise_for_status()
        addr = r.json().get("address", {})
        city = (addr.get("city") or addr.get("town") or addr.get("village")
                or addr.get("county") or "")
        state = addr.get("state", "")
        if city and state:
            return f"{city}, {state}"
        return city or state or f"{lat:.2f}, {lng:.2f}"
    except Exception:
        return f"{lat:.2f}, {lng:.2f}"


def reverse_label(point) -> str:
    return reverse_geocode(f"{point[0]:.4f}", f"{point[1]:.4f}")


# --- Directions (one leg) ---------------------------------------------------
def route_leg(a: dict, b: dict) -> dict:
    """Return {miles, hours, geometry:[[lat,lng],...]} for a -> b."""
    origin = [a["lat"], a["lng"]]
    dest = [b["lat"], b["lng"]]
    if ORS_API_KEY:
        try:
            return _route_ors(origin, dest)
        except Exception:
            pass
    try:
        return _route_osrm(origin, dest)
    except Exception:
        return _route_geodesic(origin, dest)


def _route_ors(origin, dest) -> dict:
    r = requests.post(
        "https://api.openrouteservice.org/v2/directions/driving-hgv/geojson",
        json={"coordinates": [[origin[1], origin[0]], [dest[1], dest[0]]]},
        headers={**_HEADERS, "Authorization": ORS_API_KEY},
        timeout=_TIMEOUT,
    )
    r.raise_for_status()
    feat = r.json()["features"][0]
    summ = feat["properties"]["summary"]
    coords = feat["geometry"]["coordinates"]  # [lng, lat]
    geometry = [[c[1], c[0]] for c in coords]
    return {"miles": summ["distance"] / 1609.34,
            "hours": summ["duration"] / 3600.0,
            "geometry": _decimate(geometry)}


def _route_osrm(origin, dest) -> dict:
    url = (f"https://router.project-osrm.org/route/v1/driving/"
           f"{origin[1]},{origin[0]};{dest[1]},{dest[0]}")
    r = requests.get(url, params={"overview": "full", "geometries": "geojson"},
                     headers=_HEADERS, timeout=_TIMEOUT)
    r.raise_for_status()
    data = r.json()
    if data.get("code") != "Ok" or not data.get("routes"):
        raise RouteError("no route")
    rt = data["routes"][0]
    coords = rt["geometry"]["coordinates"]
    geometry = [[c[1], c[0]] for c in coords]
    return {"miles": rt["distance"] / 1609.34,
            "hours": rt["duration"] / 3600.0,
            "geometry": _decimate(geometry)}


def _route_geodesic(origin, dest) -> dict:
    """Offline fallback: straight-line distance x road factor, at 55 mph."""
    straight = haversine_miles(origin, dest)
    miles = straight * 1.18  # rough road-vs-crow-flies factor
    return {"miles": miles, "hours": miles / 55.0,
            "geometry": [origin, dest], "estimated": True}


def _decimate(geometry: list, max_points: int = 400) -> list:
    if len(geometry) <= max_points:
        return geometry
    step = len(geometry) / max_points
    out = [geometry[int(i * step)] for i in range(max_points)]
    out.append(geometry[-1])
    return out
