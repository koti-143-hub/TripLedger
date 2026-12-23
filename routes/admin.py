"""Protected Admin Dashboard routes for managing travel reference data."""

from functools import wraps
from flask import Blueprint, Response, flash, redirect, render_template, request, session, url_for
from mysql.connector import Error as MySQLError

from db import execute_write, fetch_all
from routes.data_repo import invalidate_catalog_cache
from services.csv_importer import EXPORTABLE_TABLES, export_table_csv
from services.validator import parse_positive_float, parse_positive_int, sanitize_image_path


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.after_request
def invalidate_cache_on_write(response):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        invalidate_catalog_cache()
    return response


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in with an administrator account.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        if session.get("user_role") != "admin":
            flash("Administrator privileges are required to access this area.", "danger")
            return (
                render_template(
                    "error.html",
                    code=403,
                    title="Administrator Access Required",
                    message="Your account does not have administrator privileges to manage reference data.",
                ),
                403,
            )
        return view(*args, **kwargs)
    return wrapped


@admin_bp.route("/")
@admin_required
def dashboard():
    active_tab = request.args.get("tab", "destinations")
    destinations = fetch_all("SELECT * FROM destinations ORDER BY destination_id ASC")
    routes = fetch_all(
        """
        SELECT r.*, d.destination_name
        FROM routes r
        JOIN destinations d ON r.destination_id = d.destination_id
        ORDER BY r.route_id ASC
        """
    )
    transports = fetch_all(
        """
        SELECT t.*, r.source, r.destination
        FROM transportation t
        JOIN routes r ON t.route_id = r.route_id
        ORDER BY t.route_id ASC, t.transport_type ASC, t.priority ASC
        """
    )
    hotels = fetch_all(
        """
        SELECT h.*, d.destination_name
        FROM hotels h
        JOIN destinations d ON h.destination_id = d.destination_id
        ORDER BY h.destination_id ASC, h.priority ASC
        """
    )
    restaurants = fetch_all(
        """
        SELECT res.*, d.destination_name
        FROM restaurants res
        JOIN destinations d ON res.destination_id = d.destination_id
        ORDER BY res.destination_id ASC, res.priority ASC
        """
    )
    places = fetch_all(
        """
        SELECT p.*, d.destination_name
        FROM tourist_places p
        JOIN destinations d ON p.destination_id = d.destination_id
        ORDER BY p.destination_id ASC, p.priority ASC
        """
    )
    local_transports = fetch_all(
        """
        SELECT l.*, d.destination_name
        FROM local_transport l
        JOIN destinations d ON l.destination_id = d.destination_id
        ORDER BY l.destination_id ASC, l.priority ASC
        """
    )

    return render_template(
        "admin/dashboard.html",
        active_tab=active_tab,
        destinations=destinations,
        routes=routes,
        transports=transports,
        hotels=hotels,
        restaurants=restaurants,
        places=places,
        local_transports=local_transports,
        export_tables=list(EXPORTABLE_TABLES.keys()),
    )


@admin_bp.route("/destinations/add", methods=["POST"])
@admin_required
def add_destination():
    name = request.form.get("destination_name", "").strip()
    state = request.form.get("state", "").strip()
    country = request.form.get("country", "India").strip() or "India"
    description = request.form.get("description", "").strip()
    best_time = request.form.get("best_time_to_visit", "").strip()
    image = sanitize_image_path(request.form.get("image", ""), "/static/images/dest-goa.jpg")
    lat, lat_err = parse_positive_float(request.form.get("latitude"), "Latitude", allow_zero=True)
    lng, lng_err = parse_positive_float(request.form.get("longitude"), "Longitude", allow_zero=True)

    if not name or not state or not description or not best_time or lat_err or lng_err:
        flash("Please provide valid destination details and coordinates.", "danger")
        return redirect(url_for("admin.dashboard", tab="destinations"))

    try:
        execute_write(
            """
            INSERT INTO destinations (destination_name, state, country, description, best_time_to_visit, latitude, longitude, image)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (name, state, country, description, best_time, lat, lng, image),
        )
        flash(f"Destination '{name}' added.", "success")
    except MySQLError as exc:
        flash(f"Could not add destination: {exc.msg}", "danger")
    return redirect(url_for("admin.dashboard", tab="destinations"))


@admin_bp.route("/destinations/<int:destination_id>/delete", methods=["POST"])
@admin_required
def delete_destination(destination_id: int):
    execute_write("DELETE FROM destinations WHERE destination_id = %s", (destination_id,))
    flash("Destination removed.", "info")
    return redirect(url_for("admin.dashboard", tab="destinations"))


@admin_bp.route("/routes/add", methods=["POST"])
@admin_required
def add_route():
    source = request.form.get("source", "").strip()
    destination_id, d_err = parse_positive_int(request.form.get("destination_id"), "Destination")
    distance, dist_err = parse_positive_int(request.form.get("distance"), "Distance")
    est_duration = request.form.get("estimated_duration", "").strip()
    src_lat, slat_err = parse_positive_float(request.form.get("source_lat"), "Source Latitude", allow_zero=True)
    src_lng, slng_err = parse_positive_float(request.form.get("source_lng"), "Source Longitude", allow_zero=True)

    if not source or not est_duration or d_err or dist_err or slat_err or slng_err:
        flash("Please fill in all route fields with valid values.", "danger")
        return redirect(url_for("admin.dashboard", tab="routes"))

    dest_rows = fetch_all("SELECT destination_name, latitude, longitude FROM destinations WHERE destination_id = %s", (destination_id,))
    if not dest_rows:
        flash("Selected destination does not exist.", "danger")
        return redirect(url_for("admin.dashboard", tab="routes"))

    dest = dest_rows[0]
    try:
        execute_write(
            """
            INSERT INTO routes (source, destination, destination_id, distance, estimated_duration, source_lat, source_lng, dest_lat, dest_lng)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (source, dest["destination_name"], destination_id, distance, est_duration, src_lat, src_lng, dest["latitude"], dest["longitude"]),
        )
        flash(f"Route {source} -> {dest['destination_name']} added.", "success")
    except MySQLError as exc:
        flash(f"Could not add route: {exc.msg}", "danger")
    return redirect(url_for("admin.dashboard", tab="routes"))


@admin_bp.route("/routes/<int:route_id>/delete", methods=["POST"])
@admin_required
def delete_route(route_id: int):
    execute_write("DELETE FROM routes WHERE route_id = %s", (route_id,))
    flash("Route deleted.", "info")
    return redirect(url_for("admin.dashboard", tab="routes"))


@admin_bp.route("/transportation/add", methods=["POST"])
@admin_required
def add_transport():
    route_id, r_err = parse_positive_int(request.form.get("route_id"), "Route")
    t_type = request.form.get("transport_type", "").strip()
    operator = request.form.get("operator_name", "").strip()
    departure = request.form.get("departure", "").strip()
    arrival = request.form.get("arrival", "").strip()
    duration = request.form.get("duration", "").strip()
    ppp, p1_err = parse_positive_float(request.form.get("price_per_person", 0), "Price per person", allow_zero=True)
    ppv, p2_err = parse_positive_float(request.form.get("price_per_vehicle", 0), "Price per vehicle", allow_zero=True)
    priority, pr_err = parse_positive_int(request.form.get("priority", 1), "Priority")

    if r_err or t_type not in {"Train", "Bus", "Car"} or not operator or not departure or not arrival or not duration or p1_err or p2_err or pr_err:
        flash("Please provide valid transportation fields.", "danger")
        return redirect(url_for("admin.dashboard", tab="transportation"))

    try:
        execute_write(
            """
            INSERT INTO transportation (route_id, transport_type, operator_name, departure, arrival, duration, price_per_person, price_per_vehicle, priority)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (route_id, t_type, operator, departure, arrival, duration, ppp, ppv, priority),
        )
        flash(f"Added {t_type} option '{operator}'.", "success")
    except MySQLError as exc:
        flash(f"Could not add transportation: {exc.msg}", "danger")
    return redirect(url_for("admin.dashboard", tab="transportation"))


@admin_bp.route("/transportation/<int:transport_id>/price", methods=["POST"])
@admin_required
def update_transport_price(transport_id: int):
    ppp, p1_err = parse_positive_float(request.form.get("price_per_person", 0), "Price per person", allow_zero=True)
    ppv, p2_err = parse_positive_float(request.form.get("price_per_vehicle", 0), "Price per vehicle", allow_zero=True)
    if p1_err or p2_err:
        flash(p1_err or p2_err, "danger")
    else:
        execute_write(
            "UPDATE transportation SET price_per_person = %s, price_per_vehicle = %s WHERE transport_id = %s",
            (ppp, ppv, transport_id),
        )
        flash("Reference transport fare updated.", "success")
    return redirect(url_for("admin.dashboard", tab="transportation"))


@admin_bp.route("/transportation/<int:transport_id>/delete", methods=["POST"])
@admin_required
def delete_transport(transport_id: int):
    execute_write("DELETE FROM transportation WHERE transport_id = %s", (transport_id,))
    flash("Transportation record deleted.", "info")
    return redirect(url_for("admin.dashboard", tab="transportation"))


@admin_bp.route("/hotels/add", methods=["POST"])
@admin_required
def add_hotel():
    destination_id, d_err = parse_positive_int(request.form.get("destination_id"), "Destination")
    name = request.form.get("hotel_name", "").strip()
    category = request.form.get("category", "").strip()
    price, pr_err = parse_positive_float(request.form.get("price_per_night"), "Price per night")
    ppr, ppr_err = parse_positive_int(request.form.get("persons_per_room", 2), "Persons per room")
    rating, rt_err = parse_positive_float(request.form.get("rating", 4.2), "Rating")
    location = request.form.get("location", "").strip()
    facilities = request.form.get("facilities", "").strip()
    contact = request.form.get("contact", "").strip()
    priority, pri_err = parse_positive_int(request.form.get("priority", 4), "Priority")
    lat, lat_err = parse_positive_float(request.form.get("latitude", 15.5), "Latitude", allow_zero=True)
    lng, lng_err = parse_positive_float(request.form.get("longitude", 73.8), "Longitude", allow_zero=True)

    if any([d_err, pr_err, ppr_err, rt_err, pri_err, lat_err, lng_err]) or not name or not category or not location:
        flash("Please provide valid hotel details.", "danger")
        return redirect(url_for("admin.dashboard", tab="hotels"))

    try:
        execute_write(
            """
            INSERT INTO hotels (destination_id, hotel_name, category, price_per_night, persons_per_room, rating, location, facilities, contact, priority, latitude, longitude, image)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, '/static/images/hotels/hotel_8.jpg')
            """,
            (destination_id, name, category, price, ppr, min(5.0, rating), location, facilities or "Wi-Fi, AC", contact or "+91-000-000000", priority, lat, lng),
        )
        flash(f"Hotel '{name}' added.", "success")
    except MySQLError as exc:
        flash(f"Could not add hotel: {exc.msg}", "danger")
    return redirect(url_for("admin.dashboard", tab="hotels"))


@admin_bp.route("/hotels/<int:hotel_id>/price", methods=["POST"])
@admin_required
def update_hotel_price(hotel_id: int):
    price, err = parse_positive_float(request.form.get("price_per_night"), "Price per night")
    priority, p_err = parse_positive_int(request.form.get("priority", 1), "Priority")
    if err or p_err:
        flash(err or p_err, "danger")
    else:
        execute_write(
            "UPDATE hotels SET price_per_night = %s, priority = %s WHERE hotel_id = %s",
            (price, priority, hotel_id),
        )
        flash("Hotel reference price updated.", "success")
    return redirect(url_for("admin.dashboard", tab="hotels"))


@admin_bp.route("/hotels/<int:hotel_id>/delete", methods=["POST"])
@admin_required
def delete_hotel(hotel_id: int):
    execute_write("DELETE FROM hotels WHERE hotel_id = %s", (hotel_id,))
    flash("Hotel deleted.", "info")
    return redirect(url_for("admin.dashboard", tab="hotels"))


@admin_bp.route("/restaurants/add", methods=["POST"])
@admin_required
def add_restaurant():
    destination_id, d_err = parse_positive_int(request.form.get("destination_id"), "Destination")
    name = request.form.get("restaurant_name", "").strip()
    cuisine = request.form.get("cuisine", "").strip()
    meal_type = request.form.get("meal_type", "").strip()
    price, pr_err = parse_positive_float(request.form.get("price_per_person"), "Price per person")
    rating, rt_err = parse_positive_float(request.form.get("rating", 4.3), "Rating")
    location = request.form.get("location", "").strip()
    priority, pri_err = parse_positive_int(request.form.get("priority", 4), "Priority")
    lat, lat_err = parse_positive_float(request.form.get("latitude", 15.5), "Latitude", allow_zero=True)
    lng, lng_err = parse_positive_float(request.form.get("longitude", 73.8), "Longitude", allow_zero=True)

    if any([d_err, pr_err, rt_err, pri_err, lat_err, lng_err]) or not name or not cuisine or not meal_type or not location:
        flash("Please provide valid restaurant details.", "danger")
        return redirect(url_for("admin.dashboard", tab="restaurants"))

    try:
        execute_write(
            """
            INSERT INTO restaurants (destination_id, restaurant_name, cuisine, meal_type, price_per_person, rating, location, priority, latitude, longitude, image)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, '/static/images/restaurants/food_2.jpg')
            """,
            (destination_id, name, cuisine, meal_type, price, min(5.0, rating), location, priority, lat, lng),
        )
        flash(f"Restaurant '{name}' added.", "success")
    except MySQLError as exc:
        flash(f"Could not add restaurant: {exc.msg}", "danger")
    return redirect(url_for("admin.dashboard", tab="restaurants"))


@admin_bp.route("/restaurants/<int:restaurant_id>/price", methods=["POST"])
@admin_required
def update_restaurant_price(restaurant_id: int):
    price, err = parse_positive_float(request.form.get("price_per_person"), "Price per person")
    priority, p_err = parse_positive_int(request.form.get("priority", 1), "Priority")
    if err or p_err:
        flash(err or p_err, "danger")
    else:
        execute_write(
            "UPDATE restaurants SET price_per_person = %s, priority = %s WHERE restaurant_id = %s",
            (price, priority, restaurant_id),
        )
        flash("Restaurant reference price updated.", "success")
    return redirect(url_for("admin.dashboard", tab="restaurants"))


@admin_bp.route("/restaurants/<int:restaurant_id>/delete", methods=["POST"])
@admin_required
def delete_restaurant(restaurant_id: int):
    execute_write("DELETE FROM restaurants WHERE restaurant_id = %s", (restaurant_id,))
    flash("Restaurant deleted.", "info")
    return redirect(url_for("admin.dashboard", tab="restaurants"))


@admin_bp.route("/places/add", methods=["POST"])
@admin_required
def add_place():
    destination_id, d_err = parse_positive_int(request.form.get("destination_id"), "Destination")
    name = request.form.get("place_name", "").strip()
    category = request.form.get("category", "").strip()
    entry_fee, fee_err = parse_positive_float(request.form.get("entry_fee", 0), "Entry fee", allow_zero=True)
    duration = request.form.get("visit_duration", "").strip()
    rating, rt_err = parse_positive_float(request.form.get("rating", 4.4), "Rating")
    location = request.form.get("location", "").strip()
    priority, pri_err = parse_positive_int(request.form.get("priority", 4), "Priority")
    description = request.form.get("description", "").strip()
    lat, lat_err = parse_positive_float(request.form.get("latitude", 15.5), "Latitude", allow_zero=True)
    lng, lng_err = parse_positive_float(request.form.get("longitude", 73.8), "Longitude", allow_zero=True)

    if any([d_err, fee_err, rt_err, pri_err, lat_err, lng_err]) or not name or not category or not duration or not location:
        flash("Please provide valid tourist attraction details.", "danger")
        return redirect(url_for("admin.dashboard", tab="places"))

    try:
        execute_write(
            """
            INSERT INTO tourist_places (destination_id, place_name, category, entry_fee, visit_duration, rating, location, priority, latitude, longitude, image, description)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, '/static/images/places/place_1.jpg', %s)
            """,
            (destination_id, name, category, entry_fee, duration, min(5.0, rating), location, priority, lat, lng, description or f"Popular {category} in {location}."),
        )
        flash(f"Tourist attraction '{name}' added.", "success")
    except MySQLError as exc:
        flash(f"Could not add tourist attraction: {exc.msg}", "danger")
    return redirect(url_for("admin.dashboard", tab="places"))


@admin_bp.route("/places/<int:place_id>/price", methods=["POST"])
@admin_required
def update_place_price(place_id: int):
    fee, err = parse_positive_float(request.form.get("entry_fee", 0), "Entry fee", allow_zero=True)
    priority, p_err = parse_positive_int(request.form.get("priority", 1), "Priority")
    if err or p_err:
        flash(err or p_err, "danger")
    else:
        execute_write(
            "UPDATE tourist_places SET entry_fee = %s, priority = %s WHERE place_id = %s",
            (fee, priority, place_id),
        )
        flash("Tourist attraction entry fee updated.", "success")
    return redirect(url_for("admin.dashboard", tab="places"))


@admin_bp.route("/places/<int:place_id>/delete", methods=["POST"])
@admin_required
def delete_place(place_id: int):
    execute_write("DELETE FROM tourist_places WHERE place_id = %s", (place_id,))
    flash("Tourist attraction deleted.", "info")
    return redirect(url_for("admin.dashboard", tab="places"))


@admin_bp.route("/local-transport/add", methods=["POST"])
@admin_required
def add_local_transport():
    destination_id, d_err = parse_positive_int(request.form.get("destination_id"), "Destination")
    t_type = request.form.get("transport_type", "").strip()
    min_fare, m_err = parse_positive_float(request.form.get("minimum_fare"), "Minimum fare", allow_zero=True)
    per_km, k_err = parse_positive_float(request.form.get("per_km_charge"), "Per km charge", allow_zero=True)
    priority, p_err = parse_positive_int(request.form.get("priority", 1), "Priority")

    if any([d_err, m_err, k_err, p_err]) or not t_type:
        flash("Please provide valid local transport fields.", "danger")
        return redirect(url_for("admin.dashboard", tab="local_transport"))

    try:
        execute_write(
            """
            INSERT INTO local_transport (destination_id, transport_type, minimum_fare, per_km_charge, priority)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (destination_id, t_type, min_fare, per_km, priority),
        )
        flash(f"Local transport '{t_type}' added.", "success")
    except MySQLError as exc:
        flash(f"Could not add local transport: {exc.msg}", "danger")
    return redirect(url_for("admin.dashboard", tab="local_transport"))


@admin_bp.route("/local-transport/<int:local_transport_id>/price", methods=["POST"])
@admin_required
def update_local_transport_price(local_transport_id: int):
    min_fare, m_err = parse_positive_float(request.form.get("minimum_fare"), "Minimum fare", allow_zero=True)
    per_km, k_err = parse_positive_float(request.form.get("per_km_charge"), "Per km charge", allow_zero=True)
    if m_err or k_err:
        flash(m_err or k_err, "danger")
    else:
        execute_write(
            "UPDATE local_transport SET minimum_fare = %s, per_km_charge = %s WHERE local_transport_id = %s",
            (min_fare, per_km, local_transport_id),
        )
        flash("Local transport reference rates updated.", "success")
    return redirect(url_for("admin.dashboard", tab="local_transport"))


@admin_bp.route("/local-transport/<int:local_transport_id>/delete", methods=["POST"])
@admin_required
def delete_local_transport(local_transport_id: int):
    execute_write("DELETE FROM local_transport WHERE local_transport_id = %s", (local_transport_id,))
    flash("Local transport option deleted.", "info")
    return redirect(url_for("admin.dashboard", tab="local_transport"))


@admin_bp.route("/export/<table_name>")
@admin_required
def export_csv(table_name: str):
    try:
        csv_data = export_table_csv(table_name)
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("admin.dashboard"))
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=budgettrip_{table_name}.csv"},
    )
