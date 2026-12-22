"""Deterministic, rule-based cost estimation and default selection engine.

Follows the IEEE implementation specification strictly without AI or ML.
All prices are derived from stored MySQL reference records.
"""

import math
from typing import Any, Optional
from config import Config


def select_default_three(records: list[dict[str, Any]], price_key: str) -> list[dict[str, Any]]:
    """Select the first three records sorted deterministically by priority, rating, and price."""
    ordered = sorted(
        records,
        key=lambda r: (
            int(r.get("priority", 99)),
            -float(r.get("rating", 0.0)),
            float(r.get(price_key, 0.0)),
        ),
    )
    return ordered[:3]


def select_default_transport(
    transports: list[dict[str, Any]],
    people: int,
    preferred_type: str = "",
) -> Optional[dict[str, Any]]:
    """Pick the default transport option deterministically (respecting preferred mode if provided)."""
    if not transports:
        return None
    pool = transports
    if preferred_type:
        filtered = [t for t in transports if t.get("transport_type") == preferred_type]
        if filtered:
            pool = filtered
    ordered = sorted(
        pool,
        key=lambda t: (
            int(t.get("priority", 99)),
            calculate_transport_cost(t, people),
        ),
    )
    return ordered[0]


def calculate_transport_cost(
    transport: Optional[dict[str, Any]],
    people: int,
    round_trip: bool = False,
) -> float:
    """Compute transport cost:
    - Train / Bus: price_per_person * number_of_people (* 2 if round_trip)
    - Car: stored price_per_vehicle (* 2 if round_trip)
    """
    if not transport:
        return 0.0
    t_type = str(transport.get("transport_type", "")).strip()
    multiplier = 2 if round_trip else 1
    if t_type == "Car":
        return round(float(transport.get("price_per_vehicle", 0.0)) * multiplier, 2)
    return round(float(transport.get("price_per_person", 0.0)) * people * multiplier, 2)


def calculate_hotel_details(
    hotel: Optional[dict[str, Any]],
    people: int,
    days: int,
) -> dict[str, Any]:
    """Compute required rooms = ceil(people / persons_per_room), nights, and hotel cost."""
    nights = max(1, int(days) - 1)
    if not hotel:
        return {"rooms": 0, "nights": nights, "price_per_night": 0.0, "hotel_cost": 0.0}
    persons_per_room = max(1, int(hotel.get("persons_per_room", 2)))
    rooms = math.ceil(people / persons_per_room)
    price_per_night = float(hotel.get("price_per_night", 0.0))
    hotel_cost = round(price_per_night * rooms * nights, 2)
    return {
        "rooms": rooms,
        "nights": nights,
        "persons_per_room": persons_per_room,
        "price_per_night": price_per_night,
        "hotel_cost": hotel_cost,
    }


def calculate_food_cost(restaurant: Optional[dict[str, Any]], people: int, days: int) -> float:
    """Compute food cost = price_per_person_per_day * people * days."""
    if not restaurant:
        return 0.0
    return round(float(restaurant.get("price_per_person", 0.0)) * people * days, 2)


def calculate_places_cost(places: list[dict[str, Any]], people: int) -> float:
    """Compute tourist place entry charges = sum(entry_fee * people)."""
    total = sum(float(p.get("entry_fee", 0.0)) * people for p in places)
    return round(total, 2)


def calculate_local_transport_cost(
    local_transport: Optional[dict[str, Any]],
    days: int,
    km_per_day: float = Config.ESTIMATED_LOCAL_KM_PER_DAY,
) -> float:
    """Compute deterministic local transport estimate: (minimum_fare + per_km_charge * km_per_day) * days."""
    if not local_transport:
        return 0.0
    min_fare = float(local_transport.get("minimum_fare", 0.0))
    per_km = float(local_transport.get("per_km_charge", 0.0))
    daily = min_fare + (per_km * km_per_day)
    return round(daily * days, 2)


def calculate_misc_cost(people: int, days: int) -> float:
    """Compute deterministic miscellaneous contingency estimate."""
    return round(Config.MISC_PER_PERSON_PER_DAY * people * days, 2)


def compute_trip_estimate(
    people: int,
    days: int,
    budget: float,
    transport: Optional[dict[str, Any]],
    hotel: Optional[dict[str, Any]],
    restaurant: Optional[dict[str, Any]],
    selected_places: list[dict[str, Any]],
    local_transport: Optional[dict[str, Any]],
    all_transports: list[dict[str, Any]] | None = None,
    all_hotels: list[dict[str, Any]] | None = None,
    all_restaurants: list[dict[str, Any]] | None = None,
    all_local_transports: list[dict[str, Any]] | None = None,
    round_trip: bool = False,
) -> dict[str, Any]:
    """Calculate full itemized trip costs, affordability status, and cheaper alternatives."""
    transport_cost = calculate_transport_cost(transport, people, round_trip=round_trip)
    hotel_info = calculate_hotel_details(hotel, people, days)
    hotel_cost = hotel_info["hotel_cost"]
    food_cost = calculate_food_cost(restaurant, people, days)
    place_cost = calculate_places_cost(selected_places, people)
    local_transport_cost = calculate_local_transport_cost(local_transport, days)
    misc_cost = calculate_misc_cost(people, days)

    total_cost = round(
        transport_cost
        + hotel_cost
        + food_cost
        + place_cost
        + local_transport_cost
        + misc_cost,
        2,
    )
    remaining_budget = round(float(budget) - total_cost, 2)
    is_affordable = remaining_budget >= 0
    exceeded_amount = round(abs(remaining_budget), 2) if not is_affordable else 0.0
    trip_status = "Affordable" if is_affordable else "Over Budget"
    per_person_cost = round(total_cost / max(1, int(people)), 2)

    denom = total_cost if total_cost > 0 else 1.0
    allocations = {
        "transport_pct": round((transport_cost / denom) * 100, 1),
        "hotel_pct": round((hotel_cost / denom) * 100, 1),
        "food_pct": round((food_cost / denom) * 100, 1),
        "places_pct": round((place_cost / denom) * 100, 1),
        "local_pct": round((local_transport_cost / denom) * 100, 1),
        "misc_pct": round((misc_cost / denom) * 100, 1),
    }

    rt_suffix = " x 2 (round-trip)" if round_trip else ""
    breakdown = {
        "transport_cost": transport_cost,
        "hotel_cost": hotel_cost,
        "hotel_rooms": hotel_info["rooms"],
        "hotel_nights": hotel_info["nights"],
        "food_cost": food_cost,
        "place_cost": place_cost,
        "local_transport_cost": local_transport_cost,
        "misc_cost": misc_cost,
        "total_cost": total_cost,
        "per_person_cost": per_person_cost,
        "round_trip": bool(round_trip),
        "budget": round(float(budget), 2),
        "remaining_budget": remaining_budget,
        "exceeded_amount": exceeded_amount,
        "is_affordable": is_affordable,
        "trip_status": trip_status,
        "allocations": allocations,
        "formulas": {
            "transport": (
                f"Stored vehicle rate INR {float(transport.get('price_per_vehicle', 0)):,.0f}{rt_suffix}"
                if transport and transport.get("transport_type") == "Car"
                else (
                    f"INR {float(transport.get('price_per_person', 0)):,.0f} x {people} travellers{rt_suffix}"
                    if transport
                    else "Not selected"
                )
            ),
            "hotel": (
                f"INR {hotel_info['price_per_night']:,.0f}/night x {hotel_info['rooms']} room(s) x {hotel_info['nights']} night(s)"
                if hotel
                else "Not selected"
            ),
            "food": (
                f"INR {float(restaurant.get('price_per_person', 0)):,.0f}/person/day x {people} x {days} days"
                if restaurant
                else "Not selected"
            ),
            "places": f"Sum of per-person entry fees x {people} travellers across {len(selected_places)} place(s)",
            "local_transport": (
                f"(INR {float(local_transport.get('minimum_fare', 0)):,.0f} base + INR {float(local_transport.get('per_km_charge', 0)):,.0f}/km x {int(Config.ESTIMATED_LOCAL_KM_PER_DAY)} km/day) x {days} days"
                if local_transport
                else "Not selected"
            ),
            "misc": f"INR {int(Config.MISC_PER_PERSON_PER_DAY)}/person/day x {people} x {days} days",
        },
    }

    alternatives = find_cheaper_alternatives(
        people=people,
        days=days,
        current_transport=transport,
        current_hotel=hotel,
        current_restaurant=restaurant,
        current_local_transport=local_transport,
        all_transports=all_transports or [],
        all_hotels=all_hotels or [],
        all_restaurants=all_restaurants or [],
        all_local_transports=all_local_transports or [],
        round_trip=round_trip,
    )

    auto_fit = find_best_budget_fit(
        people=people,
        days=days,
        budget=budget,
        selected_places=selected_places,
        all_transports=all_transports or [],
        all_hotels=all_hotels or [],
        all_restaurants=all_restaurants or [],
        all_local_transports=all_local_transports or [],
        round_trip=round_trip,
    )

    return {
        "breakdown": breakdown,
        "alternatives": alternatives,
        "auto_fit": auto_fit,
    }


def find_cheaper_alternatives(
    people: int,
    days: int,
    current_transport: Optional[dict[str, Any]],
    current_hotel: Optional[dict[str, Any]],
    current_restaurant: Optional[dict[str, Any]],
    current_local_transport: Optional[dict[str, Any]],
    all_transports: list[dict[str, Any]],
    all_hotels: list[dict[str, Any]],
    all_restaurants: list[dict[str, Any]],
    all_local_transports: list[dict[str, Any]],
    round_trip: bool = False,
) -> dict[str, list[dict[str, Any]]]:
    """Deterministically find strictly cheaper alternatives in each category."""
    current_t_cost = calculate_transport_cost(current_transport, people, round_trip=round_trip)
    cheaper_transports = []
    for item in all_transports:
        if current_transport and item["transport_id"] == current_transport["transport_id"]:
            continue
        cost = calculate_transport_cost(item, people, round_trip=round_trip)
        if cost < current_t_cost:
            cheaper_transports.append({
                **item,
                "computed_cost": cost,
                "savings": round(current_t_cost - cost, 2),
            })
    cheaper_transports.sort(key=lambda x: x["computed_cost"])

    current_h_cost = calculate_hotel_details(current_hotel, people, days)["hotel_cost"]
    cheaper_hotels = []
    for item in all_hotels:
        if current_hotel and item["hotel_id"] == current_hotel["hotel_id"]:
            continue
        info = calculate_hotel_details(item, people, days)
        if info["hotel_cost"] < current_h_cost:
            cheaper_hotels.append({
                **item,
                "computed_cost": info["hotel_cost"],
                "rooms_needed": info["rooms"],
                "savings": round(current_h_cost - info["hotel_cost"], 2),
            })
    cheaper_hotels.sort(key=lambda x: x["computed_cost"])

    current_f_cost = calculate_food_cost(current_restaurant, people, days)
    cheaper_restaurants = []
    for item in all_restaurants:
        if current_restaurant and item["restaurant_id"] == current_restaurant["restaurant_id"]:
            continue
        cost = calculate_food_cost(item, people, days)
        if cost < current_f_cost:
            cheaper_restaurants.append({
                **item,
                "computed_cost": cost,
                "savings": round(current_f_cost - cost, 2),
            })
    cheaper_restaurants.sort(key=lambda x: x["computed_cost"])

    current_l_cost = calculate_local_transport_cost(current_local_transport, days)
    cheaper_local = []
    for item in all_local_transports:
        if current_local_transport and item["local_transport_id"] == current_local_transport["local_transport_id"]:
            continue
        cost = calculate_local_transport_cost(item, days)
        if cost < current_l_cost:
            cheaper_local.append({
                **item,
                "computed_cost": cost,
                "savings": round(current_l_cost - cost, 2),
            })
    cheaper_local.sort(key=lambda x: x["computed_cost"])

    return {
        "transports": cheaper_transports[:3],
        "hotels": cheaper_hotels[:3],
        "restaurants": cheaper_restaurants[:3],
        "local_transports": cheaper_local[:2],
    }


def find_best_budget_fit(
    people: int,
    days: int,
    budget: float,
    selected_places: list[dict[str, Any]],
    all_transports: list[dict[str, Any]],
    all_hotels: list[dict[str, Any]],
    all_restaurants: list[dict[str, Any]],
    all_local_transports: list[dict[str, Any]],
    round_trip: bool = False,
) -> Optional[dict[str, Any]]:
    """Deterministically pick the highest-rated combination within budget, or lowest total cost."""
    if not (all_transports and all_hotels and all_restaurants and all_local_transports):
        return None

    fixed_cost = calculate_places_cost(selected_places, people) + calculate_misc_cost(people, days)
    t_opts = [(t, calculate_transport_cost(t, people, round_trip=round_trip)) for t in all_transports]
    h_opts = [(h, calculate_hotel_details(h, people, days)["hotel_cost"]) for h in all_hotels]
    r_opts = [(r, calculate_food_cost(r, people, days)) for r in all_restaurants]
    l_opts = [(l, calculate_local_transport_cost(l, days)) for l in all_local_transports]

    best_fitting = None
    best_fitting_score = None
    cheapest = None
    cheapest_total = None

    for t, tc in t_opts:
        for h, hc in h_opts:
            for r, rc in r_opts:
                for l, lc in l_opts:
                    total = round(tc + hc + rc + lc + fixed_cost, 2)
                    if cheapest_total is None or total < cheapest_total:
                        cheapest_total = total
                        cheapest = (t, h, r, l, total)
                    if total <= budget:
                        score = (
                            float(h.get("rating", 0)) + float(r.get("rating", 0)),
                            -int(t.get("priority", 99)),
                            -total,
                        )
                        if best_fitting_score is None or score > best_fitting_score:
                            best_fitting_score = score
                            best_fitting = (t, h, r, l, total)

    chosen = best_fitting or cheapest
    if not chosen:
        return None
    t, h, r, l, total = chosen
    return {
        "transport_id": t["transport_id"],
        "hotel_id": h["hotel_id"],
        "restaurant_id": r["restaurant_id"],
        "local_transport_id": l["local_transport_id"],
        "total_cost": total,
        "fits_budget": total <= budget,
    }


def build_day_wise_itinerary(
    days: int,
    source: str,
    destination: dict[str, Any],
    transport: Optional[dict[str, Any]],
    hotel: Optional[dict[str, Any]],
    restaurant: Optional[dict[str, Any]],
    selected_places: list[dict[str, Any]],
    local_transport: Optional[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Distribute selected tourist places deterministically across Day 1..Day N."""
    dest_name = destination.get("destination_name", "Destination")
    itinerary: list[dict[str, Any]] = []

    buckets: list[list[dict[str, Any]]] = [[] for _ in range(days)]
    for idx, place in enumerate(selected_places):
        buckets[idx % days].append(place)

    for day_num in range(1, days + 1):
        day_places = buckets[day_num - 1]
        activities: list[str] = []

        if day_num == 1:
            if transport:
                activities.append(
                    f"Depart from {source} via {transport['transport_type']} ({transport['operator_name']}, {transport['departure']} - {transport['arrival']})."
                )
            if hotel:
                activities.append(
                    f"Check in at {hotel['hotel_name']} ({hotel['location']})."
                )
        else:
            if hotel:
                activities.append(f"Morning start from {hotel['hotel_name']}.")

        if day_places:
            for p in day_places:
                fee_text = (
                    "Free entry"
                    if float(p.get("entry_fee", 0)) == 0
                    else f"Est. entry INR {float(p['entry_fee']):,.0f}/person"
                )
                activities.append(
                    f"Visit {p['place_name']} ({p['visit_duration']}, {fee_text}) in {p['location']}."
                )
        else:
            activities.append(
                f"Leisurely exploration around {dest_name} local markets and scenic viewpoints."
            )

        if restaurant:
            activities.append(
                f"Meals planned around {restaurant['restaurant_name']} ({restaurant['cuisine']}, INR {float(restaurant['price_per_person']):,.0f}/person/day)."
            )

        if local_transport and day_places:
            activities.append(
                f"Local commute using {local_transport['transport_type']}."
            )

        if day_num == days:
            activities.append(
                f"Check out and begin return journey back toward {source}."
            )

        itinerary.append({
            "day": day_num,
            "title": (
                f"Arrival & {dest_name} Exploration"
                if day_num == 1
                else (
                    f"Departure & Return to {source}"
                    if day_num == days
                    else f"{dest_name} Sightseeing — Day {day_num}"
                )
            ),
            "places": day_places,
            "activities": activities,
        })

    return itinerary
