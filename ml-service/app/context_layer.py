from __future__ import annotations

from datetime import date


FESTIVAL_DATES = {
    "2026-01-14": "Makar Sankranti",
    "2026-02-15": "Maha Shivratri",
    "2026-03-20": "Eid-ul-Fitr",
    "2026-03-04": "Holi",
    "2026-04-02": "Ram Navami",
    "2026-05-27": "Bakrid",
    "2026-08-28": "Raksha Bandhan",
    "2026-09-04": "Janmashtami",
    "2026-09-14": "Ganesh Chaturthi",
    "2026-10-19": "Sharad Navratri",
    "2026-10-29": "Dussehra",
    "2026-11-08": "Dhanteras",
    "2026-11-08": "Dhanteras",
    "2026-11-10": "Diwali",
    "2026-11-20": "Chhath Puja",
    "2026-12-25": "Christmas",
    "2027-01-14": "Makar Sankranti",
    "2027-02-13": "Maha Shivratri",
    "2027-03-10": "Eid-ul-Fitr",
    "2027-03-22": "Holi",
    "2027-04-15": "Ram Navami",
    "2027-05-17": "Bakrid",
    "2027-08-17": "Raksha Bandhan",
    "2027-08-25": "Janmashtami",
    "2027-09-02": "Ganesh Chaturthi",
    "2027-10-09": "Sharad Navratri",
    "2027-10-18": "Dussehra",
    "2027-10-27": "Dhanteras",
    "2027-10-29": "Diwali",
    "2027-11-10": "Chhath Puja",
    "2027-12-25": "Christmas",
}


def category_tier(category: str, item_name: str = "", is_perishable: bool = False) -> str:
    text = f"{category} {item_name}".lower()
    if is_perishable:
        return "perishables"
    if any(word in text for word in ("atta", "rice", "dal", "oil", "sugar", "salt", "spice", "flour", "wheat")):
        return "staples"
    if any(word in text for word in ("soap", "detergent", "toothpaste", "shampoo", "clean", "personal care")):
        return "household"
    return "fmcg"


def category_lead_time(tier: str) -> int:
    return 1 if tier == "perishables" else 3 if tier == "fmcg" else 5


def product_family(category: str, item_name: str = "") -> str:
    text = f"{category} {item_name}".lower()
    if any(word in text for word in ("milk", "curd", "buttermilk", "paneer", "dairy", "cold drink", "juice", "beverage")):
        return "dairy_cold"
    if any(word in text for word in ("sweet", "snack", "biscuit", "noodle", "instant")):
        return "sweets_snacks"
    if any(word in text for word in ("tea", "dal", "atta", "rice", "oil", "noodle", "instant")):
        return "pantry_staples"
    return "general"


def festival_context(forecast_date: date) -> tuple[str | None, int | None, int | None]:
    best_upcoming = None
    best_past = None
    for raw_date, name in FESTIVAL_DATES.items():
        festival_date = date.fromisoformat(raw_date)
        delta = (festival_date - forecast_date).days
        if 0 <= delta <= 14:
            if best_upcoming is None or delta < best_upcoming[0]:
                best_upcoming = (delta, name)
        if 1 <= (forecast_date - festival_date).days <= 3:
            days_since = (forecast_date - festival_date).days
            if best_past is None or days_since < best_past[0]:
                best_past = (days_since, name)
    return (
        best_upcoming[1] if best_upcoming else (best_past[1] if best_past else None),
        best_upcoming[0] if best_upcoming else None,
        best_past[0] if best_past else None,
    )


def contextual_multiplier(
    forecast_date: date,
    category: str,
    item_name: str,
    is_perishable: bool,
    weather_row: dict,
) -> tuple[float, list[str], bool]:
    tier = category_tier(category, item_name, is_perishable)
    family = product_family(category, item_name)
    reasons = []
    multiplier = 1.0
    weather_rain_risk = False

    rain_mm = float(weather_row.get("rainfall_mm") or 0.0)
    temp_c = weather_row.get("temp_c")
    if weather_row:
        if rain_mm > 5:
            weather_rain_risk = True
            if is_perishable:
                multiplier *= 0.88
                reasons.append("Rain risk (-12% perishables)")
            if tier in {"staples", "fmcg"} and family == "pantry_staples":
                multiplier *= 1.08
                reasons.append("Rain risk (+8% pantry stocking)")
        if temp_c is not None and float(temp_c) >= 38:
            if is_perishable and family == "dairy_cold":
                multiplier *= 1.15
                reasons.append("Heatwave risk (+15% dairy/cold beverages)")

    name, days_to, days_since = festival_context(forecast_date)
    if name and days_to is not None:
        if is_perishable and tier == "perishables" and family in {"dairy_cold", "sweets_snacks"}:
            if days_to <= 7:
                multiplier *= 1.25
                reasons.append(f"{name} in {days_to} days (+25% perishables/FMCG)")
        elif tier == "staples" and days_to <= 14:
            multiplier *= 1.20
            reasons.append(f"{name} in {days_to} days (+20% bulk staples)")
        elif tier in {"fmcg", "household"}:
            limit = 7 if tier == "fmcg" else 7
            if days_to <= limit:
                lift = 0.25 if tier == "fmcg" else 0.10
                multiplier *= 1.0 + lift
                reasons.append(f"{name} in {days_to} days (+{int(lift * 100)}% {tier})")

    if name and days_since is not None:
        reasons.append(f"{name} {days_since} day(s) ago; clearance window")

    return multiplier, reasons, weather_rain_risk
