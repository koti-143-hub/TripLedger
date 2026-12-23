"""Input validation helpers for trip planning, authentication, and admin forms."""

import math
import re
from typing import Any
from config import Config


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^[0-9+\-\s]{7,20}$")


def validate_trip_inputs(data: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Validate and normalize trip planning form inputs.

    Returns (cleaned_data, errors).
    """
    errors: list[str] = []

    source = str(data.get("source", "")).strip()
    destination = str(data.get("destination", "")).strip()
    raw_people = data.get("number_of_people", data.get("people", ""))
    raw_days = data.get("number_of_days", data.get("days", ""))
    raw_budget = data.get("budget", "")
    preferred_transport = str(data.get("transport_type", "")).strip()

    if not source:
        errors.append("Please enter or select a valid source city.")
    elif len(source) > 100:
        errors.append("Source city name must be 100 characters or fewer.")

    if not destination:
        errors.append("Please enter or select a valid destination city.")
    elif len(destination) > 100:
        errors.append("Destination city name must be 100 characters or fewer.")

    if source and destination and source.lower() == destination.lower():
        errors.append("Source and destination must be different cities.")

    people = None
    try:
        people = int(raw_people)
        if people <= 0:
            errors.append("Number of travellers must be at least 1.")
        elif people > Config.MAX_TRAVELLERS:
            errors.append(f"Number of travellers cannot exceed {Config.MAX_TRAVELLERS}.")
    except (TypeError, ValueError):
        errors.append("Please enter a valid whole number for travellers.")

    days = None
    try:
        days = int(raw_days)
        if days <= 0:
            errors.append("Trip duration must be at least 1 day.")
        elif days > Config.MAX_DAYS:
            errors.append(f"Trip duration cannot exceed {Config.MAX_DAYS} days.")
    except (TypeError, ValueError):
        errors.append("Please enter a valid whole number of days.")

    budget = None
    try:
        budget = float(str(raw_budget).replace(",", "").strip())
        if not math.isfinite(budget):
            errors.append("Please enter a finite numeric budget in INR.")
            budget = None
        elif budget <= 0:
            errors.append("Total budget must be greater than zero.")
        elif budget > Config.MAX_BUDGET:
            errors.append(f"Total budget cannot exceed INR {Config.MAX_BUDGET:,.0f}.")
    except (TypeError, ValueError):
        errors.append("Please enter a valid numeric budget in INR.")

    if preferred_transport and preferred_transport not in {"Train", "Bus", "Car"}:
        preferred_transport = ""

    cleaned = {
        "source": source,
        "destination": destination,
        "number_of_people": people,
        "number_of_days": days,
        "budget": round(budget, 2) if budget is not None else None,
        "transport_type": preferred_transport,
    }
    return cleaned, errors


def validate_registration(data: dict[str, Any]) -> tuple[dict[str, str], list[str]]:
    """Validate user registration fields."""
    errors: list[str] = []
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    phone = str(data.get("phone", "")).strip()
    password = str(data.get("password", ""))
    confirm_password = str(data.get("confirm_password", ""))

    if len(name) < 2 or len(name) > 100:
        errors.append("Full name must be between 2 and 100 characters.")
    if len(email) > 150 or not EMAIL_PATTERN.match(email):
        errors.append("Please enter a valid email address.")
    if not PHONE_PATTERN.match(phone):
        errors.append("Please enter a valid phone number (7 to 20 digits).")
    if len(password) < 6 or len(password) > 128:
        errors.append("Password must be between 6 and 128 characters long.")
    if password != confirm_password:
        errors.append("Password and confirmation password do not match.")

    return {"name": name, "email": email, "phone": phone, "password": password}, errors


def parse_positive_float(value: Any, field_label: str, allow_zero: bool = False) -> tuple[float, str | None]:
    """Parse a finite float field for admin CRUD forms."""
    try:
        num = float(value)
        if not math.isfinite(num):
            return 0.0, f"{field_label} must be a finite number."
        if allow_zero and num < 0:
            return 0.0, f"{field_label} cannot be negative."
        if not allow_zero and num <= 0:
            return 0.0, f"{field_label} must be greater than zero."
        return round(num, 2), None
    except (TypeError, ValueError):
        return 0.0, f"{field_label} must be a valid number."


def parse_positive_int(value: Any, field_label: str) -> tuple[int, str | None]:
    """Parse a positive integer field for admin CRUD forms."""
    try:
        num = int(value)
        if num <= 0:
            return 0, f"{field_label} must be a positive integer."
        return num, None
    except (TypeError, ValueError):
        return 0, f"{field_label} must be a valid integer."


def sanitize_image_path(value: str, fallback: str) -> str:
    """Allow only safe local static image paths or HTTPS URLs."""
    cleaned = str(value or "").strip()
    if not cleaned:
        return fallback
    if cleaned.startswith("/static/images/") or cleaned.startswith("https://"):
        return cleaned[:255]
    return fallback
