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
