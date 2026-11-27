"""
AfterDark NYC — Personalized Night-Out Itinerary Service (Phase 6B)
Generates category- and vibe-tailored evening timelines grounded in verified venue metadata.
"""

from datetime import datetime, timedelta
import pandas as pd


DEFAULT_ARRIVAL_BY_CATEGORY = {
    "Nightclub / Dance Club": "23:30",
    "Cocktail Bar / Lounge": "21:00",
    "Casual Bar / Pub": "20:30",
    "Live Music Venue": "20:30",
    "Rooftop Bar": "19:30",
    "Entertainment / Activity": "20:00",
}


CATEGORY_STEP_TEMPLATES = {
    "Nightclub / Dance Club": {
        "prep": ("Get Ready & Set the Mood", "Lock in your outfit and pace your night for a late dance-floor session."),
        "pregame": ("Warm-Up & AfterDark Mix", "Queue up your pre-night soundtrack and grab a refreshment before heading out."),
        "depart": ("Head to the Club", "Leave with buffer time for entry and coat check."),
        "arrive": ("Suggested Target Arrival", "Suggested arrival window to catch peak energy on the dance floor."),
    },
    "Cocktail Bar / Lounge": {
        "prep": ("Evening Prep", "Put on smart-casual or dressy attire suited for a cocktail lounge."),
        "pregame": ("Set the Vibe & AfterDark Mix", "Wind up the evening with mellow tracks before your reservation or walk-in."),
        "depart": ("Depart for the Lounge", "Allow a few extra minutes for seating or host stand check-in."),
        "arrive": ("Suggested Target Arrival", "Suggested arrival window for prime lounge ambiance."),
    },
    "Casual Bar / Pub": {
        "prep": ("Easygoing Prep", "Keep it relaxed—comfortable shoes and casual layers."),
        "pregame": ("Meetup & AfterDark Mix", "Sync with friends and queue up a warm-up playlist before heading over."),
        "depart": ("Head Out", "Stroll or transit over at an unhurried pace."),
        "arrive": ("Suggested Target Arrival", "Suggested arrival window for a lively neighborhood crowd."),
    },
    "Live Music Venue": {
        "prep": ("Showtime Prep", "Check tickets or door policy and grab comfortable gear for standing or seating."),
        "pregame": ("Pre-Show Warm-Up & AfterDark Mix", "Get in the groove with a warm-up mix before sets begin."),
        "depart": ("Depart for the Venue", "Leave early enough to clear doors before the main set."),
        "arrive": ("Suggested Target Arrival", "Suggested arrival window ahead of peak set times (check venue for exact doors)."),
    },
    "Rooftop Bar": {
        "prep": ("Golden-Hour Prep", "Bring a light layer for rooftop breezes and dress to fit the skyline setting."),
        "pregame": ("Sunset Warm-Up & AfterDark Mix", "Start the evening with upbeat rooftop tracks and a light refreshment."),
        "depart": ("Head to the Rooftop", "Give yourself buffer time for elevator or rooftop entry."),
        "arrive": ("Suggested Target Arrival", "Suggested arrival window for skyline views and evening atmosphere."),
    },
    "Entertainment / Activity": {
        "prep": ("Game-Time Prep", "Confirm group headcount and any activity bookings ahead of time."),
        "pregame": ("Warm-Up & AfterDark Mix", "Build momentum with an energetic playlist before your session."),
        "depart": ("Depart for the Venue", "Arrive with a few minutes to check in and get set up."),
        "arrive": ("Suggested Target Arrival", "Suggested arrival window for your evening activity."),
    },
}


def _format_12h(dt):
    return dt.strftime("%I:%M %p").lstrip("0")


def _extract_travel_minutes(travel_comparison):
    """Extracts transit or driving minutes from existing travel comparison cache if valid."""
    if not isinstance(travel_comparison, dict):
        return None, None
    transit = travel_comparison.get("transit", {})
    driving = travel_comparison.get("driving", {})
    if isinstance(transit, dict) and transit.get("status") == "ok" and transit.get("duration_minutes"):
        return int(round(float(transit["duration_minutes"]))), "transit"
    if isinstance(driving, dict) and driving.get("status") == "ok" and driving.get("duration_minutes"):
        return int(round(float(driving["duration_minutes"]))), "driving"
    return None, None


def _extract_hours_note(venue_row):
    """Reads verified operating hours metadata if present without fabricating hours."""
    raw_hours = venue_row.get("opening_hours") or venue_row.get("hours_raw")
    if pd.notna(raw_hours) and str(raw_hours).strip() and str(raw_hours).strip().lower() not in ("nan", "none"):
        return f"Listed hours: {str(raw_hours).strip()}"
    if str(venue_row.get("open_late", "")).strip().lower() in ("true", "yes", "1"):
        return "Verified open late (exact closing time varies by night)."
    return "Operating hours not listed—confirm door times directly with the venue."


def generate_itinerary(
    venue_row,
    primary_vibe="dance_party",
    optional_prefs=None,
    target_date=None,
    target_arrival_time=None,
    travel_comparison=None,
):
    """Builds a structured night-out itinerary grounded in venue category and available metadata."""
    category = str(venue_row.get("primary_category", "Nightlife")).strip()
    venue_name = str(venue_row.get("name", "Your Venue")).strip()
    default_time = DEFAULT_ARRIVAL_BY_CATEGORY.get(category, "21:00")

    date_str = str(target_date).strip() if target_date else datetime.now().strftime("%Y-%m-%d")
    time_str = str(target_arrival_time).strip() if target_arrival_time else default_time

    try:
        arrival_dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    except ValueError:
        time_str = default_time
        arrival_dt = datetime.strptime(f"{datetime.now().strftime('%Y-%m-%d')} {default_time}", "%Y-%m-%d %H:%M")

    prep_dt = arrival_dt - timedelta(minutes=90)
    pregame_dt = arrival_dt - timedelta(minutes=50)

    travel_mins, travel_mode = _extract_travel_minutes(travel_comparison)
    if travel_mins is not None:
        depart_dt = arrival_dt - timedelta(minutes=travel_mins + 5)
        depart_time_label = _format_12h(depart_dt)
        depart_desc_extra = f" (~{travel_mins} min {travel_mode} estimate + 5 min buffer)."
        travel_note = f"Departure timed from your ~{travel_mins} min {travel_mode} estimate."
    else:
        depart_time_label = "Flexible"
        depart_desc_extra = " Set a starting location and compare travel times to lock in exact departure."
        travel_note = "Departure timing is flexible (no live travel duration calculated yet)."

    templates = CATEGORY_STEP_TEMPLATES.get(category, CATEGORY_STEP_TEMPLATES["Casual Bar / Pub"])
    prep_title, prep_desc = templates["prep"]
    pregame_title, pregame_desc = templates["pregame"]
    depart_title, depart_desc = templates["depart"]
    arrive_title, arrive_desc = templates["arrive"]

    steps = [
        {
            "id": "prep",
            "time_label": _format_12h(prep_dt),
            "title": prep_title,
            "description": prep_desc,
            "icon": "dressy",
            "is_final": False,
            "is_pregame": False,
        },
        {
            "id": "pregame",
            "time_label": _format_12h(pregame_dt),
            "title": pregame_title,
            "description": pregame_desc,
            "icon": "live_dj",
            "is_final": False,
            "is_pregame": True,
            "afterdark_mix_ready": True,
        },
        {
            "id": "depart",
            "time_label": depart_time_label,
            "title": depart_title,
            "description": f"{depart_desc}{depart_desc_extra}",
            "icon": "train" if travel_mode == "transit" else ("car" if travel_mode == "driving" else "compass"),
            "is_final": False,
            "is_pregame": False,
        },
        {
            "id": "arrive",
            "time_label": _format_12h(arrival_dt),
            "title": f"{arrive_title}: {venue_name}",
            "description": f"{arrive_desc} (Suggested target—not a verified event schedule.)",
            "icon": "map_pin",
            "is_final": True,
            "is_pregame": False,
        },
    ]

    return {
        "date": date_str,
        "target_arrival": time_str,
        "default_arrival": default_time,
        "travel_note": travel_note,
        "hours_note": _extract_hours_note(venue_row),
        "steps": steps,
    }
