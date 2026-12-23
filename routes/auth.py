"""User authentication and saved trips management routes."""

from functools import wraps
import secrets
from urllib.parse import urlparse
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from mysql.connector import Error as MySQLError
from werkzeug.security import check_password_hash, generate_password_hash

from db import execute_write, fetch_one
from routes import data_repo
from routes.main import _assemble_plan_context
from services.rate_limiter import is_rate_limited
from services.validator import validate_registration


auth_bp = Blueprint("auth", __name__)


def _is_safe_redirect(target: str | None) -> bool:
    if not target:
        return False
    if not target.startswith("/") or target.startswith("//") or target.startswith("/\\"):
        return False
    parsed = urlparse(target)
    return parsed.scheme == "" and parsed.netloc == ""


def _client_ip() -> str:
    fwd = request.headers.get("X-Forwarded-For", "")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.remote_addr or "unknown"


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to access your saved trips and account features.", "info")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("auth.my_trips"))

    if request.method == "POST":
        if (not current_app.config.get("TESTING") or current_app.config.get("RATE_LIMIT_ENABLED")) and is_rate_limited(f"reg:{_client_ip()}", max_requests=10, window_seconds=300):
            flash("Too many registration attempts. Please wait a few minutes and try again.", "danger")
            return render_template("auth/register.html", form_data=request.form), 429

        cleaned, errors = validate_registration(request.form)
        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("auth/register.html", form_data=request.form), 400

        existing = fetch_one("SELECT user_id FROM users WHERE email = %s", (cleaned["email"],))
        if existing:
            flash("An account with that email address already exists. Please log in.", "warning")
            return render_template("auth/register.html", form_data=request.form), 409

        password_hash = generate_password_hash(cleaned["password"], method="pbkdf2:sha256")
        try:
            user_id = execute_write(
                "INSERT INTO users (name, email, password, phone, role) VALUES (%s, %s, %s, %s, 'user')",
                (cleaned["name"], cleaned["email"], password_hash, cleaned["phone"]),
            )
        except MySQLError as exc:
            if getattr(exc, "errno", None) == 1062:
                flash("An account with that email address already exists. Please log in.", "warning")
                return render_template("auth/register.html", form_data=request.form), 409
            flash("Unable to complete registration right now. Please try again.", "danger")
            return render_template("auth/register.html", form_data=request.form), 500
        session["_csrf_token"] = secrets.token_urlsafe(32)
        session["user_id"] = user_id
        session["user_name"] = cleaned["name"]
        session["user_email"] = cleaned["email"]
        session["user_role"] = "user"
        flash("Account created successfully. Welcome to Tripora!", "success")
        return redirect(url_for("main.results") if session.get("active_plan") else url_for("main.index"))

    return render_template("auth/register.html", form_data={})


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("auth.my_trips"))

    if request.method == "POST":
        if (not current_app.config.get("TESTING") or current_app.config.get("RATE_LIMIT_ENABLED")) and is_rate_limited(f"login:{_client_ip()}", max_requests=15, window_seconds=300):
            flash("Too many login attempts. Please wait a few minutes before trying again.", "danger")
            return render_template("auth/login.html", email=request.form.get("email", "")), 429

        email = str(request.form.get("email", "")).strip().lower()
        password = str(request.form.get("password", ""))
        if not email or not password:
            flash("Please enter both email and password.", "danger")
            return render_template("auth/login.html", email=email), 400

        user = fetch_one("SELECT * FROM users WHERE email = %s", (email,))
        if not user or not check_password_hash(user["password"], password):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html", email=email), 401

        session["_csrf_token"] = secrets.token_urlsafe(32)
        session["user_id"] = user["user_id"]
        session["user_name"] = user["name"]
        session["user_email"] = user["email"]
        session["user_role"] = user["role"]
        flash(f"Welcome back, {user['name']}.", "success")

        next_url = request.args.get("next") or request.form.get("next")
        if _is_safe_redirect(next_url):
            return redirect(next_url)
        if user["role"] == "admin":
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("main.results") if session.get("active_plan") else url_for("auth.my_trips"))

    return render_template("auth/login.html", email="")


@auth_bp.route("/logout", methods=["POST"])
def logout():
    for key in ("user_id", "user_name", "user_email", "user_role"):
        session.pop(key, None)
    flash("You have been logged out securely.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/trips/save", methods=["POST"])
@login_required
def save_trip():
    plan = session.get("active_plan")
    if not plan:
        flash("No active trip plan found to save.", "warning")
        return redirect(url_for("main.index"))

    ctx = _assemble_plan_context(plan)
    if not ctx:
        flash("Unable to verify trip plan records in database.", "danger")
        return redirect(url_for("main.index"))

    trip_id = data_repo.save_trip_record(
        user_id=session["user_id"],
        plan=ctx["plan"],
        breakdown=ctx["breakdown"],
        itinerary=ctx["itinerary"],
    )
    flash("Your trip plan has been saved to your account.", "success")
    return redirect(url_for("auth.view_saved_trip", trip_id=trip_id))


@auth_bp.route("/my-trips")
@login_required
def my_trips():
    trips = data_repo.get_user_trips(session["user_id"])
    return render_template("auth/my_trips.html", trips=trips)


@auth_bp.route("/trips/<int:trip_id>")
@login_required
def view_saved_trip(trip_id: int):
    saved_trip = data_repo.get_trip_by_id_for_user(trip_id, session["user_id"])
    if not saved_trip:
        flash("Saved trip not found or you do not have permission to view it.", "danger")
        return (
            render_template(
                "error.html",
                code=404,
                title="Saved Trip Not Found",
                message="The requested trip record could not be found or belongs to another account.",
            ),
            404,
        )

    saved_places = data_repo.get_trip_places(trip_id)
    route = data_repo.find_route(saved_trip["source"], saved_trip["destination"])
    if not route:
        flash("Route metadata for this saved trip is no longer present.", "warning")
        return redirect(url_for("auth.my_trips"))

    plan = {
        "source": saved_trip["source"],
        "destination": saved_trip["destination"],
        "destination_id": route["destination_id"],
        "route_id": route["route_id"],
        "number_of_people": saved_trip["number_of_people"],
        "number_of_days": saved_trip["number_of_days"],
        "budget": float(saved_trip["budget"]),
        "transport_id": saved_trip["transport_id"],
        "hotel_id": saved_trip["hotel_id"],
        "restaurant_id": saved_trip["restaurant_id"],
        "local_transport_id": saved_trip["local_transport_id"],
        "place_ids": [p["place_id"] for p in saved_places],
    }
    ctx = _assemble_plan_context(plan)
    if not ctx:
        flash("Unable to load details for this saved trip.", "warning")
        return redirect(url_for("auth.my_trips"))

    return render_template("trip_plan.html", saved_trip=saved_trip, **ctx)


@auth_bp.route("/trips/<int:trip_id>/load", methods=["POST"])
@login_required
def load_saved_trip(trip_id: int):
    saved_trip = data_repo.get_trip_by_id_for_user(trip_id, session["user_id"])
    if not saved_trip:
        flash("Saved trip not found or access denied.", "danger")
        return (
            render_template(
                "error.html",
                code=404,
                title="Saved Trip Not Found",
                message="The requested trip record could not be found or belongs to another account.",
            ),
            404,
        )

    route = data_repo.find_route(saved_trip["source"], saved_trip["destination"])
    if not route:
        flash("Route metadata for this saved trip is missing.", "warning")
        return redirect(url_for("auth.my_trips"))

    saved_places = data_repo.get_trip_places(trip_id)
    session["active_plan"] = {
        "source": saved_trip["source"],
        "destination": saved_trip["destination"],
        "destination_id": route["destination_id"],
        "route_id": route["route_id"],
        "number_of_people": saved_trip["number_of_people"],
        "number_of_days": saved_trip["number_of_days"],
        "budget": float(saved_trip["budget"]),
        "transport_id": saved_trip["transport_id"],
        "hotel_id": saved_trip["hotel_id"],
        "restaurant_id": saved_trip["restaurant_id"],
        "local_transport_id": saved_trip["local_transport_id"],
        "place_ids": [p["place_id"] for p in saved_places],
    }
    session.modified = True
    flash("Loaded saved trip into the planner for editing and recalculation.", "info")
    return redirect(url_for("main.results"))


@auth_bp.route("/trips/<int:trip_id>/delete", methods=["POST"])
@login_required
def delete_trip(trip_id: int):
    deleted = data_repo.delete_trip_for_user(trip_id, session["user_id"])
    if not deleted:
        flash("Trip not found or you do not have permission to delete it.", "danger")
        return (
            render_template(
                "error.html",
                code=404,
                title="Saved Trip Not Found",
                message="The requested trip record could not be found or belongs to another account.",
            ),
            404,
        )
    flash("Saved trip deleted.", "info")
    return redirect(url_for("auth.my_trips"))
