"""
AfterDark NYC — Venue Photography Infrastructure (Phase 6D)
Resolves venue hero imagery with strict provenance separation:
1. Authentic venue photograph from an authorized source
2. Locally stored category-specific atmosphere photography
3. Branded category artwork fallback
"""

import json
import os
import pandas as pd

CATEGORY_IMAGE_SLUGS = {
    "Nightclub / Dance Club": "nightclub",
    "Cocktail Bar / Lounge": "cocktail_bar",
    "Casual Bar / Pub": "casual_bar",
    "Live Music Venue": "live_music",
    "Rooftop Bar": "rooftop_bar",
    "Entertainment / Activity": "entertainment",
}

CATEGORY_ARTWORK_ICONS = {
    "Nightclub / Dance Club": "dance_party",
    "Cocktail Bar / Lounge": "chill_cocktails",
    "Casual Bar / Pub": "social_lively",
    "Live Music Venue": "live_music",
    "Rooftop Bar": "rooftop",
    "Entertainment / Activity": "dress_up",
}

LOCAL_CATEGORY_DIR = os.path.join("assets", "images", "categories")
CACHE_PATH = os.path.join("data", "cache", "venue_images.json")
_MEMORY_CACHE = {}


def _load_disk_cache():
    if not os.path.exists(CACHE_PATH):
        return {}
    try:
        with open(CACHE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _is_valid_url(val):
    if pd.isna(val) or not val:
        return False
    s = str(val).strip()
    if not s or s.lower() in ("nan", "none", "null"):
        return False
    return s.startswith(("http://", "https://", "/assets/"))


def _find_local_category_photo(category):
    slug = CATEGORY_IMAGE_SLUGS.get(category)
    if not slug or not os.path.isdir(LOCAL_CATEGORY_DIR):
        return None
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        candidate = os.path.join(LOCAL_CATEGORY_DIR, f"{slug}{ext}")
        if os.path.isfile(candidate):
            return f"/assets/images/categories/{slug}{ext}"
    return None


def resolve_venue_image(venue_row, category_color="#A855F7"):
    """
    Resolves hero media for a venue without fabricating URLs or mislabeling stock imagery.
    Returns dict: {source_type, url, caption, is_authentic, icon, color, category}
    """
    vid = str(venue_row.get("id", "")).strip()
    category = str(venue_row.get("primary_category", "Nightlife")).strip()

    if vid and vid in _MEMORY_CACHE:
        return _MEMORY_CACHE[vid]

    # 1. Authentic venue photograph from authorized field or local cache
    for col in ("authorized_photo_url", "photo_url", "image_url"):
        val = venue_row.get(col) if hasattr(venue_row, "get") else None
        if _is_valid_url(val):
            res = {
                "source_type": "authentic",
                "url": str(val).strip(),
                "caption": "Authentic venue photo",
                "is_authentic": True,
                "icon": CATEGORY_ARTWORK_ICONS.get(category, "open_late"),
                "color": category_color,
                "category": category,
            }
            if vid:
                _MEMORY_CACHE[vid] = res
            return res

    disk_cache = _load_disk_cache()
    if vid and vid in disk_cache and _is_valid_url(disk_cache[vid].get("url")):
        entry = disk_cache[vid]
        res = {
            "source_type": "authentic",
            "url": entry["url"],
            "caption": entry.get("caption", "Authentic venue photo"),
            "is_authentic": True,
            "icon": CATEGORY_ARTWORK_ICONS.get(category, "open_late"),
            "color": category_color,
            "category": category,
        }
        _MEMORY_CACHE[vid] = res
        return res

    # 2. Locally stored category-specific atmosphere photography
    local_cat_url = _find_local_category_photo(category)
    if local_cat_url:
        res = {
            "source_type": "atmosphere",
            "url": local_cat_url,
            "caption": "Representative atmosphere",
            "is_authentic": False,
            "icon": CATEGORY_ARTWORK_ICONS.get(category, "open_late"),
            "color": category_color,
            "category": category,
        }
        if vid:
            _MEMORY_CACHE[vid] = res
        return res

    # 3. Branded category artwork fallback
    res = {
        "source_type": "artwork",
        "url": None,
        "caption": "Branded category artwork",
        "is_authentic": False,
        "icon": CATEGORY_ARTWORK_ICONS.get(category, "open_late"),
        "color": category_color,
        "category": category,
    }
    if vid:
        _MEMORY_CACHE[vid] = res
    return res


# AfterDark subtype atmosphere integration

SUBTYPE_ATMOSPHERES = {
    "underground_techno_club": "techno",
    "house_and_electronic_club": "electronic",
    "global_rhythm_dance_club": "dance",
    "dedicated_dance_club": "dance",
    "lgbtq_dance_club": "lgbtq",
    "theatrical_dance_nightclub": "dance",
    "multi_room_club_and_live_venue": "electronic",
    "speakeasy_cocktail_bar": "speakeasy",
    "upscale_cocktail_lounge": "upscale-lounge",
    "craft_cocktail_bar": "craft-cocktail",
    "wine_bar": "wine",
    "wine_bar_bistro": "wine",
    "dive_bar": "dive",
    "irish_pub": "pub",
    "neighborhood_pub": "pub",
    "sports_bar": "sports",
    "sports_bar_with_weekend_dj": "sports",
    "craft_brewery_taproom": "brewery",
    "beer_garden": "brewery",
    "jazz_club": "jazz",
    "piano_lounge": "jazz",
    "indie_rock_live_venue": "live-music",
    "live_music_hall": "live-music",
    "upscale_rooftop_lounge": "rooftop",
    "rooftop_bar": "rooftop",
    "arcade_and_games_bar": "arcade",
    "karaoke_lounge": "karaoke",
    "casual_neighborhood_bar": "neighborhood",
    "community_social_bar": "neighborhood",
    "lgbtq_neighborhood_bar": "neighborhood",
}

CATEGORY_ATMOSPHERES = {
    "Nightclub / Dance Club": "dance",
    "Cocktail Bar / Lounge": "craft-cocktail",
    "Casual Bar / Pub": "neighborhood",
    "Live Music Venue": "live-music",
    "Rooftop Bar": "rooftop",
}

_original_resolve_venue_image = resolve_venue_image

def resolve_venue_image(venue_row, category_color="#A855F7"):
    category = str(venue_row.get("primary_category", "Nightlife")).strip()
    subtype = str(venue_row.get("granular_subtype", "")).strip().lower()

    authorized_url = venue_row.get("authorized_photo_url")
    if _is_valid_url(authorized_url):
        return {
            "source_type": "authentic",
            "url": str(authorized_url).strip(),
            "caption": "Authentic venue photo",
            "is_authentic": True,
            "icon": CATEGORY_ARTWORK_ICONS.get(category, "open_late"),
            "color": category_color,
            "category": category,
        }

    slug = SUBTYPE_ATMOSPHERES.get(subtype)
    if not slug:
        slug = CATEGORY_ATMOSPHERES.get(category)

    if slug:
        filename = slug + ".webp"
        path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "assets", "images", "atmospheres", filename
        )

        if os.path.isfile(path):
            return {
                "source_type": "atmosphere",
                "url": "/assets/images/atmospheres/" + filename,
                "caption": "AI-generated atmosphere inspiration",
                "is_authentic": False,
                "icon": CATEGORY_ARTWORK_ICONS.get(category, "open_late"),
                "color": category_color,
                "category": category,
            }

    safe_row = venue_row.copy()
    for col in ("photo_url", "image_url", "authorized_photo_url", "id"):
        safe_row[col] = ""

    return _original_resolve_venue_image(
        safe_row, category_color=category_color
    )


# AfterDark additional atmosphere fallbacks
CATEGORY_ATMOSPHERES.update({
    "Entertainment/Activity": "live-music",
    "Entertainment / Activity": "live-music",
    "Other/Unknown": "neighborhood",
    "Other / Unknown": "neighborhood",
})

SUBTYPE_ATMOSPHERES.update({
    "theater_and_cabaret": "live-music",
    "standup_comedy_club": "live-music",
    "cultural_or_activity_space": "live-music",
    "general_nightlife": "neighborhood",
})
