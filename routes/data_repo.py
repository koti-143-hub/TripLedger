"""Database repository functions for BudgetTrip with thread-safe TTL catalog caching."""

import threading
import time
from typing import Any, Callable, Optional
from flask import current_app, has_app_context

from db import fetch_all, fetch_one, execute_write, get_cursor


_CACHE_TTL_SECONDS = 300.0
_cache_lock = threading.Lock()
_catalog_cache: dict[tuple[Any, ...], tuple[float, Any]] = {}


def invalidate_catalog_cache() -> None:
    """Clear cached reference travel data after admin writes."""
    with _cache_lock:
        _catalog_cache.clear()


def _clone_cached(value: Any) -> Any:
    if isinstance(value, list):
        return [dict(item) if isinstance(item, dict) else item for item in value]
    if isinstance(value, dict):
        return dict(value)
    return value


def _cached(key: tuple[Any, ...], loader: Callable[[], Any]) -> Any:
    if has_app_context() and current_app.config.get("TESTING"):
        return loader()

    now = time.monotonic()
    stale_val = None
    with _cache_lock:
        entry = _catalog_cache.get(key)
        if entry is not None:
            if (now - entry[0]) < _CACHE_TTL_SECONDS:
                return _clone_cached(entry[1])
            stale_val = entry[1]

    try:
        value = loader()
    except Exception:
        if stale_val is not None:
            return _clone_cached(stale_val)
        raise
    with _cache_lock:
        _catalog_cache[key] = (time.monotonic(), value)
    return _clone_cached(value)


def get_popular_destinations(limit: int = 6) -> list[dict[str, Any]]:
    return _cached(
        ("popular_destinations", limit),
        lambda: fetch_all(
            "SELECT * FROM destinations ORDER BY destination_id ASC LIMIT %s",
            (limit,),
        ),
    )


def get_all_destinations() -> list[dict[str, Any]]:
    return _cached(
        ("all_destinations",),
        lambda: fetch_all("SELECT * FROM destinations ORDER BY destination_name ASC"),
    )


def get_all_routes_summary() -> list[dict[str, Any]]:
    return _cached(
        ("all_routes_summary",),
        lambda: fetch_all(
            "SELECT route_id, source, destination, distance, estimated_duration FROM routes ORDER BY source, destination"
        ),
    )


def get_all_sources() -> list[str]:
    routes = get_all_routes_summary()
    return sorted({r["source"] for r in routes})


def get_all_route_destinations() -> list[str]:
    routes = get_all_routes_summary()
    return sorted({r["destination"] for r in routes})


def find_route(source: str, destination: str) -> Optional[dict[str, Any]]:
    key = ("find_route", source.strip().lower(), destination.strip().lower())
    return _cached(
        key,
        lambda: fetch_one(
            """
            SELECT r.*, d.destination_name, d.state, d.country, d.description AS dest_description,
                   d.best_time_to_visit, d.latitude AS dest_lat_ref, d.longitude AS dest_lng_ref, d.image AS dest_image
            FROM routes r
            JOIN destinations d ON r.destination_id = d.destination_id
            WHERE LOWER(r.source) = LOWER(%s) AND LOWER(r.destination) = LOWER(%s)
            """,
            (source.strip(), destination.strip()),
        ),
    )


def get_destination_by_id(destination_id: int) -> Optional[dict[str, Any]]:
    return _cached(
        ("destination_by_id", int(destination_id)),
        lambda: fetch_one("SELECT * FROM destinations WHERE destination_id = %s", (destination_id,)),
    )


def get_transports_for_route(route_id: int) -> list[dict[str, Any]]:
    return _cached(
        ("transports_for_route", int(route_id)),
        lambda: fetch_all(
            """
            SELECT * FROM transportation
            WHERE route_id = %s
            ORDER BY FIELD(transport_type, 'Train', 'Bus', 'Car'), priority ASC, price_per_person ASC, price_per_vehicle ASC
            """,
            (route_id,),
        ),
    )


def get_hotels_for_destination(destination_id: int) -> list[dict[str, Any]]:
    return _cached(
        ("hotels_for_destination", int(destination_id)),
        lambda: fetch_all(
            """
            SELECT * FROM hotels
            WHERE destination_id = %s
            ORDER BY priority ASC, rating DESC, price_per_night ASC
            """,
            (destination_id,),
        ),
    )


def get_restaurants_for_destination(destination_id: int) -> list[dict[str, Any]]:
    return _cached(
        ("restaurants_for_destination", int(destination_id)),
        lambda: fetch_all(
            """
            SELECT * FROM restaurants
            WHERE destination_id = %s
            ORDER BY priority ASC, rating DESC, price_per_person ASC
            """,
            (destination_id,),
        ),
    )


def get_places_for_destination(destination_id: int) -> list[dict[str, Any]]:
    return _cached(
        ("places_for_destination", int(destination_id)),
        lambda: fetch_all(
            """
            SELECT * FROM tourist_places
            WHERE destination_id = %s
            ORDER BY priority ASC, rating DESC, entry_fee ASC
            """,
            (destination_id,),
        ),
    )


def get_local_transports_for_destination(destination_id: int) -> list[dict[str, Any]]:
    return _cached(
        ("local_transports_for_destination", int(destination_id)),
        lambda: fetch_all(
            """
            SELECT * FROM local_transport
            WHERE destination_id = %s
            ORDER BY priority ASC, minimum_fare ASC, per_km_charge ASC
            """,
            (destination_id,),
        ),
    )


def save_trip_record(
    user_id: int,
    plan: dict[str, Any],
    breakdown: dict[str, Any],
    itinerary: list[dict[str, Any]],
) -> int:
    """Persist a trip and its ordered trip_places in a single MySQL transaction."""
    with get_cursor(dictionary=False, commit=True) as cursor:
        cursor.execute(
            """
            INSERT INTO trips (
                user_id, source, destination, number_of_people, number_of_days, budget,
                transport_id, hotel_id, restaurant_id, local_transport_id,
                transport_cost, hotel_cost, food_cost, place_cost,
                local_transport_cost, misc_cost, total_cost, remaining_budget, trip_status
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                user_id,
                plan["source"],
                plan["destination"],
                plan["number_of_people"],
                plan["number_of_days"],
                plan["budget"],
                plan.get("transport_id"),
                plan.get("hotel_id"),
                plan.get("restaurant_id"),
                plan.get("local_transport_id"),
                breakdown["transport_cost"],
                breakdown["hotel_cost"],
                breakdown["food_cost"],
                breakdown["place_cost"],
                breakdown["local_transport_cost"],
                breakdown["misc_cost"],
                breakdown["total_cost"],
                breakdown["remaining_budget"],
                breakdown["trip_status"],
            ),
        )
        trip_id = cursor.lastrowid
        order_counter = 1
        for day_block in itinerary:
            day_num = day_block["day"]
            for place in day_block["places"]:
                cursor.execute(
                    """
                    INSERT INTO trip_places (trip_id, place_id, visit_date, visit_order)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (trip_id, place["place_id"], day_num, order_counter),
                )
                order_counter += 1
        return trip_id


def get_user_trips(user_id: int) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT t.*, tr.transport_type, tr.operator_name, h.hotel_name, r.restaurant_name
        FROM trips t
        LEFT JOIN transportation tr ON t.transport_id = tr.transport_id
        LEFT JOIN hotels h ON t.hotel_id = h.hotel_id
        LEFT JOIN restaurants r ON t.restaurant_id = r.restaurant_id
        WHERE t.user_id = %s
        ORDER BY t.created_at DESC, t.trip_id DESC
        """,
        (user_id,),
    )


def get_trip_by_id_for_user(trip_id: int, user_id: int) -> Optional[dict[str, Any]]:
    return fetch_one(
        "SELECT * FROM trips WHERE trip_id = %s AND user_id = %s",
        (trip_id, user_id),
    )


def get_trip_places(trip_id: int) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT tp.visit_date, tp.visit_order, p.*
        FROM trip_places tp
        JOIN tourist_places p ON tp.place_id = p.place_id
        WHERE tp.trip_id = %s
        ORDER BY tp.visit_date ASC, tp.visit_order ASC
        """,
        (trip_id,),
    )


def delete_trip_for_user(trip_id: int, user_id: int) -> int:
    return execute_write(
        "DELETE FROM trips WHERE trip_id = %s AND user_id = %s",
        (trip_id, user_id),
    )
