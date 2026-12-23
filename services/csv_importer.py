"""Optional Pandas CSV export utility for Admin reference data management."""

import csv
import io
import os
from typing import Any
from db import fetch_all


EXPORTABLE_TABLES = {
    "destinations": "SELECT destination_id, destination_name, state, country, best_time_to_visit, latitude, longitude FROM destinations ORDER BY destination_id",
    "routes": "SELECT route_id, source, destination, distance, estimated_duration FROM routes ORDER BY route_id",
    "transportation": "SELECT transport_id, route_id, transport_type, operator_name, departure, arrival, duration, price_per_person, price_per_vehicle, priority FROM transportation ORDER BY transport_id",
    "hotels": "SELECT hotel_id, destination_id, hotel_name, category, price_per_night, persons_per_room, rating, location, priority FROM hotels ORDER BY hotel_id",
    "restaurants": "SELECT restaurant_id, destination_id, restaurant_name, cuisine, meal_type, price_per_person, rating, location, priority FROM restaurants ORDER BY restaurant_id",
    "tourist_places": "SELECT place_id, destination_id, place_name, category, entry_fee, visit_duration, rating, location, priority FROM tourist_places ORDER BY place_id",
    "local_transport": "SELECT local_transport_id, destination_id, transport_type, minimum_fare, per_km_charge, priority FROM local_transport ORDER BY local_transport_id",
}


def _sanitize_csv_cell(value: Any) -> Any:
    """Neutralize spreadsheet formula injection on string cells."""
    if isinstance(value, str) and value and value[0] in {"=", "+", "-", "@", "\t", "\r"}:
        return "'" + value
    return value


def export_table_csv(table_name: str) -> str:
    """Return a CSV string for an allowed reference table using Pandas (with stdlib fallback)."""
    if table_name not in EXPORTABLE_TABLES:
        raise ValueError(f"Unsupported export table: {table_name}")
    raw_rows = fetch_all(EXPORTABLE_TABLES[table_name])
    rows = [{k: _sanitize_csv_cell(v) for k, v in row.items()} for row in raw_rows]
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    try:
        import pandas as pd

        df = pd.DataFrame(rows)
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        return buf.getvalue()
    except Exception:
        buf = io.StringIO()
        if rows:
            writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return buf.getvalue()
