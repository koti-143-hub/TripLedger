"""Main trip planning, results dashboard, selection replacement, and itinerary routes."""

from typing import Any, Optional
from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from routes import data_repo
from services.cost_engine import (
    build_day_wise_itinerary,
    compute_trip_estimate,
    select_default_three,
    select_default_transport,
)
from services.maps_service import build_map_payload, get_google_maps_route_info
from services.validator import validate_trip_inputs


main_bp = Blueprint("main", __name__)


def _assemble_plan_context(plan: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Resolve DB records and recompute deterministic costs for an active plan."""
    route = data_repo.find_route(plan["source"], plan["destination"])
    if not route:
        return None

    if "dest_description" in route and "dest_image" in route:
        destination = {
            "destination_id": route["destination_id"],
            "destination_name": route["destination_name"],
            "state": route["state"],
            "country": route["country"],
            "description": route["dest_description"],
            "best_time_to_visit": route["best_time_to_visit"],
            "latitude": route["dest_lat_ref"],
            "longitude": route["dest_lng_ref"],
            "image": route["dest_image"],
        }
    else:
        destination = data_repo.get_destination_by_id(route["destination_id"])
    if not destination:
        return None

    all_transports = data_repo.get_transports_for_route(route["route_id"])
    all_hotels = data_repo.get_hotels_for_destination(destination["destination_id"])
    all_restaurants = data_repo.get_restaurants_for_destination(destination["destination_id"])
    all_places = data_repo.get_places_for_destination(destination["destination_id"])
    all_local_transports = data_repo.get_local_transports_for_destination(destination["destination_id"])

    default_hotels = select_default_three(all_hotels, "price_per_night")
    default_restaurants = select_default_three(all_restaurants, "price_per_person")
    default_places = select_default_three(all_places, "entry_fee")

    # Resolve selected transport
    selected_transport = next(
        (t for t in all_transports if t["transport_id"] == plan.get("transport_id")),
        None,
    )
    if not selected_transport:
        selected_transport = select_default_transport(
            all_transports,
            plan["number_of_people"],
            plan.get("transport_type", ""),
        )
        if selected_transport:
            plan["transport_id"] = selected_transport["transport_id"]

    # Resolve selected hotel
    selected_hotel = next(
        (h for h in all_hotels if h["hotel_id"] == plan.get("hotel_id")),
        None,
    )
    if not selected_hotel and default_hotels:
        selected_hotel = default_hotels[0]
        plan["hotel_id"] = selected_hotel["hotel_id"]

    # Resolve selected restaurant
    selected_restaurant = next(
        (r for r in all_restaurants if r["restaurant_id"] == plan.get("restaurant_id")),
        None,
    )
    if not selected_restaurant and default_restaurants:
        selected_restaurant = default_restaurants[0]
        plan["restaurant_id"] = selected_restaurant["restaurant_id"]

    # Resolve selected local transport
    selected_local = next(
        (l for l in all_local_transports if l["local_transport_id"] == plan.get("local_transport_id")),
        None,
    )
    if not selected_local and all_local_transports:
        selected_local = all_local_transports[0]
        plan["local_transport_id"] = selected_local["local_transport_id"]

    # Resolve selected places (default 3 if unset)
    place_map = {p["place_id"]: p for p in all_places}
    requested_place_ids = plan.get("place_ids")
    if requested_place_ids:
        selected_places = [place_map[pid] for pid in requested_place_ids if pid in place_map]
    else:
        selected_places = []
    if not selected_places and default_places:
        selected_places = default_places
        plan["place_ids"] = [p["place_id"] for p in selected_places]

    estimate = compute_trip_estimate(
        people=plan["number_of_people"],
        days=plan["number_of_days"],
        budget=plan["budget"],
        transport=selected_transport,
        hotel=selected_hotel,
        restaurant=selected_restaurant,
        selected_places=selected_places,
        local_transport=selected_local,
        all_transports=all_transports,
        all_hotels=all_hotels,
        all_restaurants=all_restaurants,
        all_local_transports=all_local_transports,
        round_trip=bool(plan.get("round_trip", False)),
    )

    itinerary = build_day_wise_itinerary(
        days=plan["number_of_days"],
        source=route["source"],
        destination=destination,
        transport=selected_transport,
        hotel=selected_hotel,
        restaurant=selected_restaurant,
        selected_places=selected_places,
        local_transport=selected_local,
    )

    api_key = current_app.config.get("GOOGLE_MAPS_API_KEY", "")
    map_payload = build_map_payload(
        route=route,
        destination=destination,
        hotel=selected_hotel,
        restaurant=selected_restaurant,
        places=selected_places,
        api_key=api_key,
    )

    # Ensure displayed 3-card hotel/restaurant/place panels highlight current selection even if chosen from View All
    displayed_hotels = list(default_hotels)
    if selected_hotel and all(h["hotel_id"] != selected_hotel["hotel_id"] for h in displayed_hotels):
        displayed_hotels = [selected_hotel] + displayed_hotels[:2]

    displayed_restaurants = list(default_restaurants)
    if selected_restaurant and all(r["restaurant_id"] != selected_restaurant["restaurant_id"] for r in displayed_restaurants):
        displayed_restaurants = [selected_restaurant] + displayed_restaurants[:2]

    return {
        "plan": plan,
        "route": route,
        "destination": destination,
        "all_transports": all_transports,
        "all_hotels": all_hotels,
        "all_restaurants": all_restaurants,
        "all_places": all_places,
        "all_local_transports": all_local_transports,
        "default_hotels": displayed_hotels,
        "default_restaurants": displayed_restaurants,
        "default_places": default_places,
        "selected_transport": selected_transport,
        "selected_hotel": selected_hotel,
        "selected_restaurant": selected_restaurant,
        "selected_local": selected_local,
        "selected_places": selected_places,
        "breakdown": estimate["breakdown"],
        "alternatives": estimate["alternatives"],
        "auto_fit": estimate.get("auto_fit"),
        "itinerary": itinerary,
        "map_payload": map_payload,
        "google_maps_api_key": api_key,
    }


@main_bp.route("/")
def index():
    destinations = data_repo.get_popular_destinations(6)
    sources = data_repo.get_all_sources()
    route_destinations = data_repo.get_all_route_destinations()
    routes_summary = data_repo.get_all_routes_summary()
    return render_template(
        "index.html",
        destinations=destinations,
        sources=sources,
        route_destinations=route_destinations,
        routes_summary=routes_summary,
        form_data={},
    )


@main_bp.route("/plan", methods=["GET", "POST"])
def plan_trip():
    raw_data = request.form.to_dict() if request.method == "POST" else request.args.to_dict()
    if not raw_data:
        return redirect(url_for("main.index"))

    cleaned, errors = validate_trip_inputs(raw_data)
    if errors:
        for err in errors:
            flash(err, "danger")
        return render_template(
            "index.html",
            destinations=data_repo.get_popular_destinations(6),
            sources=data_repo.get_all_sources(),
            route_destinations=data_repo.get_all_route_destinations(),
            routes_summary=data_repo.get_all_routes_summary(),
            form_data=raw_data,
        ), 400

    route = data_repo.find_route(cleaned["source"], cleaned["destination"])
    if not route:
        available = data_repo.get_all_routes_summary()
        matching_dest = [r["source"] for r in available if r["destination"].lower() == cleaned["destination"].lower()]
        hint = (
            f" Available origin cities for {cleaned['destination']} include: {', '.join(matching_dest)}."
            if matching_dest
            else " Please choose one of the supported Indian routes listed below."
        )
        flash(
            f"No stored reference route was found from {cleaned['source']} to {cleaned['destination']}.{hint}",
            "warning",
        )
        return render_template(
            "index.html",
            destinations=data_repo.get_popular_destinations(6),
            sources=data_repo.get_all_sources(),
            route_destinations=data_repo.get_all_route_destinations(),
            routes_summary=available,
            form_data=raw_data,
        ), 404

    # Initialize deterministic default selections in session
    all_transports = data_repo.get_transports_for_route(route["route_id"])
    default_transport = select_default_transport(
        all_transports,
        cleaned["number_of_people"],
        cleaned.get("transport_type", ""),
    )
    default_hotels = select_default_three(
        data_repo.get_hotels_for_destination(route["destination_id"]),
        "price_per_night",
    )
    default_restaurants = select_default_three(
        data_repo.get_restaurants_for_destination(route["destination_id"]),
        "price_per_person",
    )
    default_places = select_default_three(
        data_repo.get_places_for_destination(route["destination_id"]),
        "entry_fee",
    )
    local_transports = data_repo.get_local_transports_for_destination(route["destination_id"])

    round_trip_raw = str(raw_data.get("round_trip", "")).strip().lower()
    round_trip = round_trip_raw in {"1", "true", "on", "yes"}

    session["active_plan"] = {
        "source": route["source"],
        "destination": route["destination"],
        "destination_id": route["destination_id"],
        "route_id": route["route_id"],
        "number_of_people": cleaned["number_of_people"],
        "number_of_days": cleaned["number_of_days"],
        "budget": cleaned["budget"],
        "transport_type": cleaned.get("transport_type", ""),
        "round_trip": round_trip,
        "transport_id": default_transport["transport_id"] if default_transport else None,
        "hotel_id": default_hotels[0]["hotel_id"] if default_hotels else None,
        "restaurant_id": default_restaurants[0]["restaurant_id"] if default_restaurants else None,
        "local_transport_id": local_transports[0]["local_transport_id"] if local_transports else None,
        "place_ids": [p["place_id"] for p in default_places],
    }
    session.modified = True
    return redirect(url_for("main.results"))


@main_bp.route("/results")
def results():
    plan = session.get("active_plan")
    if not plan:
        flash("Please enter your trip details to generate a budget-friendly plan.", "info")
        return redirect(url_for("main.index"))

    ctx = _assemble_plan_context(plan)
    if not ctx:
        session.pop("active_plan", None)
        flash("The selected route or destination data is no longer available in the database.", "warning")
        return redirect(url_for("main.index"))

    session["active_plan"] = ctx["plan"]
    session.modified = True

    live_distance_info = get_google_maps_route_info(ctx["route"]["source"], ctx["route"]["destination"])
    return render_template("results.html", live_distance_info=live_distance_info, **ctx)


def _apply_recalculation(plan: dict[str, Any], payload: Any, place_ids_list: list[str] | None = None) -> list[str]:
    """Mutate active plan dictionary with requested component updates. Returns any validation errors."""
    errors: list[str] = []

    if any(k in payload for k in ("number_of_people", "number_of_days", "budget")):
        candidate = {
            "source": plan["source"],
            "destination": plan["destination"],
            "number_of_people": payload.get("number_of_people", plan["number_of_people"]),
            "number_of_days": payload.get("number_of_days", plan["number_of_days"]),
            "budget": payload.get("budget", plan["budget"]),
        }
        cleaned, param_errors = validate_trip_inputs(candidate)
        if param_errors:
            errors.extend(param_errors)
        else:
            plan["number_of_people"] = cleaned["number_of_people"]
            plan["number_of_days"] = cleaned["number_of_days"]
            plan["budget"] = cleaned["budget"]

    if "round_trip" in payload:
        rt_val = payload.get("round_trip")
        if isinstance(rt_val, bool):
            plan["round_trip"] = rt_val
        else:
            plan["round_trip"] = str(rt_val).strip().lower() in {"1", "true", "on", "yes"}

    if str(payload.get("auto_fit", "")).strip().lower() in {"1", "true", "yes"} or payload.get("auto_fit") is True:
        ctx_before = _assemble_plan_context(plan)
        if ctx_before and ctx_before.get("auto_fit"):
            fit = ctx_before["auto_fit"]
            plan["transport_id"] = fit["transport_id"]
            plan["hotel_id"] = fit["hotel_id"]
            plan["restaurant_id"] = fit["restaurant_id"]
            plan["local_transport_id"] = fit["local_transport_id"]
            return errors

    if "transport_id" in payload and payload["transport_id"]:
        try:
            plan["transport_id"] = int(payload["transport_id"])
        except (TypeError, ValueError):
            pass

    if "hotel_id" in payload and payload["hotel_id"]:
        try:
            plan["hotel_id"] = int(payload["hotel_id"])
        except (TypeError, ValueError):
            pass

    if "restaurant_id" in payload and payload["restaurant_id"]:
        try:
            plan["restaurant_id"] = int(payload["restaurant_id"])
        except (TypeError, ValueError):
            pass

    if "local_transport_id" in payload and payload["local_transport_id"]:
        try:
            plan["local_transport_id"] = int(payload["local_transport_id"])
        except (TypeError, ValueError):
            pass

    if "replace_place_id" in payload and "new_place_id" in payload:
        try:
            old_pid = int(payload["replace_place_id"])
            new_pid = int(payload["new_place_id"])
            current_ids = list(plan.get("place_ids", []))
            if old_pid in current_ids:
                idx = current_ids.index(old_pid)
                if new_pid not in current_ids:
                    current_ids[idx] = new_pid
                else:
                    current_ids.pop(idx)
            elif new_pid not in current_ids:
                current_ids.append(new_pid)
            plan["place_ids"] = current_ids
        except (TypeError, ValueError):
            pass
    elif isinstance(payload.get("place_ids"), list):
        valid_ids = []
        for pid in payload["place_ids"]:
            try:
                val = int(pid)
                if val not in valid_ids:
                    valid_ids.append(val)
            except (TypeError, ValueError):
                continue
        if valid_ids:
            plan["place_ids"] = valid_ids
    elif place_ids_list:
        valid_ids = []
        for pid in place_ids_list:
            try:
                val = int(pid)
                if val not in valid_ids:
                    valid_ids.append(val)
            except (TypeError, ValueError):
                continue
        if valid_ids:
            plan["place_ids"] = valid_ids

    return errors


@main_bp.route("/recalculate", methods=["POST"])
def recalculate():
    plan = session.get("active_plan")
    if not plan:
        flash("Your trip session expired. Please generate a trip plan again.", "warning")
        return redirect(url_for("main.index"))

    errs = _apply_recalculation(plan, request.form, request.form.getlist("place_ids"))
    if errs:
        for err in errs:
            flash(err, "danger")
        return redirect(url_for("main.results"))

    ctx = _assemble_plan_context(plan)
    if not ctx:
        flash("Destination records could not be found.", "warning")
        return redirect(url_for("main.index"))

    session["active_plan"] = ctx["plan"]
    session.modified = True
    flash("Trip plan and cost estimate recalculated.", "success")
    return redirect(url_for("main.results"))


@main_bp.route("/api/recalculate", methods=["POST"])
def api_recalculate():
    plan = session.get("active_plan")
    if not plan:
        return jsonify({"error": "No active trip plan in session."}), 400

    payload = request.get_json(silent=True) or request.form
    errs = _apply_recalculation(plan, payload)
    if errs:
        return jsonify({"error": errs[0], "errors": errs}), 400

    ctx = _assemble_plan_context(plan)
    if not ctx:
        return jsonify({"error": "Destination records not found."}), 404

    session["active_plan"] = ctx["plan"]
    session.modified = True

    return jsonify({
        "plan": ctx["plan"],
        "breakdown": ctx["breakdown"],
        "alternatives": ctx["alternatives"],
        "auto_fit": ctx.get("auto_fit"),
        "all_transports": ctx["all_transports"],
        "all_local_transports": ctx["all_local_transports"],
        "default_hotels": ctx["default_hotels"],
        "default_restaurants": ctx["default_restaurants"],
        "selected_transport": ctx["selected_transport"],
        "selected_hotel": ctx["selected_hotel"],
        "selected_restaurant": ctx["selected_restaurant"],
        "selected_local": ctx["selected_local"],
        "selected_places": ctx["selected_places"],
        "itinerary": ctx["itinerary"],
        "map_payload": ctx["map_payload"],
    })


@main_bp.route("/hotels")
def hotels_list():
    plan = session.get("active_plan")
    dest_id = request.args.get("destination_id", type=int) or (plan["destination_id"] if plan else None)
    if not dest_id:
        flash("Select a destination first to browse hotels.", "info")
        return redirect(url_for("main.index"))

    destination = data_repo.get_destination_by_id(dest_id)
    if not destination:
        flash("Destination not found.", "warning")
        return redirect(url_for("main.index"))

    hotels = data_repo.get_hotels_for_destination(dest_id)
    people = plan["number_of_people"] if plan else 2
    days = plan["number_of_days"] if plan else 3
    return render_template(
        "hotels.html",
        destination=destination,
        hotels=hotels,
        plan=plan,
        people=people,
        days=days,
        nights=max(1, days - 1),
    )


@main_bp.route("/restaurants")
def restaurants_list():
    plan = session.get("active_plan")
    dest_id = request.args.get("destination_id", type=int) or (plan["destination_id"] if plan else None)
    if not dest_id:
        flash("Select a destination first to browse restaurants.", "info")
        return redirect(url_for("main.index"))

    destination = data_repo.get_destination_by_id(dest_id)
    if not destination:
        flash("Destination not found.", "warning")
        return redirect(url_for("main.index"))

    restaurants = data_repo.get_restaurants_for_destination(dest_id)
    people = plan["number_of_people"] if plan else 2
    days = plan["number_of_days"] if plan else 3
    return render_template(
        "restaurants.html",
        destination=destination,
        restaurants=restaurants,
        plan=plan,
        people=people,
        days=days,
    )


@main_bp.route("/places")
def places_list():
    plan = session.get("active_plan")
    dest_id = request.args.get("destination_id", type=int) or (plan["destination_id"] if plan else None)
    if not dest_id:
        flash("Select a destination first to browse tourist attractions.", "info")
        return redirect(url_for("main.index"))

    destination = data_repo.get_destination_by_id(dest_id)
    if not destination:
        flash("Destination not found.", "warning")
        return redirect(url_for("main.index"))

    places = data_repo.get_places_for_destination(dest_id)
    replace_id = request.args.get("replace_id", type=int)
    selected_ids = plan.get("place_ids", []) if plan else []
    people = plan["number_of_people"] if plan else 2
    return render_template(
        "places.html",
        destination=destination,
        places=places,
        plan=plan,
        replace_id=replace_id,
        selected_ids=selected_ids,
        people=people,
    )


@main_bp.route("/trip-plan")
def trip_plan():
    plan = session.get("active_plan")
    if not plan:
        flash("Please create a trip plan first.", "info")
        return redirect(url_for("main.index"))

    ctx = _assemble_plan_context(plan)
    if not ctx:
        flash("Unable to load trip plan records.", "warning")
        return redirect(url_for("main.index"))

    return render_template("trip_plan.html", saved_trip=None, **ctx)
