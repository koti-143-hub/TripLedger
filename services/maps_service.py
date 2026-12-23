"""Google Maps Platform integration helper with graceful fallback."""

import time
from typing import Any, Optional
import requests
from flask import current_app

_MAPS_CACHE: dict[tuple[str, str], tuple[float, Optional[dict[str, Any]]]] = {}
_MAPS_CACHE_TTL = 3600.0


def get_google_maps_route_info(
    source: str,
    destination: str,
) -> Optional[dict[str, Any]]:
    """Optionally query Google Maps Distance Matrix API when GOOGLE_MAPS_API_KEY is set.

    Never fails the request if key is missing or network is unavailable.
    """
    api_key = current_app.config.get("GOOGLE_MAPS_API_KEY", "")
    if not api_key:
        return None
    cache_key = (source.strip().lower(), destination.strip().lower())
    if not current_app.config.get("TESTING"):
        cached = _MAPS_CACHE.get(cache_key)
        if cached and (time.monotonic() - cached[0]) < _MAPS_CACHE_TTL:
            return cached[1]
    try:
        resp = requests.get(
            "https://maps.googleapis.com/maps/api/distancematrix/json",
            params={
                "origins": f"{source}, India",
                "destinations": f"{destination}, India",
                "units": "metric",
                "key": api_key,
            },
            timeout=1.5,
        )
        data = resp.json()
        if data.get("status") == "OK":
            element = data["rows"][0]["elements"][0]
            if element.get("status") == "OK":
                info = {
                    "distance_text": element["distance"]["text"],
                    "duration_text": element["duration"]["text"],
                }
                _MAPS_CACHE[cache_key] = (time.monotonic(), info)
                return info
    except Exception:
        return None
    return None


def build_map_payload(
    route: dict[str, Any],
    destination: dict[str, Any],
    hotel: Optional[dict[str, Any]],
    restaurant: Optional[dict[str, Any]],
    places: list[dict[str, Any]],
    api_key: str,
) -> dict[str, Any]:
    """Prepare structured GeoJSON-like coordinates for static/js/map.js."""
    markers: list[dict[str, Any]] = [
        {
            "kind": "source",
            "title": f"Origin: {route['source']}",
            "subtitle": "Trip Starting Point",
            "lat": float(route["source_lat"]),
            "lng": float(route["source_lng"]),
        },
        {
            "kind": "destination",
            "title": f"Destination: {destination['destination_name']}",
            "subtitle": f"{destination['state']}, {destination['country']}",
            "lat": float(destination["latitude"]),
            "lng": float(destination["longitude"]),
        },
    ]

    if hotel:
        markers.append({
            "kind": "hotel",
            "title": hotel["hotel_name"],
            "subtitle": f"Stay · INR {float(hotel['price_per_night']):,.0f}/night · {hotel['location']}",
            "lat": float(hotel["latitude"]),
            "lng": float(hotel["longitude"]),
        })

    if restaurant:
        markers.append({
            "kind": "restaurant",
            "title": restaurant["restaurant_name"],
            "subtitle": f"Dining · {restaurant['cuisine']} · INR {float(restaurant['price_per_person']):,.0f}/person/day",
            "lat": float(restaurant["latitude"]),
            "lng": float(restaurant["longitude"]),
        })

    for idx, p in enumerate(places, start=1):
        markers.append({
            "kind": "place",
            "title": f"{idx}. {p['place_name']}",
            "subtitle": f"{p['category']} · {p['visit_duration']} · Entry INR {float(p['entry_fee']):,.0f}",
            "lat": float(p["latitude"]),
            "lng": float(p["longitude"]),
        })

    return {
        "has_api_key": bool(api_key),
        "source": {
            "name": route["source"],
            "lat": float(route["source_lat"]),
            "lng": float(route["source_lng"]),
        },
        "destination": {
            "name": destination["destination_name"],
            "lat": float(destination["latitude"]),
            "lng": float(destination["longitude"]),
        },
        "distance_km": int(route["distance"]),
        "estimated_duration": route["estimated_duration"],
        "markers": markers,
    }
