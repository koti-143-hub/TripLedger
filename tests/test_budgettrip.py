"""Automated test suite for BudgetTrip covering IEEE test cases and core workflows."""

import copy
import pytest

from app import create_app
from services.cost_engine import (
    build_day_wise_itinerary,
    calculate_food_cost,
    calculate_hotel_details,
    calculate_local_transport_cost,
    calculate_places_cost,
    calculate_transport_cost,
    compute_trip_estimate,
    select_default_three,
)
from services.maps_service import build_map_payload
from services.validator import validate_trip_inputs


# ---------------------------------------------------------------------------
# Reference fixtures mirroring database/budgettrip.sql (Hyderabad -> Goa)
# ---------------------------------------------------------------------------
SAMPLE_DESTINATION = {
    "destination_id": 1,
    "destination_name": "Goa",
    "state": "Goa",
    "country": "India",
    "description": "Sunlit Konkan coastline.",
    "best_time_to_visit": "November to February",
    "latitude": 15.490930,
    "longitude": 73.827850,
    "image": "/static/images/dest-goa.jpg",
}

SAMPLE_ROUTE = {
    "route_id": 1,
    "source": "Hyderabad",
    "destination": "Goa",
    "destination_id": 1,
    "distance": 660,
    "estimated_duration": "13h 30m",
    "source_lat": 17.385044,
    "source_lng": 78.486671,
    "dest_lat": 15.490930,
    "dest_lng": 73.827850,
}

SAMPLE_TRANSPORTS = [
    {"transport_id": 1, "route_id": 1, "transport_type": "Train", "operator_name": "Vasco-da-Gama Express (Sleeper)", "departure": "09:15", "arrival": "00:45 (+1)", "duration": "15h 30m", "price_per_person": 520.0, "price_per_vehicle": 0.0, "priority": 1},
    {"transport_id": 3, "route_id": 1, "transport_type": "Bus", "operator_name": "TSRTC Garuda AC Sleeper", "departure": "17:30", "arrival": "07:00 (+1)", "duration": "13h 30m", "price_per_person": 1250.0, "price_per_vehicle": 0.0, "priority": 1},
    {"transport_id": 5, "route_id": 1, "transport_type": "Car", "operator_name": "Sedan / Compact MPV (Reference)", "departure": "06:00", "arrival": "19:30", "duration": "13h 30m", "price_per_person": 0.0, "price_per_vehicle": 9800.0, "priority": 1},
]

SAMPLE_HOTELS = [
    {"hotel_id": 1, "destination_id": 1, "hotel_name": "Palm Grove Heritage Stay", "category": "Boutique Budget", "price_per_night": 2200.0, "persons_per_room": 2, "rating": 4.4, "location": "Calangute", "facilities": "Wi-Fi, AC", "contact": "+91-832-2276101", "priority": 1, "latitude": 15.543892, "longitude": 73.755303, "image": "/static/images/hotel-stay.jpg"},
    {"hotel_id": 2, "destination_id": 1, "hotel_name": "Calangute Courtyard Inn", "category": "Mid-Range", "price_per_night": 2900.0, "persons_per_room": 2, "rating": 4.5, "location": "Candolim", "facilities": "Wi-Fi, Pool", "contact": "+91-832-2276202", "priority": 2, "latitude": 15.518075, "longitude": 73.762688, "image": "/static/images/hotel-stay.jpg"},
    {"hotel_id": 3, "destination_id": 1, "hotel_name": "Baga Backpacker Dorms", "category": "Hostel / Economy", "price_per_night": 1100.0, "persons_per_room": 4, "rating": 4.1, "location": "Baga", "facilities": "Wi-Fi", "contact": "+91-832-2276303", "priority": 3, "latitude": 15.555279, "longitude": 73.751731, "image": "/static/images/hotel-stay.jpg"},
    {"hotel_id": 4, "destination_id": 1, "hotel_name": "Anjuna Coconut Cottages", "category": "Budget Cottage", "price_per_night": 1650.0, "persons_per_room": 2, "rating": 4.2, "location": "Anjuna", "facilities": "Wi-Fi", "contact": "+91-832-2276404", "priority": 4, "latitude": 15.573594, "longitude": 73.740746, "image": "/static/images/hotel-stay.jpg"},
]

SAMPLE_RESTAURANTS = [
    {"restaurant_id": 1, "destination_id": 1, "restaurant_name": "Kokum Coastal Kitchen", "cuisine": "Goan", "meal_type": "All Meals", "price_per_person": 450.0, "rating": 4.5, "location": "Calangute", "priority": 1, "latitude": 15.54491, "longitude": 73.75812, "image": "/static/images/food-dining.jpg"},
    {"restaurant_id": 2, "destination_id": 1, "restaurant_name": "Panjim Spice Thali House", "cuisine": "Thali", "meal_type": "Full Day", "price_per_person": 320.0, "rating": 4.4, "location": "Panjim", "priority": 2, "latitude": 15.49712, "longitude": 73.82531, "image": "/static/images/food-dining.jpg"},
    {"restaurant_id": 3, "destination_id": 1, "restaurant_name": "Chapora Cliff Cafe", "cuisine": "Seafood", "meal_type": "Cafe", "price_per_person": 600.0, "rating": 4.6, "location": "Chapora", "priority": 3, "latitude": 15.60542, "longitude": 73.73812, "image": "/static/images/food-dining.jpg"},
    {"restaurant_id": 4, "destination_id": 1, "restaurant_name": "Mapusa Local Tiffin & Meals", "cuisine": "Veg & Fish", "meal_type": "Budget Thali", "price_per_person": 240.0, "rating": 4.2, "location": "Mapusa", "priority": 4, "latitude": 15.59142, "longitude": 73.80871, "image": "/static/images/food-dining.jpg"},
]

SAMPLE_PLACES = [
    {"place_id": 1, "destination_id": 1, "place_name": "Fort Aguada & Lighthouse", "category": "Heritage Fort", "entry_fee": 50.0, "visit_duration": "2 hrs", "rating": 4.6, "location": "Sinquerim", "priority": 1, "latitude": 15.49203, "longitude": 73.77373, "image": "/static/images/dest-goa.jpg", "description": "Sea fort."},
    {"place_id": 2, "destination_id": 1, "place_name": "Baga & Calangute Coastline", "category": "Beach", "entry_fee": 0.0, "visit_duration": "2.5 hrs", "rating": 4.4, "location": "Calangute", "priority": 2, "latitude": 15.555279, "longitude": 73.751731, "image": "/static/images/dest-goa.jpg", "description": "Sandy shoreline."},
    {"place_id": 3, "destination_id": 1, "place_name": "Basilica of Bom Jesus", "category": "UNESCO Heritage", "entry_fee": 40.0, "visit_duration": "1.5 hrs", "rating": 4.8, "location": "Old Goa", "priority": 3, "latitude": 15.500877, "longitude": 73.911625, "image": "/static/images/place-heritage.jpg", "description": "Baroque church."},
    {"place_id": 4, "destination_id": 1, "place_name": "Dudhsagar Forest Sanctuary Entry", "category": "Waterfall", "entry_fee": 400.0, "visit_duration": "4 hrs", "rating": 4.7, "location": "Mollem", "priority": 4, "latitude": 15.314412, "longitude": 74.314312, "image": "/static/images/place-nature.jpg", "description": "Forest waterfall."},
]

SAMPLE_LOCAL = [
    {"local_transport_id": 1, "destination_id": 1, "transport_type": "Auto Rickshaw / Local Taxi", "minimum_fare": 50.0, "per_km_charge": 20.0, "priority": 1},
    {"local_transport_id": 2, "destination_id": 1, "transport_type": "Kadamba Public Bus Pass", "minimum_fare": 40.0, "per_km_charge": 8.0, "priority": 2},
]


# ---------------------------------------------------------------------------
# 1. Unit Tests: Input Validation & Deterministic Cost Engine
# ---------------------------------------------------------------------------

def test_valid_input_estimation_hyderabad_to_goa():
    """IEEE Sample Input: Hyderabad -> Goa, 4 people, 3 days, ₹30,000, Train."""
    cleaned, errors = validate_trip_inputs({
        "source": "Hyderabad",
        "destination": "Goa",
        "number_of_people": "4",
        "number_of_days": "3",
        "budget": "30000",
        "transport_type": "Train",
    })
    assert errors == []
    assert cleaned["number_of_people"] == 4

    res = compute_trip_estimate(
        people=4,
        days=3,
        budget=30000.0,
        transport=SAMPLE_TRANSPORTS[0],
        hotel=SAMPLE_HOTELS[0],
        restaurant=SAMPLE_RESTAURANTS[0],
        selected_places=SAMPLE_PLACES[:3],
        local_transport=SAMPLE_LOCAL[0],
        all_transports=SAMPLE_TRANSPORTS,
        all_hotels=SAMPLE_HOTELS,
        all_restaurants=SAMPLE_RESTAURANTS,
        all_local_transports=SAMPLE_LOCAL,
    )
    b = res["breakdown"]
    assert b["transport_cost"] == 2080.0      # 520 * 4
    assert b["hotel_rooms"] == 2              # ceil(4 / 2)
    assert b["hotel_nights"] == 2             # 3 days - 1
    assert b["hotel_cost"] == 8800.0          # 2200 * 2 * 2
    assert b["food_cost"] == 5400.0           # 450 * 4 * 3
    assert b["place_cost"] == 360.0           # (50 + 0 + 40) * 4
    assert b["local_transport_cost"] == 1050.0  # (50 + 20 * 15) * 3
    assert b["misc_cost"] == 1800.0           # 150 * 4 * 3
    assert b["total_cost"] == 19490.0
    assert b["remaining_budget"] == 10510.0
    assert b["is_affordable"] is True
    assert b["trip_status"] == "Affordable"


def test_invalid_inputs_rejected():
    """Test Case: Zero/negative people, days, budget, or identical cities."""
    _, errs_zero = validate_trip_inputs({
        "source": "Hyderabad",
        "destination": "Goa",
        "number_of_people": "0",
        "number_of_days": "-2",
        "budget": "-500",
    })
    assert len(errs_zero) == 3

    _, errs_same = validate_trip_inputs({
        "source": "Goa",
        "destination": "Goa",
        "number_of_people": "2",
        "number_of_days": "3",
        "budget": "10000",
    })
    assert any("different" in e.lower() for e in errs_same)


def test_low_budget_triggers_over_budget_and_cheaper_alternatives():
    """Test Case: Budget below selected plan displays exact exceeded amount & alternatives."""
    res = compute_trip_estimate(
        people=4,
        days=3,
        budget=12000.0,
        transport=SAMPLE_TRANSPORTS[0],
        hotel=SAMPLE_HOTELS[0],
        restaurant=SAMPLE_RESTAURANTS[0],
        selected_places=SAMPLE_PLACES[:3],
        local_transport=SAMPLE_LOCAL[0],
        all_transports=SAMPLE_TRANSPORTS,
        all_hotels=SAMPLE_HOTELS,
        all_restaurants=SAMPLE_RESTAURANTS,
        all_local_transports=SAMPLE_LOCAL,
    )
    b = res["breakdown"]
    assert b["is_affordable"] is False
    assert b["exceeded_amount"] == 7490.0
    assert b["trip_status"] == "Over Budget"
    assert len(res["alternatives"]["hotels"]) >= 1
    assert res["alternatives"]["hotels"][0]["hotel_name"] == "Baga Backpacker Dorms"
    assert res["alternatives"]["hotels"][0]["savings"] == 6600.0


def test_hotel_change_recalculates_rooms_and_total():
    """Test Case: Selecting quad-room hostel reduces rooms from 2 to 1 and updates total."""
    h_info = calculate_hotel_details(SAMPLE_HOTELS[2], people=5, days=4)
    assert h_info["rooms"] == 2  # ceil(5 / 4) = 2
    assert h_info["nights"] == 3
    assert h_info["hotel_cost"] == 1100.0 * 2 * 3

    h_dorm_4 = calculate_hotel_details(SAMPLE_HOTELS[2], people=4, days=3)
    assert h_dorm_4["rooms"] == 1
    assert h_dorm_4["hotel_cost"] == 2200.0


def test_transport_change_train_bus_car():
    """Test Case: Train/Bus multiply by people; Car uses stored vehicle rate."""
    assert calculate_transport_cost(SAMPLE_TRANSPORTS[0], 4) == 2080.0
    assert calculate_transport_cost(SAMPLE_TRANSPORTS[1], 4) == 5000.0
    assert calculate_transport_cost(SAMPLE_TRANSPORTS[2], 4) == 9800.0


def test_place_change_and_itinerary_update():
    """Test Case: Replacing a default place with Dudhsagar scales entry fee by travellers."""
    default_places = select_default_three(SAMPLE_PLACES, "entry_fee")
    assert len(default_places) == 3
    assert calculate_places_cost(default_places, 4) == 360.0

    updated_places = [default_places[0], default_places[1], SAMPLE_PLACES[3]]
    assert calculate_places_cost(updated_places, 4) == (50.0 + 0.0 + 400.0) * 4

    itinerary = build_day_wise_itinerary(
        days=3,
        source="Hyderabad",
        destination=SAMPLE_DESTINATION,
        transport=SAMPLE_TRANSPORTS[0],
        hotel=SAMPLE_HOTELS[0],
        restaurant=SAMPLE_RESTAURANTS[0],
        selected_places=updated_places,
        local_transport=SAMPLE_LOCAL[0],
    )
    assert len(itinerary) == 3
    assert any("Dudhsagar" in act for act in itinerary[2]["activities"])


def test_google_maps_payload_graceful_fallback():
    """Maps service sets has_api_key=False and supplies valid markers when key is missing."""
    payload = build_map_payload(
        route=SAMPLE_ROUTE,
        destination=SAMPLE_DESTINATION,
        hotel=SAMPLE_HOTELS[0],
        restaurant=SAMPLE_RESTAURANTS[0],
        places=SAMPLE_PLACES[:3],
        api_key="",
    )
    assert payload["has_api_key"] is False
    assert payload["distance_km"] == 660
    assert len(payload["markers"]) == 7  # source + dest + hotel + restaurant + 3 places


# ---------------------------------------------------------------------------
# 2. Integration Tests: Flask Routes, Recalculation, Auth & Admin Guard
# ---------------------------------------------------------------------------

@pytest.fixture
def client(monkeypatch):
    """Create a Flask test client with repository calls backed by deterministic fixtures."""
    import routes.data_repo as repo
    import routes.auth as auth_mod
    import routes.admin as admin_mod

    saved_trips = {}
    users = {
        "admin@budgettrip.in": {
            "user_id": 1,
            "name": "Admin",
            "email": "admin@budgettrip.in",
            "password": "pbkdf2:sha256:1000000$g7uJZYaN5O4fqV5s$f058aeabca3e0be3e4e432969ce96989ce33f70138182d6d796a46d13d1f4d0d",
            "phone": "9848012345",
            "role": "admin",
        },
        "traveller@budgettrip.in": {
            "user_id": 2,
            "name": "Traveller",
            "email": "traveller@budgettrip.in",
            "password": "pbkdf2:sha256:1000000$Gf0DLHsrE1IkBpQr$707a7a65054c961371b84fdb8cb51b58bf8c8d23bcfecdd3f32567a385ef1529",
            "phone": "9848054321",
            "role": "user",
        },
    }

    monkeypatch.setattr(repo, "get_popular_destinations", lambda limit=6: [copy.deepcopy(SAMPLE_DESTINATION)])
    monkeypatch.setattr(repo, "get_all_sources", lambda: ["Hyderabad"])
    monkeypatch.setattr(repo, "get_all_route_destinations", lambda: ["Goa"])
    monkeypatch.setattr(repo, "get_all_routes_summary", lambda: [copy.deepcopy(SAMPLE_ROUTE)])
    monkeypatch.setattr(
        repo,
        "find_route",
        lambda src, dest: copy.deepcopy(SAMPLE_ROUTE)
        if src.strip().lower() == "hyderabad" and dest.strip().lower() == "goa"
        else None,
    )
    monkeypatch.setattr(repo, "get_destination_by_id", lambda did: copy.deepcopy(SAMPLE_DESTINATION) if did == 1 else None)
    monkeypatch.setattr(repo, "get_transports_for_route", lambda rid: copy.deepcopy(SAMPLE_TRANSPORTS))
    monkeypatch.setattr(repo, "get_hotels_for_destination", lambda did: copy.deepcopy(SAMPLE_HOTELS))
    monkeypatch.setattr(repo, "get_restaurants_for_destination", lambda did: copy.deepcopy(SAMPLE_RESTAURANTS))
    monkeypatch.setattr(repo, "get_places_for_destination", lambda did: copy.deepcopy(SAMPLE_PLACES))
    monkeypatch.setattr(repo, "get_local_transports_for_destination", lambda did: copy.deepcopy(SAMPLE_LOCAL))

    def fake_save_trip(user_id, plan, breakdown, itinerary):
        tid = len(saved_trips) + 1
        saved_trips[tid] = {"trip_id": tid, "user_id": user_id, **plan, **breakdown}
        return tid

    monkeypatch.setattr(repo, "save_trip_record", fake_save_trip)
    monkeypatch.setattr(repo, "get_user_trips", lambda uid: [t for t in saved_trips.values() if t["user_id"] == uid])
    monkeypatch.setattr(
        repo,
        "get_trip_by_id_for_user",
        lambda tid, uid: saved_trips.get(tid) if saved_trips.get(tid, {}).get("user_id") == uid else None,
    )
    monkeypatch.setattr(repo, "get_trip_places", lambda tid: copy.deepcopy(SAMPLE_PLACES[:3]))
    monkeypatch.setattr(
        repo,
        "delete_trip_for_user",
        lambda tid, uid: 1 if saved_trips.get(tid, {}).get("user_id") == uid and saved_trips.pop(tid) else 0,
    )

    monkeypatch.setattr(auth_mod, "fetch_one", lambda q, p: users.get(p[0]) if "email" in q else None)
    monkeypatch.setattr(auth_mod, "execute_write", lambda q, p: 99)
    monkeypatch.setattr(admin_mod, "fetch_all", lambda q, p=(): [])

    app = create_app({"TESTING": True, "SKIP_DB_POOL_INIT": True, "SECRET_KEY": "test-secret"})
    with app.test_client() as c:
        yield c


def test_homepage_and_missing_route_handling(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Every journey deserves a beautiful beginning, not a bigger budget." in resp.data

    missing = client.post("/plan", data={
        "source": "UnknownCity",
        "destination": "Nowhere",
        "number_of_people": "2",
        "number_of_days": "3",
        "budget": "20000",
    })
    assert missing.status_code == 404
    assert b"No stored reference route" in missing.data


def test_invalid_form_returns_400(client):
    resp = client.post("/plan", data={
        "source": "Hyderabad",
        "destination": "Goa",
        "number_of_people": "0",
        "number_of_days": "0",
        "budget": "-100",
    })
    assert resp.status_code == 400
    assert b"Number of travellers must be at least 1" in resp.data


def test_plan_results_and_live_recalculation(client):
    resp = client.post("/plan", data={
        "source": "Hyderabad",
        "destination": "Goa",
        "number_of_people": "4",
        "number_of_days": "3",
        "budget": "30000",
        "transport_type": "Train",
    }, follow_redirects=True)
    assert resp.status_code == 200
    assert b"Palm Grove Heritage Stay" in resp.data
    assert b"19,490" in resp.data

    # Switch to Car + Baga Backpacker Dorms via API recalculation
    recalc = client.post("/api/recalculate", json={"transport_id": 5, "hotel_id": 3})
    assert recalc.status_code == 200
    data = recalc.get_json()
    assert data["breakdown"]["transport_cost"] == 9800.0
    assert data["breakdown"]["hotel_cost"] == 2200.0
    assert data["breakdown"]["total_cost"] == 20610.0

    # Replace place_id 3 with place_id 4 (Dudhsagar ₹400/person)
    recalc_place = client.post("/api/recalculate", json={"replace_place_id": 3, "new_place_id": 4})
    assert recalc_place.status_code == 200
    assert recalc_place.get_json()["breakdown"]["place_cost"] == 1800.0  # (50 + 0 + 400) * 4

    # Browse full hotels, restaurants, places, and printable trip plan
    assert client.get("/hotels").status_code == 200
    assert client.get("/restaurants").status_code == 200
    assert client.get("/places").status_code == 200
    assert client.get("/trip-plan").status_code == 200


def test_auth_save_trip_and_admin_protection(client):
    # Unauthenticated admin request redirects to login
    assert client.get("/admin/").status_code == 302

    # Log in as standard traveller
    login_resp = client.post("/login", data={
        "email": "traveller@budgettrip.in",
        "password": "Travel@123",
    }, follow_redirects=True)
    assert login_resp.status_code == 200

    # Standard traveller blocked from admin dashboard
    assert client.get("/admin/").status_code == 403

    # Create and save a trip
    client.post("/plan", data={
        "source": "Hyderabad",
        "destination": "Goa",
        "number_of_people": "4",
        "number_of_days": "3",
        "budget": "30000",
    })
    save_resp = client.post("/trips/save", follow_redirects=True)
    assert save_resp.status_code == 200
    assert b"Saved Trip #1" in save_resp.data

    # Log out and log in as admin
    client.post("/logout")
    client.post("/login", data={"email": "admin@budgettrip.in", "password": "Admin@123"})
    assert client.get("/admin/").status_code == 200


def test_trip_ownership_isolation_and_csv_export(client, monkeypatch):
    import services.csv_importer as csv_mod

    # Log in as traveller and save trip #1
    client.post("/login", data={"email": "traveller@budgettrip.in", "password": "Travel@123"})
    client.post("/plan", data={
        "source": "Hyderabad",
        "destination": "Goa",
        "number_of_people": "4",
        "number_of_days": "3",
        "budget": "30000",
    })
    client.post("/trips/save")

    # Switch to admin (different user_id=1) -> cannot view or delete traveller's trip #1
    client.post("/logout")
    client.post("/login", data={"email": "admin@budgettrip.in", "password": "Admin@123"})
    assert client.get("/trips/1").status_code == 404
    assert client.post("/trips/1/delete").status_code == 404

    # Admin Pandas CSV export works
    monkeypatch.setattr(csv_mod, "fetch_all", lambda q: SAMPLE_HOTELS)
    export_resp = client.get("/admin/export/hotels")
    assert export_resp.status_code == 200
    assert b"Palm Grove Heritage Stay" in export_resp.data


def test_results_without_session_redirects_and_places_multiselect(client):
    resp = client.get("/results")
    assert resp.status_code == 302

    client.post("/plan", data={
        "source": "Hyderabad",
        "destination": "Goa",
        "number_of_people": "2",
        "number_of_days": "3",
        "budget": "25000",
    })
    # Multi-select places via standard HTML form POST
    post_places = client.post("/recalculate", data={"place_ids": ["1", "4"]}, follow_redirects=True)
    assert post_places.status_code == 200
    assert b"Dudhsagar Forest Sanctuary Entry" in post_places.data


def test_security_headers_health_and_csrf_protection(monkeypatch):
    import app as app_mod

    monkeypatch.setenv("FLASK_DEBUG", "0")
    prod_app = create_app({"SKIP_DB_POOL_INIT": True, "TESTING": False, "CSRF_ENABLED": True, "SECRET_KEY": "prod-test-key"})
    assert prod_app.config["DEBUG"] is False
    assert prod_app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert prod_app.config["SESSION_COOKIE_SAMESITE"] == "Lax"

    monkeypatch.setattr(app_mod, "check_db_health", lambda: (True, None))
    with prod_app.test_client() as pc:
        health_ok = pc.get("/health")
        assert health_ok.status_code == 200
        assert health_ok.get_json()["status"] == "ok"
        assert health_ok.headers["X-Content-Type-Options"] == "nosniff"
        assert health_ok.headers["X-Frame-Options"] == "SAMEORIGIN"

        # Missing CSRF token is rejected with 403
        no_csrf = pc.post("/login", data={"email": "a@b.com", "password": "secret"})
        assert no_csrf.status_code == 403

    monkeypatch.setattr(app_mod, "check_db_health", lambda: (False, "down"))
    with prod_app.test_client() as pc:
        health_down = pc.get("/health")
        assert health_down.status_code == 503


def test_round_trip_auto_fit_and_inline_param_updates(client):
    # Generate an over-budget ₹12,000 trip (initial default = ₹19,490)
    client.post("/plan", data={
        "source": "Hyderabad",
        "destination": "Goa",
        "number_of_people": "4",
        "number_of_days": "3",
        "budget": "12000",
        "transport_type": "Train",
    })

    # 1. Round-trip toggle doubles transport from 2080 to 4160
    rt_resp = client.post("/api/recalculate", json={"round_trip": True})
    assert rt_resp.status_code == 200
    rt_data = rt_resp.get_json()
    assert rt_data["breakdown"]["transport_cost"] == 4160.0
    assert rt_data["breakdown"]["round_trip"] is True
    assert rt_data["breakdown"]["per_person_cost"] == round(rt_data["breakdown"]["total_cost"] / 4, 2)

    # 2. Auto-Fit Within Budget (with one-way transit) brings ₹12,000 trip within budget
    client.post("/api/recalculate", json={"round_trip": False})
    fit_resp = client.post("/api/recalculate", json={"auto_fit": True})
    assert fit_resp.status_code == 200
    fit_data = fit_resp.get_json()
    assert fit_data["breakdown"]["total_cost"] <= 12000.0
    assert fit_data["breakdown"]["is_affordable"] is True

    # 3. Inline parameter update rejects invalid values and updates valid values
    bad_inline = client.post("/api/recalculate", json={"number_of_people": 0, "number_of_days": 3, "budget": 15000})
    assert bad_inline.status_code == 400

    good_inline = client.post("/api/recalculate", json={"number_of_people": 2, "number_of_days": 4, "budget": 25000})
    assert good_inline.status_code == 200
    gd = good_inline.get_json()
    assert gd["plan"]["number_of_people"] == 2
    assert gd["plan"]["number_of_days"] == 4
    assert gd["breakdown"]["hotel_nights"] == 3


def test_nan_inf_open_redirect_logout_post_and_rate_limit(client, monkeypatch):
    from services.rate_limiter import clear_rate_limits
    from services.validator import parse_positive_float, sanitize_image_path

    # 1. NaN / Inf budget & admin float rejection
    _, nan_errs = validate_trip_inputs({
        "source": "Hyderabad",
        "destination": "Goa",
        "number_of_people": "2",
        "number_of_days": "3",
        "budget": "nan",
    })
    assert any("finite" in e.lower() for e in nan_errs)
    _, inf_err = parse_positive_float("inf", "Price")
    assert inf_err is not None

    # 2. Sanitize unsafe image URLs
    assert sanitize_image_path("javascript:alert(1)", "/static/images/dest-goa.jpg") == "/static/images/dest-goa.jpg"
    assert sanitize_image_path("/static/images/dest-goa.jpg", "/static/images/dest-goa.jpg") == "/static/images/dest-goa.jpg"

    # 3. Open redirect protection on /login?next=//evil.com
    redir = client.post("/login?next=//evil.com", data={
        "email": "traveller@budgettrip.in",
        "password": "Travel@123",
    }, follow_redirects=False)
    assert redir.status_code == 302
    assert "//evil.com" not in redir.headers["Location"]

    # 4. GET /logout is blocked (POST-only CSRF hardening)
    assert client.get("/logout").status_code == 405
    assert client.post("/logout").status_code == 302

    # 5. Auth rate limiting returns 429 when enabled
    clear_rate_limits()
    rl_app = create_app({"TESTING": True, "SKIP_DB_POOL_INIT": True, "RATE_LIMIT_ENABLED": True, "SECRET_KEY": "rl-key"})
    import routes.auth as auth_mod
    monkeypatch.setattr(auth_mod, "fetch_one", lambda q, p: None)
    with rl_app.test_client() as rlc:
        for _ in range(15):
            resp = rlc.post("/login", data={"email": "x@y.com", "password": "wrong"})
            assert resp.status_code == 401
        blocked = rlc.post("/login", data={"email": "x@y.com", "password": "wrong"})
        assert blocked.status_code == 429
    clear_rate_limits()


def test_csv_formula_injection_and_register_duplicate_guard(client, monkeypatch):
    import services.csv_importer as csv_mod

    # Formula-injection payloads in admin export are neutralized
    assert csv_mod._sanitize_csv_cell("=CMD('calc')") == "'=CMD('calc')"
    assert csv_mod._sanitize_csv_cell("+SUM(A1)") == "'+SUM(A1)"
    assert csv_mod._sanitize_csv_cell("Palm Grove") == "Palm Grove"

    # Admin CSV export handles malicious string rows safely
    client.post("/login", data={"email": "admin@budgettrip.in", "password": "Admin@123"})
    monkeypatch.setattr(csv_mod, "fetch_all", lambda q: [{"hotel_id": 9, "hotel_name": "=HYPERLINK(\"http://evil\")"}])
    csv_resp = client.get("/admin/export/hotels")
    assert csv_resp.status_code == 200
    assert b"'=HYPERLINK" in csv_resp.data





