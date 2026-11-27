"""
venue_intelligence.py
AfterDark NYC — Phase 8B Venue Intelligence Layer

Derives structured, reversible, non-circular venue intelligence from existing
dataset attributes (descriptions, OSM metadata, verified music/hours/LGBTQ+/
pricing-tag enrichments, venue names, and curated profiles) without modifying
original dataset classifications or fabricating attributes.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Set, Tuple

import pandas as pd


PRIMARY_VIBE_KEYS: Tuple[str, ...] = (
    "dance_party",
    "social_lively",
    "chill_cocktails",
    "live_music",
    "dress_up",
)

# Configurable starting weighting architecture for continuous recommendation scoring
DEFAULT_SCORING_WEIGHTS: Dict[str, float] = {
    "primary_experience": 0.50,
    "atmosphere_activities": 0.25,
    "optional_preferences": 0.25,
}

# Category-generated tag templates from Phase 2/3 classification defaults.
# Tags matching solely a venue's own category template are circular and must not
# be counted as independent corroborating evidence for that category.
CATEGORY_GENERATED_TAG_TEMPLATES: Dict[str, Set[str]] = {
    "Nightclub / Dance Club": {"dancing", "high-energy"},
    "Cocktail Bar / Lounge": {"intimate", "upscale", "creative"},
    "Casual Bar / Pub": {"casual"},
    "Live Music Venue": {"live music", "performances"},
    "Entertainment / Activity": {"performances", "creative"},
    "Rooftop Bar": {"casual", "upscale"},
    "Other / Unknown": {"creative", "performances"},
}

_SYNTHETIC_DESC_RE = re.compile(
    r"^(?:Casual Bar / Pub|Cocktail Bar / Lounge|Nightclub / Dance Club|Live Music Venue|"
    r"Entertainment / Activity|Rooftop Bar|Other / Unknown|Nightlife venue) in [^,]+, "
    r"(?:Manhattan|Brooklyn|Queens|Bronx|Staten Island|NYC)\.$"
)

_IDENTITY_BASE_AFFINITIES: Dict[str, Dict[str, float]] = {
    "dedicated_nightclub": {
        "dance_party": 68.0,
        "social_lively": 54.0,
        "chill_cocktails": 14.0,
        "live_music": 24.0,
        "dress_up": 38.0,
    },
    "lgbtq_dedicated_nightclub": {
        "dance_party": 70.0,
        "social_lively": 60.0,
        "chill_cocktails": 16.0,
        "live_music": 22.0,
        "dress_up": 36.0,
    },
    "hybrid_club_live_venue": {
        "dance_party": 66.0,
        "social_lively": 60.0,
        "chill_cocktails": 18.0,
        "live_music": 62.0,
        "dress_up": 36.0,
    },
    "lgbtq_community_bar": {
        "dance_party": 46.0,
        "social_lively": 68.0,
        "chill_cocktails": 42.0,
        "live_music": 22.0,
        "dress_up": 26.0,
    },
    "community_social_bar": {
        "dance_party": 32.0,
        "social_lively": 66.0,
        "chill_cocktails": 40.0,
        "live_music": 28.0,
        "dress_up": 22.0,
    },
    "wine_bar": {
        "dance_party": 18.0,
        "social_lively": 60.0,
        "chill_cocktails": 68.0,
        "live_music": 16.0,
        "dress_up": 58.0,
    },
    "sports_bar": {
        "dance_party": 16.0,
        "social_lively": 68.0,
        "chill_cocktails": 18.0,
        "live_music": 14.0,
        "dress_up": 14.0,
    },
    "brewery_taproom": {
        "dance_party": 14.0,
        "social_lively": 68.0,
        "chill_cocktails": 34.0,
        "live_music": 24.0,
        "dress_up": 18.0,
    },
    "distillery_taproom": {
        "dance_party": 10.0,
        "social_lively": 60.0,
        "chill_cocktails": 46.0,
        "live_music": 18.0,
        "dress_up": 34.0,
    },
    "comedy_club": {
        "dance_party": 12.0,
        "social_lively": 56.0,
        "chill_cocktails": 28.0,
        "live_music": 42.0,
        "dress_up": 28.0,
    },
    "live_music_venue": {
        "dance_party": 26.0,
        "social_lively": 56.0,
        "chill_cocktails": 30.0,
        "live_music": 70.0,
        "dress_up": 34.0,
    },
    "performing_arts_venue": {
        "dance_party": 16.0,
        "social_lively": 46.0,
        "chill_cocktails": 26.0,
        "live_music": 56.0,
        "dress_up": 40.0,
    },
    "rooftop_lounge": {
        "dance_party": 34.0,
        "social_lively": 62.0,
        "chill_cocktails": 64.0,
        "live_music": 18.0,
        "dress_up": 72.0,
    },
    "cocktail_lounge": {
        "dance_party": 20.0,
        "social_lively": 52.0,
        "chill_cocktails": 68.0,
        "live_music": 22.0,
        "dress_up": 67.0,
    },
    "karaoke_bar": {
        "dance_party": 36.0,
        "social_lively": 68.0,
        "chill_cocktails": 28.0,
        "live_music": 44.0,
        "dress_up": 24.0,
    },
    "entertainment_arcade_venue": {
        "dance_party": 20.0,
        "social_lively": 66.0,
        "chill_cocktails": 24.0,
        "live_music": 26.0,
        "dress_up": 18.0,
    },
    "irish_or_neighborhood_pub": {
        "dance_party": 18.0,
        "social_lively": 62.0,
        "chill_cocktails": 38.0,
        "live_music": 28.0,
        "dress_up": 16.0,
    },
    "unverified_nightclub_candidate": {
        "dance_party": 48.0,
        "social_lively": 46.0,
        "chill_cocktails": 16.0,
        "live_music": 20.0,
        "dress_up": 28.0,
    },
    "neighborhood_casual_bar": {
        "dance_party": 18.0,
        "social_lively": 56.0,
        "chill_cocktails": 40.0,
        "live_music": 22.0,
        "dress_up": 22.0,
    },
    "entertainment_activity_venue": {
        "dance_party": 18.0,
        "social_lively": 54.0,
        "chill_cocktails": 26.0,
        "live_music": 44.0,
        "dress_up": 26.0,
    },
    "specialty_performance_space": {
        "dance_party": 16.0,
        "social_lively": 36.0,
        "chill_cocktails": 32.0,
        "live_music": 40.0,
        "dress_up": 30.0,
    },
    "restaurant_bar": {
        "dance_party": 12.0,
        "social_lively": 50.0,
        "chill_cocktails": 50.0,
        "live_music": 18.0,
        "dress_up": 44.0,
    },
    "unclassified_venue": {
        "dance_party": 16.0,
        "social_lively": 40.0,
        "chill_cocktails": 34.0,
        "live_music": 26.0,
        "dress_up": 24.0,
    },
    "adult_entertainment_venue": {
        "dance_party": 10.0,
        "social_lively": 25.0,
        "chill_cocktails": 18.0,
        "live_music": 10.0,
        "dress_up": 22.0,
    },
}

_IDENTITY_LABELS: Dict[str, str] = {
    "dedicated_nightclub": "Dedicated Nightclub",
    "lgbtq_dedicated_nightclub": "LGBTQ+ Dance Club",
    "hybrid_club_live_venue": "Multi-Room Club & Live Arts Venue",
    "lgbtq_community_bar": "LGBTQ+ Bar & Community Space",
    "community_social_bar": "Community & Social Nightlife Bar",
    "wine_bar": "Wine Bar & Social Dining Spot",
    "sports_bar": "Sports Bar",
    "brewery_taproom": "Craft Brewery & Taproom",
    "distillery_taproom": "Distillery & Craft Spirits Bar",
    "comedy_club": "Comedy Club",
    "live_music_venue": "Live Music Venue",
    "performing_arts_venue": "Performing Arts & Theater Venue",
    "rooftop_lounge": "Rooftop Lounge",
    "cocktail_lounge": "Cocktail Bar & Lounge",
    "karaoke_bar": "Karaoke Bar",
    "entertainment_arcade_venue": "Arcade & Social Games Bar",
    "irish_or_neighborhood_pub": "Neighborhood Pub & Tavern",
    "unverified_nightclub_candidate": "Nightclub Candidate (Unverified Profile)",
    "neighborhood_casual_bar": "Neighborhood Bar",
    "entertainment_activity_venue": "Entertainment & Activity Venue",
    "specialty_performance_space": "Specialty Studio / Listening Space",
    "restaurant_bar": "Restaurant & Bar",
    "adult_entertainment_venue": "Adult Entertainment Venue",
    "unclassified_venue": "Nightlife Venue",
}


def _clean_str(val: Any) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    return "" if s.lower() in ("nan", "none", "null") else s


def _is_true_flag(val: Any) -> bool:
    return _clean_str(val).lower() == "true"


def is_synthetic_description(desc: Any) -> bool:
    """Returns True when description is empty, placeholder, or auto-generated category/neighborhood text."""
    text = _clean_str(desc)
    if not text or len(text) < 10:
        return True
    if text.lower() in ("the description.", "description", "n/a", "tbd"):
        return True
    return bool(_SYNTHETIC_DESC_RE.match(text))


def _contains_any(text: str, terms: Tuple[str, ...]) -> bool:
    return any(t in text for t in terms)


def _count_term_hits(text: str, terms: Tuple[str, ...]) -> int:
    return sum(1 for t in terms if t in text)


def _parse_vibe_tags(row: Mapping[str, Any]) -> List[str]:
    vlist = row.get("vibe_list")
    if isinstance(vlist, list):
        return [str(t).strip().lower() for t in vlist if _clean_str(t)]
    raw = _clean_str(row.get("vibe_tags", ""))
    return [t.strip().lower() for t in raw.split(",") if _clean_str(t)]


def _extract_non_circular_tags(
    raw_tags: List[str],
    primary_category: str,
    has_real_description: bool,
    website_grounded: bool,
) -> List[str]:
    """
    Removes pure category-generated default tags so category tags cannot act
    as circular evidence for that same category.
    """
    if not raw_tags:
        return []
    template = CATEGORY_GENERATED_TAG_TEMPLATES.get(primary_category, set())
    raw_set = set(raw_tags)
    if raw_set.issubset(template):
        # Purely matches the category template -> zero independent tag signal
        return []
    if has_real_description or website_grounded:
        return [t for t in raw_tags if t not in template]
    return [t for t in raw_tags if t not in template]


def _extract_closing_hour(latest_closing: str) -> float:
    s = _clean_str(latest_closing).lower()
    if not s or s == "unknown":
        return 0.0
    if "24/7" in s:
        return 24.0
    m = re.search(r"(\d{1,2}):(\d{2})", s)
    if not m:
        return 0.0
    hh = int(m.group(1))
    mm = int(m.group(2))
    val = hh + mm / 60.0
    # Late-night hours 00:00..06:00 correspond to 24..30
    if val < 12.0:
        val += 24.0
    return val


def _classify_identity_and_signals(row: Mapping[str, Any]) -> Dict[str, Any]:
    name = _clean_str(row.get("name", ""))
    name_l = name.lower()
    raw_desc = _clean_str(row.get("description", ""))
    has_real_desc = not is_synthetic_description(raw_desc)
    desc_l = raw_desc.lower() if has_real_desc else ""
    primary_cat = _clean_str(row.get("primary_category", "Other / Unknown")) or "Other / Unknown"
    osm_cat = _clean_str(row.get("osm_category", "unknown")).lower() or "unknown"
    cls_method = _clean_str(row.get("classification_method", "")).lower()
    cls_status = _clean_str(row.get("classification_status", "")).lower()
    website_grounded = cls_method == "website_grounded"
    is_curated = bool(row.get("is_curated", False))

    # Phase 8D enrichment signals (supplementary, never overriding Phase 4 verified data)
    p8_identity = _clean_str(row.get("phase8d_primary_identity", "")).lower()
    p8_subtype = _clean_str(row.get("phase8d_granular_subtype", "")).lower()
    p8_secondary = _clean_str(row.get("phase8d_secondary_experiences", "")).lower()
    p8_music_genres = _clean_str(row.get("phase8d_music_genres", "")).lower()
    p8_atmosphere = _clean_str(row.get("phase8d_atmosphere_energy", "")).lower()
    p8_cadence = _clean_str(row.get("phase8d_cadence", "")).lower()
    p8_crowd = _clean_str(row.get("phase8d_crowd", "")).lower()
    p8_ev_conf = float(row.get("phase8d_evidence_confidence", 0.0) or 0.0)
    p8_dress_code = _clean_str(row.get("phase8d_dress_code", "")).lower()
    p8_hours = _clean_str(row.get("phase8d_hours_schedule", "")).lower()
    p8_web_summary = _clean_str(row.get("phase8d_web_summary", "")).lower()

    # Phase 8D identity is authoritative for venues that were confirmed by live website evidence
    # It acts as a corroborating signal - not overriding Phase 4 verified music/hours data
    p8_has_web_evidence = p8_ev_conf >= 0.45 and p8_identity not in (
        "", "unknown", "unclassified_venue", "neighborhood_casual_bar",
        "unverified_nightclub_candidate"
    )

    genres_raw = _clean_str(row.get("music_genres", ""))
    genres_l = "" if genres_raw.lower() in ("unknown", "none") else genres_raw.lower()
    # Supplement with Phase 8D genres when Phase 4 has none
    if not genres_l and p8_music_genres and p8_music_genres not in ("unknown", "none", ""):
        genres_l = p8_music_genres

    crowd_cat = _clean_str(row.get("crowd_category", "Unknown"))
    crowd_l = "" if crowd_cat.lower() == "unknown" else crowd_cat.lower()
    if not crowd_l and p8_crowd and p8_crowd not in ("unknown", "none", ""):
        crowd_l = p8_crowd

    house_music = _is_true_flag(row.get("house_music"))
    house_freq = _clean_str(row.get("house_music_frequency", "unknown")).lower()
    live_dj = _is_true_flag(row.get("live_dj"))
    dj_freq = _clean_str(row.get("live_dj_frequency", "unknown")).lower()
    open_late = _is_true_flag(row.get("open_late"))
    closing_hr = _extract_closing_hour(_clean_str(row.get("latest_regular_closing_time", "")))
    lgbtq = _is_true_flag(row.get("lgbtq"))
    cheap_drinks = _is_true_flag(row.get("cheap_drinks"))
    cheap_type = _clean_str(row.get("cheap_drinks_type", "none")).lower()
    no_cover = _is_true_flag(row.get("no_cover"))
    no_cover_type = _clean_str(row.get("no_cover_type", "none")).lower()
    young_crowd = _is_true_flag(row.get("young_crowd"))

    raw_tags = _parse_vibe_tags(row)
    non_circular_tags = _extract_non_circular_tags(raw_tags, primary_cat, has_real_desc, website_grounded)

    # Combined independent text signals (desc + venue name + verified music genres)
    text_all = f"{name_l} {desc_l} {genres_l}".strip()
    desc_genres = f"{desc_l} {genres_l}".strip()

    # Check active enrichment records (non-unknown grounded columns)
    has_music_enrich = bool(row.get("has_music_enrichment", False)) and (
        _clean_str(row.get("house_music", "unknown")).lower() in ("true", "false")
        or _clean_str(row.get("live_dj", "unknown")).lower() in ("true", "false")
        or bool(genres_l)
        or bool(crowd_l)
    )
    has_hours_enrich = bool(row.get("has_hours_enrichment", False)) and (
        _clean_str(row.get("open_late", "unknown")).lower() in ("true", "false")
    )
    has_lgbtq_enrich = bool(row.get("has_lgbtq_enrichment", False)) and (
        _clean_str(row.get("lgbtq", "unknown")).lower() in ("true", "false")
    )
    has_final_enrich = bool(row.get("has_final_tags_enrichment", False)) and (
        cheap_drinks or no_cover or young_crowd
    )

    # Keyword families
    comedy_terms = ("comedian", "comedy club", "comedy cellar", "stand-up", "standup", "improv", "comedy")
    wellness_terms = ("wellness center", "recording studio", "vibroacoustic", "sound bath", "meditation")
    wine_terms = ("bar du vin", "wine bar", "wine carafes", "natural wine", "wine cellar", "enoteca", "vinoteca")
    sports_terms = (
        "watch games", "sports broadcasts", "sports commentary", "sports bar",
        "32 tvs", "big screens", "tv screens", "game day", "nfl", "nba", "mlb",
    )
    brewery_terms = ("brewery", "brewing", "taproom", "brewpub", "beer garden", "biergarten", "microbrewery")
    distillery_terms = ("distillery", "distilling", "spirits", "whiskey distillery", "rum distillery", "gin distillery")
    club_core_terms = (
        "nightclub", "dance club", "techno", "dancefloor", "dance floor",
        "sound system", "audiotechnik", "club nights", "dance parties",
        "electronic music", "subterranean", "house music", "rave", "bottle service",
    )
    electronic_genres = (
        "house", "techno", "edm", "electro", "deep house", "progressive house",
        "synth-pop", "afrobeat", "salsa", "cumbia", "dancehall", "disco",
    )
    live_music_terms = (
        "live music", "jazz", "bebop", "concert", "live bands", "band", "rock venue",
        "blues", "bluegrass", "singer-songwriter", "acoustic", "symphony", "orchestra",
        "music venue", "vinyl room", "piano",
    )
    theatrical_arts_terms = (
        "immersive theater", "cabaret", "circus", "nightlife performances",
        "arts space", "creative collective", "burlesque", "theater", "theatre",
    )
    rooftop_terms = ("rooftop", "skyline", "penthouse", "terrace", "open-air")
    cocktail_terms = (
        "speakeasy", "craft cocktails", "craft cocktail", "mixology",
        "cocktail bar", "cocktail lounge", "artisanal cocktails",
    )
    upscale_terms = (
        "upscale", "elegant", "glamorous", "refined", "velvet", "marble",
        "dress code", "champagne", "sophisticated", "candlelit", "dimly lit", "intimate",
    )
    karaoke_terms = ("karaoke",)
    arcade_terms = ("arcade", "bowling", "billiards", "pinball", "ping pong", "board games", "shuffleboard")
    pub_terms = ("irish pub", "irish", "dive bar", "tavern", "ale house", "neighborhood bar", "jukebox")
    social_justice_comm_terms = ("social justice", "community hub", "activist", "queer-centered", "lesbian bar")
    weekend_terms = ("friday and saturday", "fri-sat", "fri–sat", "weekend", "weekends", "thu–sat", "thu-sat")

    is_comedy = _contains_any(text_all, comedy_terms)
    is_wellness_studio = _contains_any(desc_l, wellness_terms)
    is_wine_bar = _contains_any(text_all, wine_terms) or (
        "wine" in desc_l and _contains_any(desc_l, ("food menu", "cheese", "bistro", "carafes"))
    )
    is_sports_bar = _contains_any(text_all, sports_terms) or (
        "games" in desc_l and "tv" in desc_l
    )
    is_brewery = (osm_cat == "biergarten") or _contains_any(text_all, brewery_terms)
    is_distillery = _contains_any(text_all, ("distillery", "distilling")) and not is_brewery
    is_karaoke = _contains_any(text_all, karaoke_terms)
    is_arcade = _contains_any(text_all, arcade_terms)

    has_club_core_text = _contains_any(desc_genres, club_core_terms) or (
        _contains_any(name_l, ("nightclub", "dance club", "club ")) and not is_comedy and not is_sports_bar
    )
    has_electronic_genre = _contains_any(genres_l, electronic_genres)
    has_live_music_text = (osm_cat == "music_venue") or _contains_any(text_all, live_music_terms)
    has_theatrical_arts = _contains_any(desc_l, theatrical_arts_terms)
    is_rooftop = (primary_cat == "Rooftop Bar") or _contains_any(text_all, rooftop_terms)
    is_cocktail = (primary_cat == "Cocktail Bar / Lounge") or _contains_any(text_all, cocktail_terms)
    is_pub_or_dive = (osm_cat == "pub") or _contains_any(text_all, pub_terms)

    has_explicit_club_identity = _contains_any(desc_genres, (
        "nightclub", "dance club", "techno", "sound system", "audiotechnik",
        "club nights", "dance parties", "electronic music", "subterranean",
        "house music", "rave", "bottle service",
    ))
    is_lgbtq_bar_identity = (
        lgbtq
        and (_contains_any(desc_l, ("lesbian bar", "gay bar", "queer bar", "pub", "historic landmark", "lgbt")) or primary_cat == "Casual Bar / Pub")
        and not has_explicit_club_identity
        and not house_music
    )

    is_adult = _contains_any(name_l, ("hustler club", "gentlemen's club", "gentleman's club", "strip club", "topless", "adult entertainment")) or (p8_identity == "adult_entertainment_venue")

    # Determine Primary Venue Identity & Granular Subtype
    identity = "unclassified_venue"
    subtype = "general_nightlife"
    secondary: List[str] = []

    if is_adult:
        identity = "adult_entertainment_venue"
        subtype = "adult_nightclub"
    elif is_comedy and not has_club_core_text:
        identity = "comedy_club"
        subtype = "standup_comedy_club"
    elif is_wellness_studio and not has_club_core_text:
        identity = "specialty_performance_space"
        subtype = "immersive_studio_wellness"
    elif is_wine_bar and not _contains_any(desc_l, ("techno", "nightclub", "dance club")):
        identity = "wine_bar"
        subtype = "wine_bar_bistro" if "food menu" in desc_l else "wine_bar"
    elif is_sports_bar and not _contains_any(desc_l, ("techno", "nightclub", "sound system")):
        identity = "sports_bar"
        subtype = "sports_bar_with_weekend_dj" if ("dj" in desc_l or "dancing" in desc_l or live_dj) else "sports_bar"
    elif is_distillery and not has_club_core_text:
        identity = "distillery_taproom"
        subtype = "distillery_tasting_room"
    elif is_brewery and not has_club_core_text:
        identity = "brewery_taproom"
        subtype = "beer_garden" if ("beer garden" in text_all or osm_cat == "biergarten") else "craft_brewery_taproom"
    elif (has_club_core_text and (has_theatrical_arts or ("live music venue" in desc_l) or ("multi-room" in desc_l))) or p8_identity == "hybrid_club_live_venue":
        identity = "hybrid_club_live_venue"
        if "cabaret" in desc_l or "immersive theater" in desc_l or "circus" in desc_l:
            subtype = "theatrical_dance_nightclub"
        else:
            subtype = "multi_room_club_and_live_venue"
    elif (
        # Dedicated dance club / nightclub
        # Preserve primary function as dedicated_nightclub; LGBTQ+ is preserved as a separate attribute
        (p8_identity == "dedicated_nightclub")
        or has_club_core_text
        or (osm_cat == "nightclub" and ((house_music and house_freq in ("recurring", "occasional")) or live_dj))
        or (house_music and house_freq == "recurring" and (live_dj or open_late) and primary_cat != "Cocktail Bar / Lounge")
    ):
        identity = "dedicated_nightclub"
        if _contains_any(desc_genres, ("techno", "subterranean", "underground", "audiotechnik")):
            subtype = "underground_techno_club"
        elif _contains_any(desc_genres, ("afrobeat", "salsa", "cumbia", "latin", "reggae", "global rhythm")):
            subtype = "global_rhythm_dance_club"
        elif house_music or _contains_any(desc_genres, ("house", "edm", "electro")):
            subtype = "house_and_electronic_club"
        elif lgbtq:
            subtype = "lgbtq_dance_club"
        else:
            subtype = "dedicated_dance_club"
    elif is_lgbtq_bar_identity or (lgbtq and not has_club_core_text):
        # Community bar specialization (social spaces like Stonewall, Cubbyhole, Julius)
        identity = "lgbtq_community_bar"
        subtype = "lgbtq_neighborhood_bar"
    elif _contains_any(desc_l, social_justice_comm_terms):
        identity = "community_social_bar"
        subtype = "community_social_bar"
    elif is_karaoke:
        identity = "karaoke_bar"
        subtype = "karaoke_lounge"
    elif is_arcade and not has_live_music_text:
        identity = "entertainment_arcade_venue"
        subtype = "arcade_and_games_bar"
    elif is_rooftop and not has_club_core_text:
        identity = "rooftop_lounge"
        subtype = "upscale_rooftop_lounge" if _contains_any(desc_l, upscale_terms) else "rooftop_bar"
    elif (primary_cat == "Live Music Venue" or osm_cat == "music_venue" or ("jazz" in text_all) or ("concert" in desc_l)):
        identity = "live_music_venue"
        if "jazz" in text_all or "bebop" in text_all:
            subtype = "jazz_club"
        elif _contains_any(text_all, ("rock", "indie", "punk")):
            subtype = "indie_rock_live_venue"
        elif "piano" in text_all:
            subtype = "piano_lounge"
        else:
            subtype = "live_music_hall"
    elif is_cocktail:
        identity = "cocktail_lounge"
        if p8_subtype == "billiards_and_dj_lounge":
            subtype = "billiards_and_dj_lounge"
        elif "speakeasy" in text_all or "hidden" in desc_l:
            subtype = "speakeasy_cocktail_bar"
        elif _contains_any(desc_l, upscale_terms):
            subtype = "upscale_cocktail_lounge"
        else:
            subtype = "craft_cocktail_bar"
        identity = "cocktail_lounge"
        if "speakeasy" in text_all or "hidden" in desc_l:
            subtype = "speakeasy_cocktail_bar"
        elif _contains_any(desc_l, upscale_terms):
            subtype = "upscale_cocktail_lounge"
        else:
            subtype = "craft_cocktail_bar"
    elif osm_cat in ("theatre", "arts_centre") or (primary_cat == "Entertainment / Activity" and has_theatrical_arts):
        identity = "performing_arts_venue"
        subtype = "theater_and_cabaret"
    elif primary_cat == "Nightclub / Dance Club":
        # Nightclub tag WITHOUT real club description or music enrichment
        identity = "unverified_nightclub_candidate"
        subtype = "unverified_osm_nightclub" if osm_cat == "nightclub" else "unverified_bar_tagged_nightclub"
    elif is_pub_or_dive:
        identity = "irish_or_neighborhood_pub"
        if "irish" in text_all:
            subtype = "irish_pub"
        elif "dive" in text_all:
            subtype = "dive_bar"
        else:
            subtype = "neighborhood_pub"
    elif primary_cat == "Entertainment / Activity":
        identity = "entertainment_activity_venue"
        subtype = "cultural_or_activity_space"
    elif primary_cat == "Casual Bar / Pub":
        identity = "neighborhood_casual_bar"
        subtype = "casual_neighborhood_bar"
    elif osm_cat == "restaurant":
        identity = "restaurant_bar"
        subtype = "dining_and_drinks"

    # Secondary experiences (explicitly distinct from primary venue identity)
    if identity not in ("dedicated_nightclub", "hybrid_club_live_venue", "lgbtq_dedicated_nightclub"):
        if "dancing" in desc_l or "dancefloor" in desc_l or (house_music and house_freq in ("recurring", "occasional")):
            secondary.append("weekend_dancing" if _contains_any(desc_l, weekend_terms) else "secondary_dancing")
    if live_dj and dj_freq in ("recurring", "occasional"):
        secondary.append("recurring_live_dj" if dj_freq == "recurring" else "occasional_live_dj")
    elif "live dj" in desc_l or "dj " in desc_l or "djs" in desc_l:
        secondary.append("weekend_live_dj" if _contains_any(desc_l, weekend_terms) else "dj_programming")
    if has_live_music_text and identity != "live_music_venue":
        secondary.append("live_music")
    if has_theatrical_arts and identity != "performing_arts_venue":
        secondary.append("live_performances")
    if is_cocktail and identity not in ("cocktail_lounge", "rooftop_lounge"):
        secondary.append("craft_cocktails")
    if is_rooftop and identity != "rooftop_lounge":
        secondary.append("rooftop_access")
    if open_late:
        secondary.append("late_night")
    # LGBTQ+ is preserved as a secondary attribute for clubs so it still surfaces in optional preference filtering
    if lgbtq and identity not in ("lgbtq_community_bar", "lgbtq_dedicated_nightclub"):
        secondary.append("lgbtq_space")
    elif lgbtq and identity == "lgbtq_dedicated_nightclub":
        secondary.append("lgbtq_space")  # Always mark so LGBTQ+ optional preference filter works
    if cheap_drinks:
        secondary.append("happy_hour" if cheap_type == "happy_hour_specials" else "affordable_drinks")

    # Programming cadence (preparing intelligence layer for future date-aware filtering)
    if identity in ("dedicated_nightclub", "hybrid_club_live_venue", "lgbtq_dedicated_nightclub"):
        if house_freq == "recurring" or dj_freq == "recurring" or has_club_core_text or p8_cadence in ("dedicated", "recurring") or "techno" in genres_l or _contains_any(text_all, ("techno", "dance club", "nightclub")):
            cadence = "dedicated"
        elif house_freq == "occasional" or dj_freq == "occasional":
            cadence = "dedicated" if ("techno" in genres_l or has_club_core_text or p8_cadence in ("dedicated", "recurring")) else "occasional"
        elif p8_cadence in ("weekend_only", "occasional"):
            cadence = p8_cadence
        else:
            cadence = "dedicated" if p8_ev_conf >= 0.40 else "unknown"
    elif _contains_any(desc_l, weekend_terms) or (
        identity in ("sports_bar", "wine_bar") and ("dj" in desc_l or "dancing" in desc_l) and _contains_any(desc_l, ("friday", "saturday", "weekend"))
    ):
        cadence = "weekend_only"
    elif house_freq == "occasional" or dj_freq == "occasional" or _contains_any(desc_l, ("occasional", "select nights", "monthly")):
        cadence = "occasional"
    elif house_freq == "recurring" or dj_freq == "recurring" or _contains_any(
        desc_l, ("regular club nights", "nightly", "every night", "weekly", "recurring")
    ) or identity == "comedy_club":
        cadence = "recurring"
    elif identity in ("live_music_venue", "jazz_club") and has_real_desc:
        cadence = "dedicated"
    else:
        cadence = "unknown"

    # Contradiction detection (preserve original category cleanly while flagging conflict)
    contradiction_reason = ""
    if primary_cat == "Nightclub / Dance Club" and identity in (
        "wine_bar", "sports_bar", "comedy_club", "brewery_taproom", "specialty_performance_space"
    ):
        contradiction_reason = f"Dataset category '{primary_cat}' contradicts evidence identifying venue as {_IDENTITY_LABELS.get(identity, identity)}."
    elif primary_cat == "Nightclub / Dance Club" and identity in ("lgbtq_community_bar", "community_social_bar"):
        contradiction_reason = f"Dataset category '{primary_cat}' overstates dedicated club focus; evidence indicates {_IDENTITY_LABELS.get(identity, identity)}."

    # Independent evidence sources & calibrated evidence_confidence (0.0 to 1.0)
    evidence_sources: List[str] = []
    ev_conf = 0.0
    if has_real_desc:
        evidence_sources.append("verified_description")
        ev_conf += 0.30 if len(desc_l) >= 55 else 0.18
    if website_grounded:
        evidence_sources.append("website_grounded_review")
        ev_conf += 0.14
    if has_music_enrich:
        evidence_sources.append("music_and_crowd_enrichment")
        ev_conf += 0.20
    if has_hours_enrich:
        evidence_sources.append("operating_hours_enrichment")
        ev_conf += 0.11
    if has_lgbtq_enrich:
        evidence_sources.append("lgbtq_verification")
        ev_conf += 0.08
    if has_final_enrich:
        evidence_sources.append("pricing_and_door_enrichment")
        ev_conf += 0.08
    if is_curated:
        evidence_sources.append("curated_editorial_profile")
        ev_conf += 0.09
    if cls_status == "verified" and not contradiction_reason:
        evidence_sources.append("verified_classification")
        ev_conf += 0.08
    if non_circular_tags:
        evidence_sources.append("non_circular_vibe_tags")
        ev_conf += 0.04
    if osm_cat not in ("unknown", "bar") or primary_cat != "Other / Unknown":
        if not evidence_sources:
            evidence_sources.append("category_prior_only")
            ev_conf += 0.14 if osm_cat != "unknown" else 0.08
        else:
            evidence_sources.append("osm_category")
            ev_conf += 0.04

    if contradiction_reason:
        # Category trust penalized, though description itself may still be trusted for true identity
        if not has_real_desc:
            ev_conf = max(0.08, ev_conf - 0.15)

    ev_conf = round(min(1.0, max(0.0, ev_conf)), 4)
    category_only = (evidence_sources == ["category_prior_only"]) or (
        not has_real_desc and not has_music_enrich and not website_grounded and not is_curated
    )

    # -------------------------------------------------------------------------
    # Independent 0-100 Continuous Affinity Scores for All 5 Primary Vibes
    # -------------------------------------------------------------------------
    base = _IDENTITY_BASE_AFFINITIES.get(identity, _IDENTITY_BASE_AFFINITIES["unclassified_venue"])
    scores = dict(base)

    # 1) Dance & Party affinity
    dp = scores["dance_party"]
    if house_music:
        dp += 7.5 if house_freq == "recurring" else (3.5 if house_freq == "occasional" else 1.5)
    if live_dj:
        dp += 5.5 if dj_freq == "recurring" else (2.5 if dj_freq == "occasional" else 1.5)
    if has_electronic_genre:
        dp += 4.0
    dp += min(8.0, 2.2 * _count_term_hits(desc_l, (
        "sound system", "audiotechnik", "techno", "dancefloor", "dance floor",
        "dance club", "dance parties", "club nights", "dj events", "vinyl room",
    )))
    if open_late:
        dp += 3.5 + (1.5 if closing_hr >= 28.0 else (0.75 if closing_hr >= 27.0 else 0.0))
    if young_crowd or "young professionals" in crowd_l or "college" in crowd_l:
        dp += 1.5
    if is_curated and identity in ("dedicated_nightclub", "hybrid_club_live_venue", "lgbtq_dedicated_nightclub"):
        dp += 2.5
    if "dancing" in non_circular_tags:
        dp += 2.5
    if cadence == "weekend_only" and identity not in ("dedicated_nightclub", "hybrid_club_live_venue", "lgbtq_dedicated_nightclub"):
        # Weekend dancing at a non-club stays clearly secondary
        dp = min(dp, 50.0)
    elif cadence == "occasional" and identity in ("dedicated_nightclub", "hybrid_club_live_venue", "lgbtq_dedicated_nightclub"):
        # Occasional programming within a club sits below dedicated nightly/resident clubs
        dp -= 6.5
    elif cadence == "occasional":
        dp = min(dp, 52.0)
    if identity == "unverified_nightclub_candidate":
        dp = min(dp, 54.0)
    scores["dance_party"] = round(min(97.0, max(0.0, dp)), 2)

    # 2) Social & Lively affinity (kept <= 84.5 without optional prefs so verified optional boosts remain meaningful)
    sl = scores["social_lively"]
    if cheap_drinks:
        sl += 4.5 if cheap_type == "regular_pricing" else 3.0
    if no_cover:
        sl += 4.0 if no_cover_type == "strict_free_entry" else 2.2
    if young_crowd or bool(crowd_l):
        sl += 2.5
    if open_late:
        sl += 2.5
    if live_dj:
        sl += 3.0 if dj_freq == "recurring" else 1.8
    sl += min(8.0, 2.0 * _count_term_hits(desc_l, (
        "lively", "party", "friends", "celebrating", "happy hour", "games", "tvs",
        "beer garden", "patio", "trivia", "social", "taproom", "pub", "karaoke", "crowd",
    )))
    if "casual" in non_circular_tags or "high-energy" in non_circular_tags:
        sl += 2.0
    if is_curated:
        sl += 1.5
    scores["social_lively"] = round(min(84.5, max(0.0, sl)), 2)

    # 3) Chill & Cocktails affinity
    cc = scores["chill_cocktails"]
    cc += min(11.0, 2.5 * _count_term_hits(desc_l, (
        "craft cocktail", "speakeasy", "mixology", "intimate", "candlelit", "cozy",
        "velvet", "wine", "bar du vin", "carafes", "dimly lit", "conversational",
        "hidden", "vinyl listening", "bespoke", "whiskey", "aperitivo",
    )))
    if "intimate" in non_circular_tags:
        cc += 2.5
    if is_curated and identity in ("cocktail_lounge", "wine_bar", "rooftop_lounge"):
        cc += 2.0
    if is_sports_bar or _contains_any(desc_l, ("32 tvs", "rave", "techno", "high-energy", "mosh")):
        cc -= 10.0
    scores["chill_cocktails"] = round(min(84.5, max(0.0, cc)), 2)

    # 4) Live Music affinity
    lm = scores["live_music"]
    if _contains_any(genres_l, ("jazz", "bebop", "blues", "bluegrass", "rock", "folk", "punk", "soul", "classical", "indie rock", "singer-songwriter")):
        lm += 7.0
    lm += min(11.0, 2.8 * _count_term_hits(desc_l, (
        "live music", "jazz", "bebop", "blues", "rock", "concert", "stage",
        "acoustic", "singer-songwriter", "band", "live bands", "percussion", "vinyl", "piano",
    )))
    if "live music" in non_circular_tags:
        lm += 3.0
    if "performances" in non_circular_tags:
        lm += 1.5
    if is_curated and identity in ("live_music_venue", "hybrid_club_live_venue"):
        lm += 2.0
    scores["live_music"] = round(min(94.0, max(0.0, lm)), 2)

    # 5) Dress Up affinity
    du = scores["dress_up"]
    du += min(14.0, 3.2 * _count_term_hits(desc_l, (
        "upscale", "elegant", "glamorous", "dress code", "rooftop", "penthouse",
        "skyline", "speakeasy", "velvet", "marble", "champagne", "refined",
        "hotel", "chic", "sophisticated", "candlelit", "craft cocktail", "mixology",
    )))
    if is_rooftop:
        du += 5.0
    if is_curated and identity in ("rooftop_lounge", "cocktail_lounge"):
        du += 3.0
    b_min = pd.to_numeric(row.get("budget_min"), errors="coerce")
    b_max = pd.to_numeric(row.get("budget_max"), errors="coerce")
    if pd.notna(b_max) and float(b_max) >= 95.0:
        du += 5.0
    elif pd.notna(b_min) and float(b_min) >= 60.0:
        du += 3.0
    if "upscale" in non_circular_tags:
        du += 3.0
    if is_pub_or_dive or is_brewery or is_sports_bar or cheap_drinks:
        du -= 10.0
    scores["dress_up"] = round(min(92.0, max(0.0, du)), 2)

    # Supported atmosphere & activities score (0.0 to 1.0) per vibe, grounded in independent signals
    atmo_scores = _compute_atmosphere_scores(
        identity=identity,
        cadence=cadence,
        has_real_desc=has_real_desc,
        has_music_enrich=has_music_enrich,
        house_music=house_music,
        live_dj=live_dj,
        open_late=open_late,
        lgbtq=lgbtq,
        cheap_drinks=cheap_drinks,
        no_cover=no_cover,
        young_crowd=young_crowd,
        is_rooftop=is_rooftop,
        is_cocktail=is_cocktail,
        has_theatrical_arts=has_theatrical_arts,
        has_live_music_text=has_live_music_text,
        non_circular_tags=non_circular_tags,
        ev_conf=ev_conf,
        desc_l=desc_l,
    )

    return {
        "primary_venue_identity": identity,
        "primary_venue_identity_label": _IDENTITY_LABELS.get(identity, identity),
        "granular_subtype": subtype,
        "secondary_experiences": secondary,
        "programming_cadence": cadence,
        "evidence_sources": evidence_sources,
        "evidence_confidence": ev_conf,
        "is_category_only_evidence": category_only,
        "has_real_description": has_real_desc,
        "category_contradiction": bool(contradiction_reason),
        "contradiction_reason": contradiction_reason,
        "non_circular_vibe_tags": non_circular_tags,
        "vibe_affinity_dance_party": scores["dance_party"],
        "vibe_affinity_social_lively": scores["social_lively"],
        "vibe_affinity_chill_cocktails": scores["chill_cocktails"],
        "vibe_affinity_live_music": scores["live_music"],
        "vibe_affinity_dress_up": scores["dress_up"],
        "atmo_score_dance_party": atmo_scores["dance_party"],
        "atmo_score_social_lively": atmo_scores["social_lively"],
        "atmo_score_chill_cocktails": atmo_scores["chill_cocktails"],
        "atmo_score_live_music": atmo_scores["live_music"],
        "atmo_score_dress_up": atmo_scores["dress_up"],
    }


def _compute_atmosphere_scores(
    *,
    identity: str,
    cadence: str,
    has_real_desc: bool,
    has_music_enrich: bool,
    house_music: bool,
    live_dj: bool,
    open_late: bool,
    lgbtq: bool,
    cheap_drinks: bool,
    no_cover: bool,
    young_crowd: bool,
    is_rooftop: bool,
    is_cocktail: bool,
    has_theatrical_arts: bool,
    has_live_music_text: bool,
    non_circular_tags: List[str],
    ev_conf: float,
    desc_l: str,
) -> Dict[str, float]:
    """Computes continuous 0.0-1.0 atmosphere & activity support per primary vibe."""
    conf_lift = 0.14 * ev_conf

    # Dance & Party atmosphere
    dp_a = 0.25 + conf_lift
    if identity in ("dedicated_nightclub", "hybrid_club_live_venue", "lgbtq_dedicated_nightclub"):
        dp_a += 0.25
    elif identity == "lgbtq_community_bar":
        dp_a += 0.12
    elif identity in ("wine_bar", "sports_bar", "brewery_taproom", "comedy_club"):
        dp_a -= 0.10
    if house_music:
        dp_a += 0.12
    if live_dj:
        dp_a += 0.10
    if open_late:
        dp_a += 0.09
    if has_theatrical_arts:
        dp_a += 0.05
    if cadence == "weekend_only":
        dp_a = min(dp_a, 0.58)

    # Social & Lively atmosphere
    sl_a = 0.28 + conf_lift
    if identity in ("sports_bar", "brewery_taproom", "irish_or_neighborhood_pub", "lgbtq_community_bar", "karaoke_bar", "entertainment_arcade_venue"):
        sl_a += 0.22
    if cheap_drinks:
        sl_a += 0.10
    if no_cover:
        sl_a += 0.08
    if young_crowd:
        sl_a += 0.07
    if live_dj or open_late:
        sl_a += 0.06
    if is_rooftop:
        sl_a += 0.05

    # Chill & Cocktails atmosphere
    cc_a = 0.24 + conf_lift
    if identity in ("cocktail_lounge", "wine_bar", "rooftop_lounge"):
        cc_a += 0.25
    if is_cocktail:
        cc_a += 0.10
    if "intimate" in non_circular_tags:
        cc_a += 0.08
    if _contains_any(desc_l, ("candlelit", "cozy", "conversational", "speakeasy", "vinyl listening")):
        cc_a += 0.12
    if identity in ("dedicated_nightclub", "sports_bar"):
        cc_a -= 0.12

    # Live Music atmosphere
    lm_a = 0.22 + conf_lift
    if identity in ("live_music_venue", "hybrid_club_live_venue"):
        lm_a += 0.26
    elif identity in ("performing_arts_venue", "comedy_club"):
        lm_a += 0.12
    if has_live_music_text:
        lm_a += 0.14
    if has_music_enrich:
        lm_a += 0.08
    if "live music" in non_circular_tags or "performances" in non_circular_tags:
        lm_a += 0.06

    # Dress Up atmosphere
    du_a = 0.22 + conf_lift
    if identity in ("rooftop_lounge", "cocktail_lounge", "wine_bar"):
        du_a += 0.25
    if is_rooftop:
        du_a += 0.12
    if is_cocktail:
        du_a += 0.08
    if _contains_any(desc_l, ("upscale", "elegant", "dress code", "glamorous", "velvet", "marble", "hotel", "skyline", "rooftop", "speakeasy", "craft cocktail")):
        du_a += 0.14
    if cheap_drinks or identity in ("sports_bar", "brewery_taproom"):
        du_a -= 0.12

    return {
        "dance_party": round(min(0.95, max(0.05, dp_a)), 4),
        "social_lively": round(min(0.95, max(0.05, sl_a)), 4),
        "chill_cocktails": round(min(0.95, max(0.05, cc_a)), 4),
        "live_music": round(min(0.95, max(0.05, lm_a)), 4),
        "dress_up": round(min(0.95, max(0.05, du_a)), 4),
    }


def derive_venue_intelligence(row: Mapping[str, Any]) -> Dict[str, Any]:
    """Derives the full Phase 8B intelligence dictionary for a single venue row."""
    return _classify_identity_and_signals(row)


def enrich_venue_intelligence(df: pd.DataFrame) -> pd.DataFrame:
    """
    Appends derived Phase 8B intelligence columns to a venue DataFrame without
    altering original primary_category or vibe_tags classifications.
    """
    if df is None or df.empty:
        return df
    records = df.to_dict("records")
    intel_rows = [_classify_identity_and_signals(r) for r in records]
    intel_df = pd.DataFrame(intel_rows, index=df.index)
    out = df.copy()
    for col in intel_df.columns:
        out[col] = intel_df[col]
    return out
