"""
app.py

AFTERDARK NYC - Plotly Dash Nightlife Intelligence Dashboard
Group Project for Python Analytics Presentation (November 30, 2026)

Architecture:
- Plotly Dash (Strictly Dash, NOT Streamlit)
- Gunicorn entrypoint: server = app.server (for Render deployment)
- Data engine decoupled in data_loader.py
- Near-black and vibrant purple/neon green theme matching reference design
"""

import os
import time
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
from html import escape as escape_html
import re
import urllib.parse
import requests
import dash
from dash import html, dcc, Input, Output, State, ctx, no_update
import plotly.express as px
import auth_service
import favorites_service

# AfterDark Plotly thread safety
import threading

_plotly_render_lock = threading.RLock()

def _safe_plotly(chart_function, *args, **kwargs):
    with _plotly_render_lock:
        return chart_function(*args, **kwargs)


import plotly.graph_objects as go
import pandas as pd

import secrets
from flask import session as flask_session, redirect as flask_redirect, request as flask_request, has_request_context

import data_loader as dl
import routing_service
import itinerary_service
import outfit_service
import venue_image_service
import playlist_service
import spotify_service

# -----------------------------------------------------------------------------
# 1. APP INITIALIZATION & SERVER HOOK
# -----------------------------------------------------------------------------
app = dash.Dash(
    __name__,
    title="AFTERDARK NYC | Nightlife Intelligence",
    update_title=None,
    suppress_callback_exceptions=True,
    meta_tags=[
        {"name": "viewport", "content": "width=device-width, initial-scale=1.0"}
    ]
)
server = app.server  # Required for Render deployment via `gunicorn app:server`

# AFTERDARK PWA FOUNDATION
from flask import send_from_directory as _pwa_send
from pathlib import Path as _PwaPath
app.index_string = app.index_string.replace('</head>', '<link rel="manifest" href="/assets/afterdark.webmanifest"><meta name="theme-color" content="#130E1D"><link rel="apple-touch-icon" href="/assets/afterdark-icon-192.png"><script>if(location.search.indexOf("spotify_auth=")!==-1){document.documentElement.classList.add("ad-spotify-returning");setTimeout(function(){document.documentElement.classList.remove("ad-spotify-returning");},6000);}</script></head>')
@server.route('/afterdark-sw.js')
def afterdark_service_worker():
    response = _pwa_send(str(_PwaPath(__file__).resolve().parent), 'afterdark-sw.js', mimetype='application/javascript')
    response.headers['Cache-Control'] = 'no-cache'
    return response

if not server.secret_key:
    server.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)


def _get_or_create_sid():
    if not has_request_context():
        return None
    if "ad_sid" not in flask_session:
        flask_session["ad_sid"] = secrets.token_urlsafe(16)
    return flask_session["ad_sid"]


@server.route("/spotify/login")
def spotify_login():
    sid = _get_or_create_sid()
    auth_url, oauth_state = spotify_service.build_authorize_url()
    if not auth_url:
        return flask_redirect("/?spotify_auth=error&reason=not_configured")
    flask_session["spotify_oauth_state"] = oauth_state
    return flask_redirect(auth_url)


@server.route("/spotify/callback")
def spotify_callback():
    sid = _get_or_create_sid()
    err = flask_request.args.get("error")
    if err:
        return flask_redirect(f"/?spotify_auth=error&reason={err}")
    expected_state = flask_session.pop("spotify_oauth_state", None)
    got_state = flask_request.args.get("state")
    if not expected_state or got_state != expected_state:
        return flask_redirect("/?spotify_auth=error&reason=invalid_state")
    code = flask_request.args.get("code")
    if not code:
        return flask_redirect("/?spotify_auth=error&reason=missing_code")
    token_data, tok_err = spotify_service.exchange_code_for_token(code)
    if tok_err or not token_data:
        return flask_redirect("/?spotify_auth=error&reason=token_exchange_failed")
    spotify_service.store_session_tokens(sid, token_data)
    return flask_redirect("/?spotify_auth=success")

# Load core datasets
df_clean = dl.load_clean_data()
df_recs = dl.load_full_matching_data()

# Dropdown choices
BOROUGH_OPTIONS = [
    {"label": "All Covered Boroughs", "value": "All"},
    {"label": "Manhattan", "value": "Manhattan"},
    {"label": "Brooklyn", "value": "Brooklyn"},
    {"label": "Queens", "value": "Queens"}
]

CATEGORY_OPTIONS = [{"label": "All Categories", "value": "All"}] + [
    {"label": cat, "value": cat}
    for cat in sorted(df_clean["primary_category"].unique())
]

PRICE_OPTIONS = [
    {"label": "All Budgets", "value": "All"},
    {"label": "Under $40", "value": "under_40"},
    {"label": "$40–$75", "value": "40_75"},
    {"label": "$75–$100", "value": "75_100"},
    {"label": "$100+", "value": "100_plus"},
    {"label": "Budget Unavailable", "value": "unavailable"},
]
BUDGET_FILTER_OPTIONS = PRICE_OPTIONS

VIBE_ITEMS = [
    {"label": "💃 Dancing", "value": "dancing"},
    {"label": "⚡ High-Energy", "value": "high-energy"},
    {"label": "🍺 Casual", "value": "casual"},
    {"label": "🕯️ Intimate", "value": "intimate"},
    {"label": "🍸 Upscale", "value": "upscale"},
    {"label": "🎸 Live Music", "value": "live music"},
    {"label": "🎨 Creative", "value": "creative"},
    {"label": "🎭 Performances", "value": "performances"}
]

# Phase 3: Personalized Matching Options
PRIMARY_VIBE_OPTIONS = [
    {
        "label": html.Div(
            className="vibe-card-inner",
            children=[
                html.Div(
                    className="vibe-card-header",
                    children=[
                        html.Span(
                            className="vibe-card-icon",
                            style={
                                "WebkitMaskImage": f"url('/assets/icons/{v_id}.svg')",
                                "maskImage": f"url('/assets/icons/{v_id}.svg')",
                            },
                        ),
                        html.Span(cfg["title"], className="vibe-card-name")
                    ]
                ),
                html.P(cfg["tagline"], className="vibe-card-desc")
            ]
        ),
        "value": v_id
    }
    for v_id, cfg in dl.PRIMARY_VIBES.items()
]

# Phase 3.3 Dropdown Options (Where are we going? & What's your budget?)
BOROUGH_DROPDOWN_OPTIONS = [
    {"label": "Anywhere in NYC", "value": "All"},
    {"label": "Manhattan", "value": "Manhattan"},
    {"label": "Brooklyn", "value": "Brooklyn"},
    {"label": "Queens", "value": "Queens"}
]
BOROUGH_PILL_OPTIONS = BOROUGH_DROPDOWN_OPTIONS  # Backward compatibility alias

BUDGET_DROPDOWN_OPTIONS = [
    {"label": "Any Budget", "value": "All"},
    {"label": "Under $40", "value": "under_40"},
    {"label": "$40–$75", "value": "40_75"},
    {"label": "$75–$100", "value": "75_100"},
    {"label": "$100+", "value": "100_plus"}
]
BUDGET_PILL_OPTIONS = BUDGET_DROPDOWN_OPTIONS  # Backward compatibility alias

def svg_icon(icon_name, extra_class=""):
    cls = f"ad-icon {extra_class}".strip()
    return html.Span(
        className=cls,
        style={
            "WebkitMaskImage": f"url('/assets/icons/{icon_name}.svg')",
            "maskImage": f"url('/assets/icons/{icon_name}.svg')",
        },
    )

# Phase 3.3 Exact 10 Optional Tags Vocabulary (Active + Muted Coming Soon)
def _build_optional_tag_icon(tag_id):
    if tag_id == "lgbtq":
        return html.Img(src="/assets/icons/lgbtq.svg", className="tag-chip-icon tag-chip-icon-lgbtq", alt="")
    return html.Span(
        className="tag-chip-icon",
        style={
            "WebkitMaskImage": f"url('/assets/icons/{tag_id}.svg')",
            "maskImage": f"url('/assets/icons/{tag_id}.svg')",
        },
    )

OPTIONAL_TAG_OPTIONS = []
for tag in dl.TARGET_10_OPTIONAL_TAGS:
    if tag["supported"]:
        OPTIONAL_TAG_OPTIONS.append({
            "label": html.Span(
                [
                    _build_optional_tag_icon(tag["id"]),
                    html.Span(tag["label"], className="tag-chip-text")
                ],
                className="tag-chip-inner"
            ),
            "value": tag["id"]
        })
    else:
        OPTIONAL_TAG_OPTIONS.append({
            "label": html.Span(
                [
                    _build_optional_tag_icon(tag["id"]),
                    html.Span(tag["label"], className="tag-chip-text"),
                    html.Span("Soon", className="tag-chip-soon")
                ],
                className="tag-chip-inner tag-chip-disabled-inner"
            ),
            "value": tag["id"],
            "disabled": True
        })

OPTIONAL_PREF_OPTIONS = OPTIONAL_TAG_OPTIONS  # Backward compatibility alias

# -----------------------------------------------------------------------------
# 1B. MAP HOVER TOOLTIP STYLING & BUILDERS
# -----------------------------------------------------------------------------
MAP_HOVERLABEL_STYLE = dict(
    bgcolor="#160D24",
    bordercolor="#7542A2",
    font=dict(family="Plus Jakarta Sans, sans-serif", size=12, color="#F8FAFC"),
    align="left"
)



# AfterDark enriched map tooltips

_MAP_VENUE_INTEL = {
    str(row["id"]): row
    for row in df_recs.to_dict("records")
}


def _map_clean_text(value):
    if value is None:
        return ""

    text = str(value).strip()

    if text.lower() in (
        "", "nan", "none", "null", "unknown",
        "unavailable", "not available", "[]", "{}", "<na>"
    ):
        return ""

    return text


def _map_label(value):
    text = _map_clean_text(value)
    text = text.replace("_", " ").strip()
    text = text.title()

    for old, new in [
        ("Lgbtq", "LGBTQ+"),
        ("Dj", "DJ"),
        ("Edm", "EDM"),
        ("Osm", "OSM")
    ]:
        text = text.replace(old, new)

    return text


def _map_list(value):
    import re
    import ast

    if isinstance(value, (list, tuple, set)):
        values = list(value)
    else:
        text = _map_clean_text(value)

        if not text:
            return []

        try:
            parsed = ast.literal_eval(text)
            values = (
                list(parsed)
                if isinstance(parsed, (list, tuple, set))
                else re.split(r"[,;|]", text)
            )
        except (ValueError, SyntaxError):
            values = re.split(r"[,;|]", text)

    result = []

    for item in values:
        item = _map_label(item)

        if item and item.lower() not in (
            "unknown", "none", "nan", "unverified",
            "not available", "not applicable"
        ) and item not in result:
            result.append(item)

    return result


def _build_enriched_map_tooltip(row, show_match=False):
    venue_id = str(row.get("id", ""))
    intel = _MAP_VENUE_INTEL.get(venue_id, {})

    name = escape_html(
        _map_clean_text(row.get("name")) or "Nightlife Venue"
    )

    category = _map_clean_text(
        intel.get("primary_category")
    ) or _map_clean_text(row.get("primary_category"))

    location = ", ".join(
        _map_clean_text(row.get(key))
        for key in ("neighborhood", "borough")
        if _map_clean_text(row.get(key))
    )

    subtype = _map_label(intel.get("granular_subtype"))

    category_only = str(
        intel.get("is_category_only_evidence", True)
    ).strip().lower() not in ("false", "0", "0.0")

    try:
        confidence = float(
            intel.get("evidence_confidence", 0)
        )
    except (ValueError, TypeError):
        confidence = 0

    supported = bool(intel) and not category_only and confidence >= 0.55

    lines = [f"<b>{name}</b>"]

    heading = category

    generic_subtypes = {
        "casual neighborhood bar",
        "neighborhood pub",
        "general nightlife",
        "cultural or activity space",
        "theater and cabaret"
    }

    specific_subtype = (
        bool(subtype)
        and subtype.lower() not in generic_subtypes
        and not subtype.lower().startswith("unverified")
    )

    if specific_subtype:
        heading = subtype if supported else subtype + " (inferred)"
    elif supported and subtype and not subtype.lower().startswith("unverified"):
        heading = subtype

    line2 = []

    if heading:
        line2.append(
            f"<span style='color:#D8B4FE;'>{escape_html(heading)}</span>"
        )

    if show_match:
        try:
            score = int(float(row.get("match_pct", 0)))

            if score > 0:
                line2.append(
                    f"<span style='color:#4ADE80;'>{score}% Match</span>"
                )
        except (ValueError, TypeError, OverflowError):
            pass

    if line2:
        lines.append(" &#8226; ".join(line2))

    if location:
        lines.append(
            f"<span style='color:#94A3B8;'>{escape_html(location)}</span>"
        )

    if supported:
        genres = _map_list(intel.get("phase8d_music_genres"))

        if not genres:
            genres = _map_list(intel.get("music_genres"))

        tags = _map_list(intel.get("non_circular_vibe_tags"))

        details = []

        for item in genres + tags:
            if item.lower() not in [x.lower() for x in details]:
                details.append(item)

        if details:
            detail_text = " &#8226; ".join(
                escape_html(item) for item in details[:3]
            )

            lines.append(
                f"<span style='color:#C084FC;'>{detail_text}</span>"
            )

    return "<br>".join(lines)


def build_overview_map_tooltip(row):
    return _build_enriched_map_tooltip(row, show_match=False)


def build_recs_map_tooltip(row):
    return _build_enriched_map_tooltip(row, show_match=True)






# -----------------------------------------------------------------------------
# 2. HELPER BUILDERS FOR REUSABLE UI CARDS
# -----------------------------------------------------------------------------
def build_kpi_card(value, label, badge_text, is_green=False):
    """Builds a styled KPI metric card matching the reference dashboard design."""
    val_str = f"{value:,}" if isinstance(value, int) else str(value)
    return html.Div(
        className=f"kpi-card {'green' if is_green else ''}",
        children=[
            html.Div(val_str, className="kpi-value"),
            html.Div(label, className="kpi-label"),
            html.Div(badge_text, className=f"kpi-badge {'green' if is_green else ''}")
        ]
    )

DEFAULT_LOCATION_STATE = {
    "source": None,
    "display_label": "No starting point selected",
    "resolved_coords": None,
    "validation_status": "empty",
    "message": "Choose 'Use My Location' or enter an address above to enable transit and driving directions.",
    "candidates": []
}


def get_geoapify_api_key():
    """
    Safely retrieves the Geoapify API key from:
    1. Process environment (GEOAPIFY_API_KEY, GEOCODING_API_KEY)
    2. Local .env file in the workspace
    3. Windows User Registry (HKCU\\Environment)
    Returns None if unconfigured. Never logs or prints the key.
    """
    key = os.environ.get("GEOAPIFY_API_KEY") or os.environ.get("GEOCODING_API_KEY")
    if key and str(key).strip():
        return str(key).strip()

    # Check local .env file in project directory
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        k = k.strip()
                        v = v.strip().strip("'\"")
                        if k in ("GEOAPIFY_API_KEY", "GEOCODING_API_KEY") and v:
                            os.environ[k] = v
                            return v
        except Exception:
            pass

    # Check Windows Registry HKCU\Environment (User Environment Variables)
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as rk:
            for rk_name in ("GEOAPIFY_API_KEY", "GEOCODING_API_KEY"):
                try:
                    val, _ = winreg.QueryValueEx(rk, rk_name)
                    if val and str(val).strip():
                        clean_v = str(val).strip()
                        os.environ[rk_name] = clean_v
                        return clean_v
                except FileNotFoundError:
                    continue
    except Exception:
        pass

    return None


from collections import OrderedDict
import copy

_GEOAPIFY_CACHE = OrderedDict()
_GEOAPIFY_CACHE_LOCK = threading.Lock()
_GEOAPIFY_CACHE_MAX = 128
_GEOAPIFY_CACHE_TTL = 900.0  # 15 minutes


def _normalize_geo_query(q):
    return " ".join(str(q or "").strip().lower().split())


def geocode_address_geoapify(query, api_key=None, timeout=6.0):
    """
    Geocodes an NYC address using Geoapify Geocoding API with NYC bounding & bias.
    Reads key from get_geoapify_api_key().
    Never invents coordinates. Distinguishes auth errors, network failures, and missing keys.
    Uses a bounded, expiring in-memory cache for successful resolutions only.
    """
    clean_text = str(query).strip() if query else ""
    norm_key = _normalize_geo_query(clean_text) if api_key is None and clean_text else None
    if norm_key:
        now = time.monotonic()
        with _GEOAPIFY_CACHE_LOCK:
            entry = _GEOAPIFY_CACHE.get(norm_key)
            if entry is not None:
                ts, cached_res = entry
                if now - ts < _GEOAPIFY_CACHE_TTL:
                    _GEOAPIFY_CACHE.move_to_end(norm_key)
                    return copy.deepcopy(cached_res)
                del _GEOAPIFY_CACHE[norm_key]

    res = _geocode_address_geoapify_uncached(query, api_key=api_key, timeout=timeout)
    if norm_key and isinstance(res, dict) and res.get("validation_status") in ("valid", "ambiguous"):
        with _GEOAPIFY_CACHE_LOCK:
            _GEOAPIFY_CACHE[norm_key] = (time.monotonic(), copy.deepcopy(res))
            _GEOAPIFY_CACHE.move_to_end(norm_key)
            while len(_GEOAPIFY_CACHE) > _GEOAPIFY_CACHE_MAX:
                _GEOAPIFY_CACHE.popitem(last=False)
    return res


def _geocode_address_geoapify_uncached(query, api_key=None, timeout=6.0):
    """
    Geocodes an NYC address using Geoapify Geocoding API with NYC bounding & bias.
    Reads key from get_geoapify_api_key().
    Never invents coordinates. Distinguishes auth errors, network failures, and missing keys.
    """
    key = api_key if api_key is not None else get_geoapify_api_key()
    clean_text = str(query).strip() if query else ""

    if not key or not str(key).strip():
        return {
            "source": "address",
            "display_label": clean_text,
            "resolved_coords": None,
            "validation_status": "unconfigured",
            "message": "Address lookup is temporarily unavailable. You can still use your current location.",
            "candidates": []
        }

    url = "https://api.geoapify.com/v1/geocode/search"
    params = {
        "text": clean_text,
        "apiKey": str(key).strip(),
        # NYC Metropolitan bounding box: min_lon, min_lat, max_lon, max_lat
        "filter": "rect:-74.25909,40.477399,-73.700272,40.917577",
        # Proximity bias centered in central Manhattan (Midtown)
        "bias": "proximity:-73.9855,40.7484",
        "limit": 5,
        "format": "json"
    }
    headers = {"User-Agent": "AfterDarkNYC-StudentProject/1.5"}

    try:
        resp = requests.get(url, params=params, headers=headers, timeout=timeout)

        # Distinguish authentication errors
        if resp.status_code in (401, 403):
            return {
                "source": "address",
                "display_label": clean_text,
                "resolved_coords": None,
                "validation_status": "auth_error",
                "message": "Address lookup authentication failed (invalid or unauthorized API key). Please check GEOAPIFY_API_KEY.",
                "candidates": []
            }

        # Distinguish rate limit errors
        if resp.status_code == 429:
            return {
                "source": "address",
                "display_label": clean_text,
                "resolved_coords": None,
                "validation_status": "rate_limited",
                "message": "Address lookup rate limit reached. Please try again shortly or use your current location.",
                "candidates": []
            }

        # Distinguish remote service errors
        if resp.status_code >= 500:
            return {
                "source": "address",
                "display_label": clean_text,
                "resolved_coords": None,
                "validation_status": "service_error",
                "message": f"Geocoding service temporarily unavailable (status {resp.status_code}). Please use your current location.",
                "candidates": []
            }

        resp.raise_for_status()
        data = resp.json()

    except requests.exceptions.Timeout:
        return {
            "source": "address",
            "display_label": clean_text,
            "resolved_coords": None,
            "validation_status": "timeout",
            "message": "The address search timed out. Please try again or use your current location.",
            "candidates": []
        }
    except requests.exceptions.ConnectionError:
        return {
            "source": "address",
            "display_label": clean_text,
            "resolved_coords": None,
            "validation_status": "network_error",
            "message": "Network connection to geocoding service failed. Please check your internet connection or use your current location.",
            "candidates": []
        }
    except requests.exceptions.RequestException:
        return {
            "source": "address",
            "display_label": clean_text,
            "resolved_coords": None,
            "validation_status": "network_error",
            "message": "Address search failed due to a network error. You can still use your current location.",
            "candidates": []
        }
    except Exception:
        return {
            "source": "address",
            "display_label": clean_text,
            "resolved_coords": None,
            "validation_status": "service_error",
            "message": "Address lookup encountered an unexpected response. You can still use your current location.",
            "candidates": []
        }

    results = data.get("results", [])
    if not results:
        return {
            "source": "address",
            "display_label": clean_text,
            "resolved_coords": None,
            "validation_status": "not_found",
            "message": "We couldn't find that address. Please check it and try again.",
            "candidates": []
        }

    def clean_formatted(item):
        fmt = item.get("formatted") or f"{item.get('address_line1', '')}, {item.get('city', 'New York')}, NY"
        fmt = fmt.replace(", United States of America", "").replace(", United States", "")
        return fmt.strip()

    if len(results) == 1:
        top = results[0]
        label = clean_formatted(top)
        return {
            "source": "address",
            "display_label": label,
            "resolved_coords": {"lat": float(top["lat"]), "lon": float(top["lon"])},
            "validation_status": "valid",
            "message": f"Starting from: {label}",
            "candidates": []
        }

    # Multiple results returned
    top = results[0]
    top_conf = top.get("rank", {}).get("confidence", 0)
    second_conf = results[1].get("rank", {}).get("confidence", 0) if len(results) > 1 else 0

    if top_conf >= 0.95 and second_conf < 0.65:
        label = clean_formatted(top)
        return {
            "source": "address",
            "display_label": label,
            "resolved_coords": {"lat": float(top["lat"]), "lon": float(top["lon"])},
            "validation_status": "valid",
            "message": f"Starting from: {label}",
            "candidates": []
        }

    # Plausible ambiguous results: extract candidates
    candidates = []
    seen = set()
    for item in results[:4]:
        label = clean_formatted(item)
        coords = (round(float(item["lat"]), 4), round(float(item["lon"]), 4))
        if coords not in seen and label:
            seen.add(coords)
            candidates.append({
                "display_name": label,
                "lat": float(item["lat"]),
                "lon": float(item["lon"])
            })

    if len(candidates) <= 1:
        top = results[0]
        label = clean_formatted(top)
        return {
            "source": "address",
            "display_label": label,
            "resolved_coords": {"lat": float(top["lat"]), "lon": float(top["lon"])},
            "validation_status": "valid",
            "message": f"Starting from: {label}",
            "candidates": []
        }

    return {
        "source": "address",
        "display_label": clean_text,
        "resolved_coords": None,
        "validation_status": "ambiguous",
        "message": "Multiple locations found. Please select the correct one.",
        "candidates": candidates
    }


def validate_and_resolve_address(text, geocode_fn=None):
    """
    Validates user address input and attempts resolution via geocoding service.
    Accepts an optional geocode_fn to allow dependency injection during testing.
    Never invents coordinates.
    """
    if not text or not str(text).strip():
        return {
            "source": "address",
            "display_label": "",
            "resolved_coords": None,
            "validation_status": "error",
            "message": "Please enter an NYC address, neighborhood, or landmark.",
            "candidates": []
        }

    clean_text = str(text).strip()
    if len(clean_text) < 3:
        return {
            "source": "address",
            "display_label": clean_text,
            "resolved_coords": None,
            "validation_status": "error",
            "message": "Address is too short. Please enter a valid NYC street address, landmark, or coordinates.",
            "candidates": []
        }

    # Check if the user entered explicit coordinates (e.g. '40.7128, -74.0060')
    coord_match = re.match(r"^([+-]?\d+(?:\.\d+)?)\s*,\s*([+-]?\d+(?:\.\d+)?)$", clean_text)
    if coord_match:
        try:
            lat = float(coord_match.group(1))
            lon = float(coord_match.group(2))
            if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
                return {
                    "source": "address",
                    "display_label": f"Coordinates ({lat:.4f}, {lon:.4f})",
                    "resolved_coords": {"lat": lat, "lon": lon},
                    "validation_status": "valid",
                    "message": f"Starting from: Coordinates ({lat:.4f}, {lon:.4f})",
                    "candidates": []
                }
        except (ValueError, TypeError):
            pass

    # Call the geocoding service
    fn = geocode_fn or geocode_address_geoapify
    return fn(clean_text)


def build_google_maps_directions_url(orig_lat, orig_lon, dest_lat, dest_lon, travelmode="transit"):
    """Builds a secure, properly URL-encoded Google Maps Directions URL with verified coordinates."""
    origin_param = urllib.parse.quote(f"{orig_lat},{orig_lon}")
    dest_param = urllib.parse.quote(f"{dest_lat},{dest_lon}")
    return f"https://www.google.com/maps/dir/?api=1&origin={origin_param}&destination={dest_param}&travelmode={travelmode}"


def build_travel_comparison_ui(venue_id, starting_location=None, comparison_result=None):
    return None


def build_recommendation_card(row, starting_location=None, comparison_store=None, rank=None, favorite_ids=None):
    """Builds an individual recommendation venue card with verified evidence, directions buttons, travel comparison, and rank badge."""
    venue_id = str(row.get("id", row.name))
    safe_id = venue_id.replace("/", "_").replace("\\", "_")
    comp_result = comparison_store.get(venue_id) if comparison_store else None
    travel_comp_ui = build_travel_comparison_ui(venue_id, starting_location=starting_location, comparison_result=comp_result)

    vibe_tags_val = row.get("vibe_tags", "")
    if pd.notna(vibe_tags_val) and str(vibe_tags_val).strip() and str(vibe_tags_val).strip().lower() not in ("nan", "none"):
        vibe_pills = [
            html.Span(f"#{v.strip()}", className="vibe-tag-pill")
            for v in str(vibe_tags_val).split(",")
            if v.strip() and v.strip().lower() not in ("nan", "none", "uncataloged")
        ]
    else:
        vibe_pills = []
    cat_color = dl.CATEGORY_COLORS.get(row.get("primary_category"), "#A855F7")
    
    # Resolve external link with priority: Official Website -> Instagram -> Facebook -> Google Search
    url, ext_link_label, ext_link_type = dl.resolve_venue_external_link(row)

    is_curated = bool(row.get("is_curated", False))
    match_score = float(row.get("match_score", 0.0) or 0.0)
    ev_conf = float(row.get("evidence_confidence", 0.0) or 0.0)
    cat_only_ev = bool(row.get("is_category_only_evidence", False))
    expl = str(row.get("match_explanation", ""))

    # Calibrated match badges requiring both high continuous affinity and independent evidence
    if "not yet cataloged" in expl:
        badge_label = "Limited Venue Info"
        badge_class = "badge-details-needed"
    elif match_score >= 0.74:
        badge_label = "Strong Vibe Match"
        badge_class = "badge-strong-match"
    elif match_score >= 0.48:
        badge_label = "Good Match"
        badge_class = "badge-good-match"
    elif cat_only_ev or ev_conf < 0.25:
        badge_label = "Limited Venue Info"
        badge_class = "badge-details-needed"
    elif is_curated:
        badge_label = "Curated Spot"
        badge_class = "badge-curated-spot"
    else:
        badge_label = "Explore This Spot"
        badge_class = "badge-explore-spot"

    # AfterDark independent evidence indicator
    evidence_label = (
        "Category-based estimate"
        if cat_only_ev
        else "Detailed venue information"
        if ev_conf >= 0.55
        else "Partial venue information"
    )

    # Rank badge and featured styling logic
    card_classes = ["rec-card"]
    rank_badge = None
    if rank is not None:
        if rank <= 5:
            card_classes.append("rec-card-featured")
            rank_badge = html.Span(f"#{rank} TOP PICK", className=f"rec-rank-badge rank-{rank}")
        else:
            card_classes.append("rec-card-secondary")
            if rank == 6:
                card_classes.append("rec-card-separator-above")
            rank_badge = html.Span(f"#{rank}", className="rec-rank-badge secondary")

    # Robust description handling (hide generic category+neighborhood placeholders)
    desc_val = row.get("description")
    desc = str(desc_val).strip() if pd.notna(desc_val) and str(desc_val).strip() and str(desc_val).strip().lower() not in ("nan", "none") else ""
    generic_placeholder = f"{row.get('primary_category', 'Nightlife venue')} in {row.get('neighborhood', 'NYC')}, {row.get('borough', 'Manhattan')}."
    if desc == generic_placeholder:
        desc = ""

    # Directions buttons logic (Transit & Driving)
    is_origin_resolved = (
        starting_location is not None
        and starting_location.get("validation_status") == "valid"
        and starting_location.get("resolved_coords") is not None
        and isinstance(starting_location.get("resolved_coords"), dict)
        and "lat" in starting_location["resolved_coords"]
        and "lon" in starting_location["resolved_coords"]
    )

    venue_lat = row.get("latitude")
    venue_lon = row.get("longitude")

    if is_origin_resolved and pd.notna(venue_lat) and pd.notna(venue_lon):
        orig_lat = starting_location["resolved_coords"]["lat"]
        orig_lon = starting_location["resolved_coords"]["lon"]
        transit_url = build_google_maps_directions_url(orig_lat, orig_lon, venue_lat, venue_lon, travelmode="transit")
        driving_url = build_google_maps_directions_url(orig_lat, orig_lon, venue_lat, venue_lon, travelmode="driving")

        transit_btn = html.A(
            [svg_icon("train", "ad-icon-white"), "Subway Directions"],
            href=transit_url,
            target="_blank",
            rel="noopener noreferrer",
            className="btn-direction btn-transit",
            title=f"Open Google Maps subway directions from {starting_location.get('display_label', 'starting point')} to {row.get('name')}",
            **{"data-dir-mode": "transit"},
        )
        driving_btn = html.A(
            [svg_icon("car", "ad-icon-white"), "Driving Directions"],
            href=driving_url,
            target="_blank",
            rel="noopener noreferrer",
            className="btn-direction btn-driving",
            title=f"Open Google Maps driving directions from {starting_location.get('display_label', 'starting point')} to {row.get('name')}",
            **{"data-dir-mode": "driving"},
        )
    else:
        # Determine specific explanation for why directions are disabled
        status = starting_location.get("validation_status") if starting_location else "empty"
        if not starting_location or status == "empty":
            why_disabled = "Choose a starting location above ('Use My Location' or enter an address) to get directions."
        elif status in ("unconfigured", "unresolved"):
            why_disabled = "Address lookup is temporarily unavailable. You can still use your current location."
        elif status == "not_found":
            why_disabled = "We couldn't find that address. Please check it and try again."
        elif status == "ambiguous":
            why_disabled = "Multiple locations found. Please select the correct one above."
        elif status in ("auth_error", "network_error", "timeout", "service_error", "rate_limited", "error"):
            why_disabled = starting_location.get("message", "Address lookup failed. Please use your current location.")
        else:
            why_disabled = "Directions disabled: origin location coordinates unresolved."

        transit_btn = html.A(
            [svg_icon("train"), "Subway Directions"],
            href="#",
            className="btn-direction btn-direction-disabled",
            title=why_disabled,
            **{"data-dir-mode": "transit", "aria-disabled": "true"},
        )
        driving_btn = html.A(
            [svg_icon("car"), "Driving Directions"],
            href="#",
            className="btn-direction btn-direction-disabled",
            title=why_disabled,
            **{"data-dir-mode": "driving", "aria-disabled": "true"},
        )

    # Approx. Night Out Budget (Admission + 2 drinks per person, rounded outward to nearest $5, excluding transportation)
    raw_estimate = str(row.get("budget_estimate", "")).strip()
    has_estimate = bool(raw_estimate and raw_estimate != "Budget unavailable" and raw_estimate != "nan" and raw_estimate != "None")

    if has_estimate:
        est_str = raw_estimate if raw_estimate.endswith("*") else f"{raw_estimate}*"
        tier = str(row.get("pricing_confidence", "A")).strip().upper()
        if tier == "B":
            tier_badge_text = "Estimated"
            tier_badge_class = "badge-tier-b"
            tier_tooltip = "Tier B · Estimated: Based on credible third-party reporting (admission + 2 drinks). Excludes taxes, tips, and transportation."
        elif tier == "C":
            tier_badge_text = "Approximate estimate"
            tier_badge_class = "badge-tier-c"
            tier_tooltip = "Tier C · Approximate estimate: Modeled from comparable venues in this category and neighborhood (admission + 2 drinks). Excludes taxes, tips, and transportation."
        else:
            tier_badge_text = "Verified estimate"
            tier_badge_class = "badge-tier-a"
            tier_tooltip = "Tier A · Verified estimate: Based on current published venue pricing (admission + 2 drinks). Excludes taxes, tips, and transportation."

        budget_content = html.Div(
            className="rec-budget-block",
            children=[
                html.Div(
                    className="rec-budget-price-row",
                    children=[
                        html.Span("Est. night out:", className="rec-budget-label"),
                        html.Span(est_str, className="rec-budget-amount")
                    ]
                ),
                html.Div(
                    tier_badge_text,
                    className=f"rec-budget-confidence {tier_badge_class}",
                    title=tier_tooltip
                )
            ]
        )
    else:
        budget_content = html.Div(
            className="rec-budget-block",
            children=[
                html.Div(
                    className="rec-budget-price-row",
                    children=[
                        html.Span("Est. night out:", className="rec-budget-label"),
                        html.Span("Budget unavailable", className="rec-budget-unavailable")
                    ]
                )
            ]
        )

    matched_raw = row.get("matched_tags")
    matched_pills = []
    if isinstance(matched_raw, (list, tuple)):
        for mt in matched_raw:
            mt_str = str(mt).strip()
            if mt_str:
                matched_pills.append(
                    html.Span(
                        [html.Span("✓ ", className="rec-match-check"), mt_str],
                        className="vibe-tag-pill rec-matched-tag-pill"
                    )
                )

    return html.Div(
        id=f"rec-card-{safe_id}",
        className=" ".join(card_classes),
        **{"data-venue-id": venue_id},
        children=[
            # 1. Ranking label & match quality indicator
            html.Div(
                className="rec-top-meta-row",
                children=[
                    rank_badge if rank_badge else html.Span(),
                    html.Div(
                        [
                            html.Div(
                                badge_label,
                                className=f"rec-match-badge {badge_class}"
                            ),
                            html.Span(
                                evidence_label,
                                className="ad-match-evidence",
                                title="Evidence coverage, separate from compatibility"
                            )
                        ],
                        className="ad-match-badge-stack"
                    )
                ]
            ),
            # 2. Prominent venue name
            html.H4(str(row.get("name", "Unnamed Venue")), className="rec-name"),
            # 3. Neighborhood & borough with location icon
            html.Div(
                [svg_icon("map_pin"), f"{row.get('neighborhood', 'NYC')}, {row.get('borough', 'Manhattan')}"],
                className="rec-location"
            ),
            # 4. Venue category in subtle colored text
            html.Div(
                str(row.get("primary_category", "Nightlife")),
                className="rec-category-text",
                style={"color": cat_color}
            ),
            # 5. Short venue description (3-line clamp, reserves space when empty)
            html.P(desc, className="rec-desc rec-desc-clamped"),
            # 6. Matching preference & vibe tags (reserves space when empty)
            html.Div(matched_pills + vibe_pills, className="rec-vibes-row"),
            # 7. Est. Night Out budget & Website button
            html.Div(
                className="rec-footer",
                children=[
                    budget_content,
                    html.A(
                        ext_link_label,
                        href=url,
                        target="_blank",
                        rel="noopener noreferrer",
                        className="btn-neon"
                    )
                ]
            ),
            # 8. Compact Directions & More Details controls
            html.Div(
                className="rec-controls-row",
                children=[
                    html.Button(
                        [svg_icon("map_pin"), "Directions"],
                        type="button",
                        className="rec-summary-btn rec-toggle-directions",
                    ),
                    html.Button(
                        [svg_icon("target"), "More Details"],
                        type="button",
                        className="rec-summary-btn rec-toggle-details",
                    ),
                ],
            ),
            html.Div(
                className="rec-expand-panel rec-directions-panel",
                children=[
                    html.Div(
                        className="rec-actions-section",
                        children=[
                            html.Div(
                                className="rec-directions-row",
                                children=[transit_btn, driving_btn],
                                **({"data-vlat": str(venue_lat), "data-vlon": str(venue_lon)} if (pd.notna(venue_lat) and pd.notna(venue_lon)) else {}),
                            ),
                            travel_comp_ui,
                        ],
                    )
                ],
            ),
            html.Div(
                className="rec-expand-panel rec-details-panel",
                children=[
                    html.Div(
                        className="rec-more-details-body",
                        children=[
                            *([html.P(desc, className="rec-desc-full")] if desc else []),
                            html.Div(
                                f"Est. Night Out: {est_str} ({tier_badge_text})" if has_estimate else "Est. Night Out: Budget unavailable",
                                className="rec-explanation-full",
                                style={"marginBottom": "6px"}
                            ),
                            html.Div(
                                [svg_icon("target"), f"{expl or 'Verified NYC destination.'}"],
                                className="rec-explanation-full",
                            ),
                        ],
                    )
                ],
            ),
            html.Div(
                className="rec-select-night-row",
                children=[
                    html.Button(
                        [svg_icon("dressy", "ad-icon-white"), "Make This My Night"],
                        id={"type": "btn-make-my-night", "index": str(venue_id)},
                        type="button",
                        className="btn-make-my-night",
                    )
                ],
            ),
        ]
    )

# -----------------------------------------------------------------------------
# 3. PAGE VIEW 1: NIGHTLIFE OVERVIEW (FULL 1,956 DATASET)
# -----------------------------------------------------------------------------
def get_page_overview():
    return html.Div(
        id="page-overview-container",
        className="page-view-container",
        style={"display": "none"},
        children=[
            # Top KPI metrics row
            html.Div(id="overview-kpis-container", className="kpi-grid"),
            html.Div(
                id="overview-selected-venue",
                style={"display": "none"}
            ),


            # Cross-filter toolbar
            html.Div(
                className="filter-row overview-filter-row",
                children=[
                    html.Div(
                        className="filter-group",
                        children=[
                            html.Span("Borough", className="filter-label"),
                            dcc.Dropdown(
                                id="overview-borough-filter",
                                options=BOROUGH_OPTIONS,
                                value="All",
                                clearable=False,
                                style={"width": "100%"}
                            )
                        ]
                    ),
                    html.Div(
                        className="filter-group",
                        children=[
                            html.Span("Category", className="filter-label"),
                            dcc.Dropdown(
                                id="overview-category-filter",
                                options=CATEGORY_OPTIONS,
                                value="All",
                                clearable=False,
                                style={"width": "100%"}
                            )
                        ]
                    ),
                    html.Div(
                        className="filter-group",
                        children=[
                            html.Span("Neighborhood", className="filter-label"),
                            dcc.Dropdown(
                                id="overview-neighborhood-filter",
                                options=[{"label": "All Neighborhoods", "value": "All"}],
                                value="All",
                                clearable=False,
                                style={"width": "100%"}
                            )
                        ]
                    ),
                    html.Div(
                        className="filter-group overview-search-group",
                        children=[
                            dcc.Input(
                                id="overview-search-input",
                                type="text",
                                placeholder="Search venue, address...",
                                className="search-input",
                                debounce=True
                            )
                        ]
                    ),
                    html.Button(
                        [svg_icon("reset", "ad-icon-reset"), "Reset Filters"],
                        id="overview-reset-btn",
                        className="btn-reset-outline"
                    )
                ]
            ),

            # Centerpiece Geospatial Map Card
            html.Div(
                className="dash-card map-card",
                children=[
                    html.Div(
                        className="map-header",
                        children=[
                            html.Div([
                                html.H3("Explore NYC Nightlife", className="card-title"),
                                html.P(
                                    "Discover nightlife across Manhattan, Brooklyn, and Queens. Select a venue to plan your night.",
                                    className="card-subtitle"
                                )
                            ]),
                            html.Div(id="overview-map-count-badge", className="kpi-badge green")
                        ]
                    ),
                    dcc.Graph(
                        id="overview-map",
                        style={"height": "560px", "width": "100%"},
                        config={"displayModeBar": True, "scrollZoom": True}
                    )
                ]
            ),

            # Bottom Analytics Charts (Category distribution & Top Neighborhoods)
            html.Div(
                className="two-col-layout",
                children=[
                    html.Div(
                        className="dash-card",
                        children=[
                            html.Div([
                                html.H4("Nightlife Category Distribution", className="card-title"),
                                html.P("Click any category bar to cross-filter the map and metrics", className="card-subtitle")
                            ]),
                            dcc.Graph(
                                id="overview-category-chart",
                                style={"height": "320px"},
                                config={"displayModeBar": False}
                            )
                        ]
                    ),
                    html.Div(
                        className="dash-card",
                        children=[
                            html.Div([
                                html.H4("Top Nightlife Neighborhoods", className="card-title"),
                                html.P("Click any neighborhood bar to focus spatial view", className="card-subtitle")
                            ]),
                            dcc.Graph(
                                id="overview-neighborhood-chart",
                                style={"height": "320px"},
                                config={"displayModeBar": False}
                            )
                        ]
                    )
                ]
            )
        ]
    )

# -----------------------------------------------------------------------------
# 4. PAGE VIEW 2: FIND YOUR NIGHT (MAKE THE NIGHT YOURS)
# -----------------------------------------------------------------------------
def get_page_recs():
    return html.Div(
        id="page-recs-container",
        className="page-view-container",
        style={"display": "none"},
        children=[
            # Section Header: Make the Night Yours.
            html.Div(
                className="dash-card recs-hero-card",
                children=[
                    html.H2(
                        [
                            "Make the Night ",
                            html.Span("Yours.", className="brand-accent-text")
                        ],
                        className="page-header-title"
                    ),
                    html.P(
                        "Your vibe. Your city. Your perfect night out.",
                        className="page-header-subtitle"
                    )
                ]
            ),

            # Streamlined Matching Questionnaire Card
            html.Div(
                className="recs-questionnaire-card",
                children=[
                    # 1. Primary Vibe (6 cards)
                    html.Div(
                        className="recs-section-block",
                        children=[
                            html.Div("1. What's your vibe tonight?", className="recs-question-title"),
                            html.Div("Set the mood for your night.", className="recs-question-subtitle"),
                            dcc.RadioItems(
                                id="recs-primary-vibe-radio",
                                options=PRIMARY_VIBE_OPTIONS,
                                value="dance_party",
                                inline=True,
                                className="vibe-cards-grid"
                            ),
                            # Surprise Me Re-roll Action (shown when Surprise Me is selected)
                            html.Div(
                                id="recs-surprise-controls-container",
                                className="surprise-controls-row",
                                style={"display": "none"},
                                children=[
                                    html.Button(
                                        [html.Span("🎲", style={"marginRight": "6px"}), "Roll Another Surprise"],
                                        id="recs-btn-surprise-reroll",
                                        className="btn-surprise-reroll",
                                        title="Generate an alternate cross-category surprise selection"
                                    ),
                                    html.Span(
                                        "Click to generate a fresh cross-category surprise mix respecting your filters.",
                                        style={"fontSize": "11px", "color": "#94A3B8"}
                                    )
                                ]
                            )
                        ]
                    ),

                    # 2. Borough & Budget Side-by-Side Row
                    html.Div(
                        className="recs-borough-budget-row",
                        children=[
                            # Left: Where are we going?
                            html.Div(
                                className="recs-dropdown-col",
                                children=[
                                    html.Label("2. Where are we going?", className="recs-field-label"),
                                    dcc.Dropdown(
                                        id="recs-borough-filter",
                                        options=BOROUGH_DROPDOWN_OPTIONS,
                                        value="All",
                                        clearable=False,
                                        className="recs-compact-dropdown"
                                    )
                                ]
                            ),
                            # Right: What's your budget?
                            html.Div(
                                className="recs-dropdown-col",
                                children=[
                                    html.Label("3. What's your budget?", className="recs-field-label"),
                                    dcc.Dropdown(
                                        id="recs-price-filter",
                                        options=BUDGET_DROPDOWN_OPTIONS,
                                        value="All",
                                        clearable=False,
                                        className="recs-compact-dropdown"
                                    ),
                                    html.Div(
                                        "Approx. Night Out Budget: admission + 2 drinks (excludes tips & transit)",
                                        className="recs-budget-helper"
                                    )
                                ]
                            )
                        ]
                    ),

                    # 3. Optional Tag Chips: Anything specific?
                    html.Div(
                        className="recs-tags-section",
                        children=[
                            html.Div(
                                className="recs-tags-header",
                                children=[
                                    html.Div([
                                        html.Div("Anything specific?", className="recs-question-title"),
                                        html.Div("Optional tags — select as many as you want", className="recs-question-subtitle")
                                    ]),
                                    html.Button(
                                        "Reset Filters",
                                        id="recs-btn-clear-tags",
                                        className="btn-clear-tags",
                                        title="Reset borough, budget, and optional tags"
                                    )
                                ]
                            ),
                            dcc.Checklist(
                                id="recs-optional-preferences",
                                options=OPTIONAL_TAG_OPTIONS,
                                value=[],
                                inline=True,
                                className="opt-tag-chips"
                            )
                        ]
                    ),

                    # 4. Separate Search & Collapsible More filters
                    html.Div(
                        className="recs-search-advanced-container recs-advanced-wrapper",
                        children=[
                            html.Div(
                                className="recs-search-row",
                                children=[
                                html.Div(
                                    className="recs-search-input-wrap",
                                    children=[
                                        svg_icon("search", "recs-search-icon"),
                                        dcc.Input(
                                            id="recs-search-input",
                                            type="text",
                                            placeholder="Have somewhere in mind?",
                                            className="recs-compact-search-input search-input recs-search-input-field",
                                            debounce=True
                                        )
                                    ]
                                )
                                ]
                            ),
                            html.Details(
                                className="recs-advanced-details advanced-filters-details",
                                children=[
                                    html.Summary("Advanced Filters ▾", className="recs-advanced-summary advanced-filters-summary"),
                                    html.Div(
                                        className="recs-advanced-dropdowns advanced-filters-content",
                                        children=[
                                            html.Div(
                                                className="recs-advanced-col advanced-filter-item",
                                                children=[
                                                    html.Label("Neighborhood", className="recs-field-sublabel filter-label"),
                                                    dcc.Dropdown(
                                                        id="recs-neighborhood-filter",
                                                        options=[{"label": "All Neighborhoods", "value": "All"}],
                                                        value="All",
                                                        clearable=False,
                                                        maxHeight=240,
                                                        placeholder="All Neighborhoods",
                                                        className="recs-compact-dropdown"
                                                    )
                                                ]
                                            ),
                                            html.Div(
                                                className="recs-advanced-col advanced-filter-item",
                                                children=[
                                                    html.Label("Category", className="recs-field-sublabel filter-label"),
                                                    dcc.Dropdown(
                                                        id="recs-category-filter",
                                                        options=[{"label": "All Categories", "value": "All"}] + [
                                                            {"label": c, "value": c} for c in sorted(df_recs["primary_category"].unique())
                                                        ],
                                                        value="All",
                                                        clearable=False,
                                                        placeholder="All Categories",
                                                        className="recs-compact-dropdown"
                                                    )
                                                ]
                                            )
                                        ]
                                    )
                                ]
                            )
                        ]
                    ),

                    # 5. Prominent Find My Night Action Button
                    html.Div(
                        className="find-night-action-row",
                        children=[
                            html.Button(
                                [
                                    html.Span("Find My Night", className="btn-find-night-text"),
                                    html.Span(" →", className="btn-find-night-arrow")
                                ],
                                id="recs-btn-find-night",
                                className="btn-find-my-night",
                                title="Find nightlife venues tailored to your vibe"
                            )
                        ]
                    ),

                    # Hidden wrapper for zero-space backward-compatibility elements
                    html.Div(
                        id="hidden-compatibility-wrapper",
                        style={
                            "display": "none !important",
                            "visibility": "hidden !important",
                            "height": "0px !important",
                            "width": "0px !important",
                            "maxHeight": "0px !important",
                            "maxWidth": "0px !important",
                            "margin": "0 !important",
                            "padding": "0 !important",
                            "overflow": "hidden !important",
                            "position": "absolute !important",
                            "pointerEvents": "none !important",
                            "opacity": "0 !important"
                        },
                        children=[
                            dcc.Store(id="recs-surprise-seed-store", storage_type="memory", data=0),
                            dcc.Checklist(id="recs-vibe-checklist", options=[], value=[], style={"display": "none"}),
                            html.Button(id="preset-party-btn", style={"display": "none"}),
                            html.Button(id="preset-lounge-btn", style={"display": "none"}),
                            html.Button(id="preset-music-btn", style={"display": "none"}),
                            html.Button(id="preset-casual-btn", style={"display": "none"}),
                            html.Button(id="preset-clear-btn", style={"display": "none"}),
                            html.Div(id="find-night-dummy", style={"display": "none"})
                        ]
                    )
                ]
            ),

            # Plan Your Night: Starting Location Card
            html.Div(
                className="dash-card plan-night-card",
                children=[
                    # Header
                    html.Div(
                        className="plan-night-header",
                        children=[
                            html.Div(
                                className="plan-night-title-group",
                                children=[
                                    html.H4([svg_icon("compass"), " PLAN YOUR NIGHT • STARTING LOCATION"], className="plan-night-title"),
                                    html.Span("Transit and driving-time comparisons coming soon.", className="plan-night-badge")
                                ]
                            )
                        ]
                    ),

                    # Location Selection Options Grid
                    html.Div(
                        className="plan-night-options-row",
                        children=[
                            # Option A: Browser Geolocation
                            html.Div(
                                className="plan-night-option",
                                children=[
                                    html.Div(
                                        className="plan-night-option-header",
                                        children=[
                                            svg_icon("crosshair"),
                                            html.Span("Use My Location", className="plan-night-option-title")
                                        ]
                                    ),
                                    html.P(
                                        "Request instant GPS location from your browser. Stored only temporarily in session memory; never tracked continuously.",
                                        className="plan-night-option-desc"
                                    ),
                                    html.Button(
                                        [svg_icon("crosshair", "ad-icon-white"), "Use My Location"],
                                        id="plan-night-use-geo-btn",
                                        className="btn-neon",
                                        style={"width": "100%", "justifyContent": "center"}
                                    )
                                ]
                            ),

                            # Option B: Enter an Address
                            html.Div(
                                className="plan-night-option",
                                children=[
                                    html.Div(
                                        className="plan-night-option-header",
                                        children=[
                                            svg_icon("building"),
                                            html.Span("Enter an Address", className="plan-night-option-title")
                                        ]
                                    ),
                                    html.P(
                                        "Enter an NYC street address, landmark, or direct latitude/longitude (e.g. 40.7308, -73.9973).",
                                        className="plan-night-option-desc"
                                    ),
                                    html.Div(
                                        className="plan-night-input-group",
                                        children=[
                                            dcc.Input(
                                                id="plan-night-address-input",
                                                type="text",
                                                placeholder="e.g. Washington Square Park or 40.7128, -74.0060",
                                                className="plan-night-input"
                                            ),
                                            html.Button(
                                                "Set Starting Point",
                                                id="plan-night-set-addr-btn",
                                                className="btn-neon",
                                                style={"whiteSpace": "nowrap", "padding": "7px 14px"}
                                            )
                                        ]
                                    )
                                ]
                            )
                        ]
                    ),

                    # Active Location Status Banner & Clear Button
                    html.Div(
                        className="plan-night-status-banner",
                        children=[
                            html.Div(id="plan-night-status-banner-content", className="status-banner-content"),
                            html.Button(
                                "✕ Clear Starting Point",
                                id="plan-night-clear-btn",
                                className="btn-clear-location",
                                style={"display": "none"}
                            )
                        ]
                    ),

                    # Hidden Stores for Session/Client Location State
                    dcc.Store(id="plan-night-location-store", storage_type="session", data=DEFAULT_LOCATION_STATE),
                    dcc.Store(id="plan-night-geo-store", storage_type="memory"),
                    dcc.Store(id="travel-comparison-store", storage_type="memory", data={}),
                    dcc.Store(id="selected-venue-store", storage_type="memory", data=None),
                    html.Div(id="map-nav-dummy", style={"display": "none"})
                ]
            ),

            # Recommendations Split View (Left: Map, Right: Cards Grid)
            html.Div(
                className="recs-split-layout",
                children=[
                    # Recommended Map
                    html.Div(
                        className="dash-card map-card",
                        children=[
                            html.Div(
                                className="map-header",
                                children=[
                                    html.Div([
                                        html.H4("Explore your matches.", className="card-title"),
                                        html.P("Find your next favorite spot.", className="card-subtitle")
                                    ]),
                                    html.Div(id="recs-count-badge", className="kpi-badge green")
                                ]
                            ),
                            dcc.Graph(
                                id="recs-map",
                                style={"height": "660px"},
                                config={"displayModeBar": False, "scrollZoom": True}
                            )
                        ]
                    ),

                    # Ranked Cards Grid
                    html.Div(
                        children=[
                            html.Div(
                                id="recs-results-header",
                                className="recs-results-header",
                                children=[
                                    html.H3("Your Night, Matched.", className="recs-results-title"),
                                    html.P(
                                        "Places that fit your vibe, picked from across NYC.",
                                        className="recs-results-subtitle"
                                    ),
                                    html.P(
                                        "*Est. Night Out includes estimated admission and two drinks. Estimates vary by event, drink selection, and cover charge.",
                                        className="recs-queue-budget-note"
                                    )
                                ]
                            ),
                            html.Div(
                                id="recs-cards-container",
                                className="recs-grid"
                            )
                        ]
                    )
                ]
            )
        ]
    )

# -----------------------------------------------------------------------------
# 5. PAGE VIEW 3: NEIGHBORHOOD INSIGHTS & ANALYTICS
# -----------------------------------------------------------------------------
def get_page_insights():
    return html.Div(
        id="page-insights-container",
        className="page-view-container",
        style={"display": "none"},
        children=[
            # Header
            html.Div(
                className="dash-card",
                style={"padding": "18px 22px", "background": "#15151b", "border": "1px solid #282832"},
                children=[
                    html.H3("Neighborhood Insights", className="card-title"),
                    html.P(
                        "Nightlife concentration, category mix, and borough distribution across Manhattan, Brooklyn, and Queens.",
                        className="card-subtitle"
                    )
                ]
            ),

            # Borough filter for insights
            html.Div(
                className="filter-row",
                children=[
                    html.Div(
                        className="filter-group",
                        children=[
                            html.Span("Analyze Borough:", className="filter-label"),
                            dcc.Dropdown(
                                id="insights-borough-filter",
                                options=BOROUGH_OPTIONS,
                                value="All",
                                clearable=False,
                                style={"width": "240px"}
                            )
                        ]
                    ),
                    html.Div(
                        html.Span(
                            f"Analytical dataset: {len(df_clean):,} NYC venues (Manhattan, Brooklyn & Queens) · Recommendation pool: {len(df_recs):,} venues",
                            style={"fontSize": "12px", "color": "#94A3B8"}
                        ),
                        style={"marginLeft": "auto"}
                    )
                ]
            ),

            # Charts Row 1: Top 15 density & Category breakdown
            html.Div(
                className="two-col-layout insights-charts-grid",
                children=[
                    html.Div(
                        className="dash-card",
                        children=[
                            dcc.Graph(
                                id="insights-density-chart",
                                responsive=True,
                                style={"height": "420px", "width": "100%"},
                                config={"displayModeBar": False, "responsive": True}
                            )
                        ]
                    ),
                    html.Div(
                        className="dash-card",
                        children=[
                            dcc.Graph(
                                id="insights-catmix-chart",
                                responsive=True,
                                style={"height": "356px", "width": "100%"},
                                config={"displayModeBar": False, "responsive": True}
                            ),
                            html.Div(
                                id="insights-catmix-legend",
                                className="insights-catmix-legend",
                                children=[
                                    html.Div(
                                        className="insights-catmix-legend-row",
                                        children=[
                                            html.Div(
                                                className="insights-catmix-legend-item",
                                                children=[
                                                    html.Span(className="insights-catmix-swatch", style={"backgroundColor": color}),
                                                    html.Span(cat, className="insights-catmix-label")
                                                ]
                                            )
                                            for cat, color in row_items
                                        ]
                                    )
                                    for row_items in (
                                        sorted(dl.CATEGORY_COLORS.items())[:4],
                                        sorted(dl.CATEGORY_COLORS.items())[4:],
                                    )
                                ]
                            )
                        ]
                    )
                ]
            ),

            # Charts Row 2: NYC Nightlife by Borough (Donut) & Category Comparison
            html.Div(
                className="two-col-layout insights-charts-grid",
                children=[
                    html.Div(
                        className="dash-card",
                        children=[
                            dcc.Graph(
                                id="insights-borough-donut",
                                responsive=True,
                                style={"height": "350px", "width": "100%"},
                                config={"displayModeBar": False, "responsive": True}
                            )
                        ]
                    ),
                    html.Div(
                        className="dash-card",
                        children=[
                            dcc.Graph(
                                id="insights-borough-chart",
                                responsive=True,
                                style={"height": "350px", "width": "100%"},
                                config={"displayModeBar": False, "responsive": True}
                            )
                        ]
                    )
                ]
            ),

            # Methodological Capabilities & Limitations Callout
            html.Div(
                className="insight-callout",
                children=[
                    html.H4("DATA CAPABILITIES & METHODOLOGICAL TRANSPARENCY", className="callout-title"),
                    html.Div(
                        className="callout-text",
                        children=[
                            html.P([
                                html.Strong("What the Data Establishes: "),
                                "Our dataset accurately maps the physical geographic density and spatial clustering of 2,366 verified nightlife establishments across Manhattan, Brooklyn, and Queens. "
                                "It establishes distinct nightlife character across corridors: East Village and Lower East Side maintain dense concentrations of historic casual pubs and craft cocktail bars; "
                                "North Brooklyn (Bushwick and Williamsburg) has become the epicenter for high-energy dance clubs, warehouse venues, and multidisciplinary live music spaces; "
                                "while Queens (Astoria, Sunnyside, Ridgewood, Long Island City) exhibits a vibrant mosaic of traditional pubs, beer gardens, microbreweries, and hyper-local music lounges."
                            ], style={"marginBottom": "8px"}),
                            html.P([
                                html.Strong("What the Data Cannot Establish: "),
                                "Because OpenStreetMap data does not provide real-time foot traffic telemetry, this dashboard cannot determine live venue crowd sizes, current line wait times, or door capacity limits. "
                                "Furthermore, all budget tiers are categorized as Unknown: without commercial POS integrations or paid ticketing APIs, drink prices and dynamic door covers cannot be responsibly stated without fabrication."
                            ], style={"marginBottom": "8px"}),
                            html.P([
                                html.Strong("Data Attribution & Sources: "),
                                "Geospatial venue features sourced from OpenStreetMap contributors (ODbL License). Borough administrative boundaries provided by the NYC Department of City Planning. "
                                "Verified venue metadata extracted from public venue domains."
                            ])
                        ]
                    )
                ]
            )
        ]
    )

def get_page_your_night():
    return html.Div(
        id="page-your-night-container",
        className="page-view-container yn-page",
        style={"display": "none"},
        children=[
            html.Div(
                id="your-night-content",
                className="yn-content-wrap",
                children=[
                    html.Button("Change Venue", id="your-night-change-btn", type="button", className="yn-change-btn", style={"display": "none"})
                ]
            )
        ]
    )


# -----------------------------------------------------------------------------
# 6. APP MAIN LAYOUT SHELL
# -----------------------------------------------------------------------------

def get_page_home():
    def card(id, title, subtitle, photo, cls="", action=""):
        return html.Button([
            html.Div(className="ad-home-photo " + photo),
            html.Div([
                html.Strong(title),
                html.Small(subtitle),
                html.Span(action, className="ad-editorial-link")
            ], className="ad-home-copy")
        ], id=id, className="ad-home-card " + cls)

    boroughs = [
        ("Manhattan", "Iconic & electric"),
        ("Brooklyn", "Creative & underground"),
        ("Queens", "Eclectic & local")
    ]

    return html.Div(
        id="page-home-container",
        className="ad-home",
        style={"display": "flex", "flexDirection": "column", "gap": "16px", "width": "100%", "maxWidth": "100%", "minWidth": "0"},
        children=[
            html.Div([
                html.Div(className="ad-home-photo ad-hero-photo"),
                html.Div([
                    html.Small("YOUR CITY. YOUR VIBE. YOUR NIGHT."),
                    html.H2("The city is yours tonight."),
                    html.P("From the first drink to the last dance."),
                    html.Button(
                        "Find My Night →",
                        id="home-find",
                        className="ad-home-cta"
                    )
                ], className="ad-hero-copy")
            ], className="ad-home-hero"),

            html.H3("What's your move?"),

            html.Div([
                card(
                    "home-match",
                    "Find your people.",
                    "A night matched to your energy.",
                    "ad-club-photo",
                    action="Find Your Night →"
                ),
                card(
                    "home-explore",
                    "Go somewhere new.",
                    "Find your next favorite spot.",
                    "ad-bar-photo",
                    action="Explore NYC →"
                )
            ], className="ad-home-two"),

            html.H3("Three boroughs. Endless nights."),

            html.Div([
                card(
                    "home-" + b.lower(),
                    b,
                    subtitle,
                    "ad-" + b.lower() + "-photo",
                    "ad-borough"
                )
                for b, subtitle in boroughs
            ], className="ad-home-three"),

            html.Button([
                html.Div([
                    html.Small("NO PLANS? NO PROBLEM."),
                    html.Strong("Leave it to the night."),
                    html.P("Surprise me with somewhere new.")
                ]),
                svg_icon("surprise_me", "ad-icon-dock")
            ], id="home-surprise",
               className="ad-home-surprise")
        ]
    )


app.layout = html.Div(
    className="app-shell",
    children=[
        # Top Navbar Header
        html.Header(
            className="top-navbar",
            children=[
                html.Div(
                    className="brand-section",
                    children=[
                        html.Div("🌙", className="brand-logo-icon"),
                        html.Div([
                            html.H1("AFTERDARK NYC", className="brand-title"),
                            html.Div("NIGHTLIFE INTELLIGENCE • MANHATTAN, BROOKLYN & QUEENS", className="brand-subtitle")
                        ])
                    ]
                ),
                html.Div(
                    className="nav-actions",
                    children=[
                        html.Div(
                            children=[
                                html.Span(className="badge-dot"),
                                "LIVE DATA • 2,366 VENUES"
                            ],
                            className="badge-pill-live"
                        ),
                        html.Span("Python Analytics • Nov 30, 2026", style={"fontSize": "12px", "color": "#64748B", "fontWeight": "600"})
                    ]
                )
            ]
        ),

        # Dashboard Body (Left Dock Sidebar + Main Stage)
        html.Div(
            className="dashboard-body",
            children=[
                # Compact Left Vertical Dock
                html.Nav(
                    className="sidebar-dock",
                    children=[
                        html.Div(
                            className="dock-menu",
                            children=[
                                html.Button([html.Span("⌂", className="ad-home-nav-icon"), html.Span("Home", className="ad-nav-label")], id="dock-btn-home", className="dock-item active", title="Home"),
                                html.Button(
                                    [svg_icon("folded_map", "ad-icon-dock"), html.Span("Explore", className="ad-nav-label")],
                                    id="dock-btn-overview",
                                    className="dock-item",
                                    title="Nightlife Overview (All 2,366 Venues)"
                                ),
                                html.Button(
                                    [svg_icon("dressy", "ad-icon-dock"), html.Span("Find My Night", className="ad-nav-label")],
                                    id="dock-btn-recs",
                                    className="dock-item",
                                    title="Find Your Night (175 Verified Venues)"
                                ),
                                html.Button(
                                    [svg_icon("bar_chart", "ad-icon-dock"), html.Span("Insights", className="ad-nav-label")],
                                    id="dock-btn-insights",
                                    className="dock-item",
                                    title="Neighborhood Insights & Analytics"
                                ),
                                html.Button(
                                    [html.Span(className="ad-account-nav-icon"), html.Span("Account", className="ad-nav-label")],
                                    id="dock-btn-account",
                                    className="dock-item",
                                    title="Account (Sign In / Register)"
                                )
                            ]
                        ),
                        html.Div(
                            html.Span("NYC", style={"fontSize": "11px", "fontWeight": "800", "color": "#64748B"}),
                            style={"textAlign": "center", "paddingBottom": "6px"}
                        )
                    ]
                ),

                # Main Stage containing all page containers
                html.Main(
                    className="main-stage",
                    children=[
                        get_page_home(),
                        get_page_overview(),
                        get_page_recs(),
                        get_page_insights(),
                        get_page_your_night(),
                        auth_service.get_page_account()
                    ]
                ),
                dcc.Location(id="app-url", refresh=False),
                dcc.Store(id="favorites-store", data=None),
                dcc.Store(id="favorites-sync-dummy-store", data=0),
                html.Div(id="favorites-guest-toast", className="fav-guest-toast", style={"display": "none"}),
                dcc.Store(id="active-tab-store", storage_type="memory", data="home"),
                html.Div(id="scroll-top-dummy", style={"display": "none"}),
                html.Div(id="yn-loading-clear-dummy", style={"display": "none"}),
                html.Div(id="location-cards-sync-dummy", style={"display": "none"}),
                html.Div(id="url-sync-dummy", style={"display": "none"}),
                dcc.Store(id="your-night-selection-store", storage_type="session", data=None),
                dcc.Store(id="your-night-itinerary-store", storage_type="session", data=None),
                dcc.Store(id="your-night-outfit-store", storage_type="session", data="gender_neutral"),
                dcc.Store(id="your-night-playlist-store", storage_type="session", data=None),
                dcc.Store(id="your-night-spotify-save-store", storage_type="session", data=None)
            ]
        )
    ]
)

# -----------------------------------------------------------------------------
# 7. DASH CALLBACKS
# -----------------------------------------------------------------------------

# Callback A: Navigation Tab Switching
@app.callback(
    Output("page-home-container", "style"),
    Output("dock-btn-home", "className"),
    Output("page-overview-container", "style"),
    Output("page-recs-container", "style"),
    Output("page-insights-container", "style"),
    Output("page-your-night-container", "style"),
    Output("page-account-container", "style"),
    Output("dock-btn-overview", "className"),
    Output("dock-btn-recs", "className"),
    Output("dock-btn-insights", "className"),
    Output("dock-btn-account", "className"),
    Output("active-tab-store", "data"),
    Input("dock-btn-home", "n_clicks"),
    Input("home-find", "n_clicks"),
    Input("home-match", "n_clicks"),
    Input("home-explore", "n_clicks"),
    Input("home-manhattan", "n_clicks"),
    Input("home-brooklyn", "n_clicks"),
    Input("home-queens", "n_clicks"),
    Input("home-surprise", "n_clicks"),
    Input("dock-btn-overview", "n_clicks"),
    Input("dock-btn-recs", "n_clicks"),
    Input("dock-btn-insights", "n_clicks"),
    Input("dock-btn-account", "n_clicks"),
    Input("your-night-selection-store", "data"),
    Input("your-night-change-btn", "n_clicks"),
    Input("app-url", "search"),
    prevent_initial_call=False
)
def switch_active_tab(home, find, match, explore, manhattan, brooklyn, queens, surprise, btn_ov, btn_recs, btn_ins, btn_acc, yn_data, yn_change_clicks, url_search=None):
    ctx = dash.callback_context
    triggers = {item["prop_id"].split(".")[0]: item.get("value") for item in ctx.triggered}
    tab = None
    if triggers.get("dock-btn-home"):
        tab = "home"
    elif any(triggers.get(k) for k in ("dock-btn-recs", "home-find", "home-match", "home-surprise", "your-night-change-btn")):
        tab = "recs"
    elif triggers.get("dock-btn-insights"):
        tab = "insights"
    elif triggers.get("dock-btn-account"):
        tab = "account"
    elif any(triggers.get(k) for k in ("dock-btn-overview", "home-explore", "home-manhattan", "home-brooklyn", "home-queens")):
        tab = "overview"
    elif "your-night-selection-store" in triggers and yn_data and yn_data.get("venue_id"):
        tab = "your_night"
    elif "app-url" in triggers or not ctx.triggered:
        q = urllib.parse.parse_qs((url_search or "").lstrip("?"))
        if q.get("night", [None])[0]:
            tab = "your_night"
        elif "spotify_auth" in q and yn_data and yn_data.get("venue_id"):
            tab = "your_night"
        else:
            tab = {"explore": "overview", "recommendations": "recs", "insights": "insights", "account": "account"}.get(q.get("page", [""])[0], "home")
    if tab is None:
        return (dash.no_update,) * 12

    style_show = {"display": "flex", "flexDirection": "column", "gap": "16px", "width": "100%", "maxWidth": "100%", "minWidth": "0"}
    style_hide = {"display": "none"}

    return (
        style_show if tab == "home" else style_hide,
        "dock-item active" if tab == "home" else "dock-item",
        style_show if tab == "overview" else style_hide,
        style_show if tab == "recs" else style_hide,
        style_show if tab == "insights" else style_hide,
        style_show if tab == "your_night" else style_hide,
        style_show if tab == "account" else style_hide,
        "dock-item active" if tab == "overview" else "dock-item",
        "dock-item active" if tab in ("recs", "your_night") else "dock-item",
        "dock-item active" if tab == "insights" else "dock-item",
        "dock-item active" if tab == "account" else "dock-item",
        tab
    )


app.clientside_callback(
    """
    function(tab, selection) {
        const url = new URL(window.location.href);
        if (url.searchParams.has('spotify_auth')) return window.dash_clientside.no_update;
        if (url.searchParams.has('night') && (tab === 'home' || (tab === 'your_night' && (!selection || !selection.venue_id)))) {
            return window.dash_clientside.no_update;
        }
        const next = new URL(url.pathname, url.origin);
        if (tab === 'your_night' && selection && selection.venue_id) {
            next.searchParams.set('night', selection.venue_id);
            if (selection.primary_vibe) next.searchParams.set('vibe', selection.primary_vibe);
            if (selection.optional_prefs && selection.optional_prefs.length) next.searchParams.set('prefs', selection.optional_prefs.join(','));
            if (selection.shared_date) next.searchParams.set('date', selection.shared_date);
            if (selection.shared_arrival) next.searchParams.set('arrival', selection.shared_arrival);
        } else {
            const pages = {overview:'explore', recs:'recommendations', insights:'insights'};
            if (pages[tab]) next.searchParams.set('page', pages[tab]);
        }
        if (next.href !== url.href) window.history.replaceState(window.history.state, '', next.href);
        return window.dash_clientside.no_update;
    }
    """,
    Output("url-sync-dummy", "children"),
    Input("active-tab-store", "data"),
    State("your-night-selection-store", "data"),
    prevent_initial_call=True
)

# Callback A1: Scroll Window to Top on Main Page Navigation or Venue Selection
app.clientside_callback(
    """
    function(activeTab, selectionData) {
        // Only skip scroll-to-top on the single return from Spotify OAuth
        var isSpotifyReturn = false;
        try {
            isSpotifyReturn = (sessionStorage.getItem('ad_spotify_scroll_mix') === '1');
        } catch (err) {}
        if (!isSpotifyReturn && window.location.search.indexOf('spotify_auth=') !== -1) {
            isSpotifyReturn = true;
        }
        if (isSpotifyReturn && activeTab === 'your_night') {
            return window.dash_clientside.no_update;
        }
        // Execute scroll to top when switching main pages or selecting a new venue
        try {
            window.scrollTo({ top: 0, left: 0, behavior: 'instant' });
            document.documentElement.scrollTop = 0;
            document.body.scrollTop = 0;
            const mainStage = document.querySelector('.main-stage') || document.querySelector('.dashboard-body');
            if (mainStage) {
                mainStage.scrollTop = 0;
            }
        } catch (e) {
            window.scrollTo(0, 0);
        }
        return window.dash_clientside.no_update;
    }
    """,
    Output("scroll-top-dummy", "children"),
    Input("active-tab-store", "data"),
    Input("your-night-selection-store", "data"),
    prevent_initial_call=True
)


app.clientside_callback(
    """
    function(ynChildren) {
        const content = document.getElementById('your-night-content');
        const container = document.getElementById('page-your-night-container');
        if (content) content.classList.remove('yn-is-loading');
        if (container) container.classList.remove('yn-container-loading');
        if (window._ynLoadingTimer) {
            clearTimeout(window._ynLoadingTimer);
            window._ynLoadingTimer = null;
        }
        var shouldScrollMix = (window.location.search.indexOf('spotify_auth=') !== -1);
        try {
            if (sessionStorage.getItem('ad_spotify_scroll_mix') === '1') {
                shouldScrollMix = true;
                sessionStorage.removeItem('ad_spotify_scroll_mix');
            }
        } catch (err) {}
        if (shouldScrollMix) {
            // Consume spotify_auth from URL so subsequent venue selections scroll to top
            try {
                var u = new URL(window.location.href);
                if (u.searchParams.has('spotify_auth')) {
                    u.searchParams.delete('spotify_auth');
                    u.searchParams.delete('reason');
                    window.history.replaceState(window.history.state, '', u.pathname + (u.search || ''));
                }
            } catch (err) {}
            setTimeout(function() {
                const mixCard = document.querySelector('.yn-mix-card');
                if (mixCard) {
                    mixCard.scrollIntoView({ behavior: 'auto', block: 'center' });
                }
                document.documentElement.classList.remove('ad-spotify-returning');
            }, 40);
        } else {
            document.documentElement.classList.remove('ad-spotify-returning');
        }
        return window.dash_clientside.no_update;
    }
    """,
    Output("yn-loading-clear-dummy", "children"),
    Input("your-night-content", "children"),
    prevent_initial_call=True
)


@app.callback(Output("recs-primary-vibe-radio", "value"), Input("home-surprise", "n_clicks"), prevent_initial_call=True)
def home_surprise(n):
    return "surprise_me" if n else no_update


# Callback B: Dynamic Neighborhood Dropdown for Overview Page
@app.callback(
    Output("overview-neighborhood-filter", "options"),
    Input("overview-borough-filter", "value")
)
def update_overview_neighborhood_options(borough):
    if not borough or borough == "All":
        neighs = sorted(df_clean["neighborhood"].dropna().unique())
    else:
        neighs = sorted(df_clean[df_clean["borough"] == borough]["neighborhood"].dropna().unique())

    return [{"label": "All Neighborhoods", "value": "All"}] + [
        {"label": n, "value": n} for n in neighs
    ]


# Callback C: Cross-Filtering & Reset Synchronization for Overview Page
@app.callback(
    Output("overview-category-filter", "value"),
    Output("overview-neighborhood-filter", "value"),
    Output("overview-borough-filter", "value"),
    Output("overview-search-input", "value"),
    Input("home-manhattan", "n_clicks"),
    Input("home-brooklyn", "n_clicks"),
    Input("home-queens", "n_clicks"),
    Input("overview-reset-btn", "n_clicks"),
    Input("overview-category-chart", "clickData"),
    Input("overview-neighborhood-chart", "clickData"),
    prevent_initial_call=True
)
def sync_overview_filters(manhattan, brooklyn, queens, reset_clicks, cat_click, neigh_click):
    ctx = dash.callback_context
    try:
        if not ctx.triggered:
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update

        trig_id = ctx.triggered[0]["prop_id"].split(".")[0]

        if trig_id in ("home-manhattan", "home-brooklyn", "home-queens"):
            return "All", "All", trig_id.split("-")[1].title(), ""
        if trig_id == "overview-reset-btn":
            return "All", "All", "All", ""

        elif trig_id == "overview-category-chart" and cat_click:
            cat = cat_click["points"][0]["y"]
            return cat, dash.no_update, dash.no_update, dash.no_update

        elif trig_id == "overview-neighborhood-chart" and neigh_click:
            neigh = neigh_click["points"][0]["y"]
            return dash.no_update, neigh, dash.no_update, dash.no_update
    except Exception:
        pass

    return dash.no_update, dash.no_update, dash.no_update, dash.no_update


# Callback D: Render Overview Page (KPIs, Map, and Analytics Charts)
@app.callback(
    Output("overview-kpis-container", "children"),
    Output("overview-map", "figure"),
    Output("overview-map-count-badge", "children"),
    Output("overview-category-chart", "figure"),
    Output("overview-neighborhood-chart", "figure"),
    Input("overview-borough-filter", "value"),
    Input("overview-category-filter", "value"),
    Input("overview-neighborhood-filter", "value"),
    Input("overview-search-input", "value")
)
def render_overview(borough, category, neighborhood, search):
    filtered = dl.filter_overview_data(
        df_clean,
        borough=borough,
        category=category,
        neighborhood=neighborhood,
        search_text=search
    )

    # 1. KPI cards
    total_venues = len(filtered)
    m_count = len(filtered[filtered["borough"] == "Manhattan"])
    b_count = len(filtered[filtered["borough"] == "Brooklyn"])
    q_count = len(filtered[filtered["borough"] == "Queens"])
    v_count = len(filtered[filtered["classification_status"] == "verified"])

    category_count = filtered["primary_category"].nunique()
    borough_count = filtered["borough"].nunique()

    kpi_cards = [
        build_kpi_card(
            total_venues,
            "Total Venues",
            f"Across {borough_count} boroughs"
        ),
        build_kpi_card(
            m_count,
            "Manhattan",
            f"{m_count / total_venues * 100:.1f}% of venues"
            if total_venues else "0%"
        ),
        build_kpi_card(
            b_count,
            "Brooklyn",
            f"{b_count / total_venues * 100:.1f}% of venues"
            if total_venues else "0%"
        ),
        build_kpi_card(
            q_count,
            "Queens",
            f"{q_count / total_venues * 100:.1f}% of venues"
            if total_venues else "0%"
        ),
        build_kpi_card(
            category_count,
            "Nightlife Categories",
            "Find your vibe",
            is_green=True
        )
    ]

    count_badge_text = f"Showing {total_venues:,} of 2,366 venues"

    # 2. Geospatial Map
    filter_key = f"ov_{borough}_{category}_{neighborhood}_{search}"

    if filtered.empty:
        fig_map = go.Figure()
        fig_map.update_layout(
            map=dict(style="carto-darkmatter", center=dict(lat=40.728, lon=-73.920), zoom=10.6, uirevision=filter_key),
            uirevision=filter_key,
            paper_bgcolor="#0B0710",
            plot_bgcolor="#0B0710",
            margin=dict(l=0, r=0, t=0, b=0),
            annotations=[dict(
                text="<b>No nightlife venues match the selected filters</b><br><span style='font-size:12px;color:#64748B'>Try resetting or broadening your filters</span>",
                showarrow=False,
                xref="paper", yref="paper",
                x=0.5, y=0.5,
                font=dict(color="#94A3B8", size=14, family="Plus Jakarta Sans, sans-serif")
            )]
        )
    else:
        map_center, map_zoom = dl.compute_map_framing(filtered, width=900, height=560, padding=0.18)

        filtered_with_hover = filtered.copy()
        filtered_with_hover["custom_tooltip"] = filtered_with_hover.apply(build_overview_map_tooltip, axis=1)

        fig_map = _safe_plotly(px.scatter_map, 
            filtered_with_hover,
            lat="latitude",
            lon="longitude",
            color="primary_category",
            color_discrete_map=dl.CATEGORY_COLORS,
            custom_data=["custom_tooltip", "id"],
            zoom=map_zoom,
            center=map_center,
            map_style="carto-darkmatter"
        )
        fig_map.update_traces(
            marker=dict(size=7.5, opacity=0.85),
            hovertemplate="%{customdata[0]}<extra></extra>",
            hoverlabel=MAP_HOVERLABEL_STYLE
        )

        map_dict = dict(
            style="carto-darkmatter",
            center=map_center,
            zoom=map_zoom,
            uirevision=filter_key
        )

        fig_map.update_layout(
            map=map_dict,
            uirevision=filter_key,
            paper_bgcolor="#0B0710",
            plot_bgcolor="#0B0710",
            margin=dict(l=0, r=0, t=0, b=52),
            hovermode="closest",
            hoverlabel=MAP_HOVERLABEL_STYLE,
            legend_title_text="",
            legend=dict(
                title=dict(text=""),
                orientation="h",
                yanchor="top",
                y=-0.02,
                xanchor="center",
                x=0.5,
                bgcolor="rgba(0, 0, 0, 0)",
                borderwidth=0,
                font=dict(color="#F8FAFC", size=11)
            )
        )

    # 3. Category distribution chart
    cat_counts = filtered["primary_category"].value_counts().reset_index()
    cat_counts.columns = ["primary_category", "count"]
    cat_counts = cat_counts.sort_values(by="count", ascending=True)

    fig_cat = _safe_plotly(px.bar, 
        cat_counts,
        x="count",
        y="primary_category",
        orientation="h",
        color="primary_category",
        color_discrete_map=dl.CATEGORY_COLORS,
        text="count"
    )
    fig_cat.update_traces(
        textposition="outside",
        textfont=dict(color="#F8FAFC", size=11),
        cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>Venues: %{x}<extra></extra>"
    )
    fig_cat.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=40, t=10, b=10),
        showlegend=False,
        xaxis=dict(showgrid=True, gridcolor="rgba(168, 85, 247, 0.1)", color="#94A3B8", title=None),
        yaxis=dict(color="#F8FAFC", title=None, tickfont=dict(size=11)),
        font=dict(family="Plus Jakarta Sans, sans-serif")
    )

    # 4. Top neighborhoods chart
    neigh_counts = filtered["neighborhood"].value_counts().head(10).reset_index()
    neigh_counts.columns = ["neighborhood", "count"]
    neigh_counts = neigh_counts.sort_values(by="count", ascending=True)

    fig_neigh = _safe_plotly(px.bar, 
        neigh_counts,
        x="count",
        y="neighborhood",
        orientation="h",
        text="count"
    )
    fig_neigh.update_traces(
        marker=dict(color="#A855F7", line=dict(color="#C084FC", width=1)),
        textposition="outside",
        textfont=dict(color="#F8FAFC", size=11),
        cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>Venues: %{x}<extra></extra>"
    )
    fig_neigh.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=40, t=10, b=10),
        xaxis=dict(showgrid=True, gridcolor="rgba(168, 85, 247, 0.1)", color="#94A3B8", title=None),
        yaxis=dict(color="#F8FAFC", title=None, tickfont=dict(size=11)),
        font=dict(family="Plus Jakarta Sans, sans-serif")
    )


    # AfterDark neighborhood chart spacing
    fig_neigh.update_layout(
        autosize=True,
        margin=dict(l=15, r=45, t=10, b=35)
    )
    fig_neigh.update_yaxes(automargin=True)
    fig_neigh.update_xaxes(automargin=True)

    for trace in fig_neigh.data:
        if trace.type == "bar" and trace.x is not None:
            values = [float(v) for v in trace.x if v is not None]
            if values:
                fig_neigh.update_xaxes(range=[0, max(values) * 1.18])
            trace.update(cliponaxis=False)
    return kpi_cards, fig_map, count_badge_text, fig_cat, fig_neigh


# Callback E: Dynamic Neighborhood Dropdown for Recommendations Page
@app.callback(
    Output("recs-neighborhood-filter", "options"),
    Input("recs-borough-filter", "value")
)
def update_recs_neighborhood_options(borough):
    if not borough or borough == "All":
        neighs = sorted(df_recs["neighborhood"].dropna().unique())
    else:
        neighs = sorted(df_recs[df_recs["borough"] == borough]["neighborhood"].dropna().unique())

    return [{"label": "All Neighborhoods", "value": "All"}] + [
        {"label": n, "value": n} for n in neighs
    ]


# Callback F: Vibe Preset Buttons for Recommendations Page
@app.callback(
    Output("recs-vibe-checklist", "value"),
    Input("preset-party-btn", "n_clicks"),
    Input("preset-lounge-btn", "n_clicks"),
    Input("preset-music-btn", "n_clicks"),
    Input("preset-casual-btn", "n_clicks"),
    Input("preset-clear-btn", "n_clicks"),
    prevent_initial_call=True
)
def update_preset_vibes(p_party, p_lounge, p_music, p_casual, p_clear):
    ctx = dash.callback_context
    try:
        if not ctx.triggered:
            return dash.no_update
        trig = ctx.triggered[0]["prop_id"].split(".")[0]
        if trig == "preset-party-btn":
            return ["dancing", "high-energy"]
        elif trig == "preset-lounge-btn":
            return ["intimate", "upscale"]
        elif trig == "preset-music-btn":
            return ["live music", "creative", "performances"]
        elif trig == "preset-casual-btn":
            return ["casual"]
        elif trig == "preset-clear-btn":
            return []
    except Exception:
        pass
    return dash.no_update


# Callback G1: Browser Geolocation via Clientside JS
app.clientside_callback(
    """
    function(n_clicks) {
        if (!n_clicks) {
            return window.dash_clientside.no_update;
        }
        if (!navigator.geolocation) {
            return {
                source: "browser_geolocation",
                display_label: "Current Location",
                resolved_coords: null,
                validation_status: "error",
                message: "Geolocation is not supported by your browser. Please enter an address."
            };
        }
        return new Promise(function(resolve) {
            var btn = document.getElementById('plan-night-use-geo-btn');
            var prevHtml = btn ? btn.innerHTML : null;
            if (btn) {
                btn.disabled = true;
                btn.textContent = 'Acquiring location...';
            }
            var finish = function(payload) {
                if (btn) {
                    btn.disabled = false;
                    if (prevHtml !== null) btn.innerHTML = prevHtml;
                }
                resolve(payload);
            };
            var okPayload = function(pos) {
                return {
                    source: "browser_geolocation",
                    display_label: "Current Location",
                    resolved_coords: { lat: pos.coords.latitude, lon: pos.coords.longitude },
                    validation_status: "valid",
                    message: "Browser location resolved successfully."
                };
            };
            var errPayload = function(err) {
                var msg = "Location request failed.";
                if (err && err.code === 1) {
                    msg = "Location permission denied. Please allow location permissions in your browser or enter an address below.";
                } else if (err && err.code === 2) {
                    msg = "Location information unavailable. Please enter an address below.";
                } else if (err && err.code === 3) {
                    msg = "Location request timed out. Please try again or enter an address below.";
                }
                return {
                    source: "browser_geolocation",
                    display_label: "Current Location",
                    resolved_coords: null,
                    validation_status: "error",
                    message: msg
                };
            };

            navigator.geolocation.getCurrentPosition(
                function(pos) {
                    if (pos && pos.coords && pos.coords.accuracy && pos.coords.accuracy > 5000) {
                        navigator.geolocation.getCurrentPosition(
                            function(hiPos) { finish(okPayload(hiPos)); },
                            function() { finish(okPayload(pos)); },
                            { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 }
                        );
                    } else {
                        finish(okPayload(pos));
                    }
                },
                function(err) {
                    if (err && err.code === 1) {
                        finish(errPayload(err));
                        return;
                    }
                    navigator.geolocation.getCurrentPosition(
                        function(hiPos) { finish(okPayload(hiPos)); },
                        function(hiErr) { finish(errPayload(hiErr || err)); },
                        { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 }
                    );
                },
                { enableHighAccuracy: false, timeout: 4000, maximumAge: 300000 }
            );
        });
    }
    """,
    Output("plan-night-geo-store", "data"),
    Input("plan-night-use-geo-btn", "n_clicks"),
    prevent_initial_call=True
)


# Callback G2: Synchronize Shared Starting Location Store
@app.callback(
    Output("plan-night-location-store", "data"),
    Output("plan-night-address-input", "value"),
    Input("plan-night-geo-store", "data"),
    Input("plan-night-set-addr-btn", "n_clicks"),
    Input("plan-night-clear-btn", "n_clicks"),
    Input({"type": "plan-night-candidate-btn", "index": dash.ALL}, "n_clicks"),
    State("plan-night-address-input", "value"),
    State("plan-night-location-store", "data"),
    prevent_initial_call=True
)
def sync_starting_location(geo_data, set_addr_clicks, clear_clicks, candidate_clicks=None, address_text="", current_location_data=None):
    try:
        triggered = ctx.triggered_id
    except Exception:
        triggered = None

    if triggered == "plan-night-clear-btn" or (triggered is None and clear_clicks):
        return DEFAULT_LOCATION_STATE, ""

    elif (triggered == "plan-night-geo-store" and geo_data) or (triggered is None and geo_data):
        return geo_data, no_update

    elif isinstance(triggered, dict) and triggered.get("type") == "plan-night-candidate-btn":
        idx = triggered.get("index")
        candidates = current_location_data.get("candidates", []) if current_location_data else []
        if 0 <= idx < len(candidates):
            chosen = candidates[idx]
            new_state = {
                "source": "address",
                "display_label": chosen["display_name"],
                "resolved_coords": {"lat": chosen["lat"], "lon": chosen["lon"]},
                "validation_status": "valid",
                "message": f"Starting from: {chosen['display_name']}",
                "candidates": []
            }
            return new_state, chosen["display_name"]
        return no_update, no_update

    elif (triggered == "plan-night-set-addr-btn") or (triggered is None and set_addr_clicks):
        validated = validate_and_resolve_address(address_text)
        return validated, no_update

    return no_update, no_update


# Callback G3: Update Status Banner Display & Clear Button Visibility
@app.callback(
    Output("plan-night-status-banner-content", "children"),
    Output("plan-night-clear-btn", "style"),
    Input("plan-night-location-store", "data")
)
def update_plan_night_status_display(location_data):
    if not location_data or location_data.get("validation_status") == "empty":
        content = html.Div(
            style={"display": "flex", "alignItems": "center", "gap": "8px"},
            children=[
                svg_icon("map_pin", "ad-icon-status"),
                html.Span(
                    "No starting location selected. Choose 'Use My Location' or enter an address above to enable transit and driving directions.",
                    style={"color": "#94A3B8", "fontSize": "12px"}
                )
            ]
        )
        return content, {"display": "none"}

    status = location_data.get("validation_status")
    source = location_data.get("source")
    label = location_data.get("display_label", "Unknown Location")
    msg = location_data.get("message", "")
    coords = location_data.get("resolved_coords")
    candidates = location_data.get("candidates", [])

    if status == "valid":
        if source == "browser_geolocation" or label == "Current Location":
            title_text = "Starting Point: Current Location"
        else:
            title_text = f"Starting from: {label}"

        coords_subline = (
            f"Coordinates: {coords['lat']:.4f}, {coords['lon']:.4f} • Directions enabled"
            if coords else "Directions enabled"
        )
        content = html.Div(
            style={"display": "flex", "alignItems": "center", "gap": "10px"},
            children=[
                svg_icon("map_pin", "ad-icon-status"),
                html.Div([
                    html.Div(
                        html.Strong(title_text, style={"color": "#FFFFFF", "fontSize": "13px"})
                    ),
                    html.Div(coords_subline, style={"color": "#A8FF60", "fontSize": "11px", "marginTop": "2px"})
                ])
            ]
        )
        return content, {"display": "inline-flex"}

    elif status == "ambiguous":
        content = html.Div(
            style={"width": "100%"},
            children=[
                html.Div(
                    style={"display": "flex", "alignItems": "center", "gap": "8px", "marginBottom": "6px"},
                    children=[
                        html.Span("⚠️", className="status-badge-icon warning"),
                        html.Strong("Multiple locations found. Please select the correct one.", style={"color": "#FFFFFF", "fontSize": "13px"})
                    ]
                ),
                html.Div(
                    className="plan-night-candidates-list",
                    children=[
                        html.Button(
                            [svg_icon("map_pin", "ad-icon-status"), c["display_name"]],
                            id={"type": "plan-night-candidate-btn", "index": idx},
                            className="btn-candidate-choice"
                        )
                        for idx, c in enumerate(candidates)
                    ]
                )
            ]
        )
        return content, {"display": "inline-flex"}

    elif status == "not_found":
        content = html.Div(
            style={"display": "flex", "alignItems": "center", "gap": "10px"},
            children=[
                html.Span("✕", className="status-badge-icon error"),
                html.Div([
                    html.Strong("We couldn't find that address. Please check it and try again.", style={"color": "#F43F5E", "fontSize": "13px"}),
                    html.Div(f"Searched: '{label}'", style={"color": "#CBD5E1", "fontSize": "11px", "marginTop": "2px"})
                ])
            ]
        )
        return content, {"display": "inline-flex"}

    elif status in ("unresolved", "unconfigured"):
        content = html.Div(
            style={"display": "flex", "alignItems": "center", "gap": "10px"},
            children=[
                html.Span("⚠️", className="status-badge-icon warning"),
                html.Div([
                    html.Strong(msg or "Address lookup is temporarily unavailable. You can still use your current location.", style={"color": "#C084FC", "fontSize": "13px"}),
                    html.Div(f"Entered address: '{label}'", style={"color": "#CBD5E1", "fontSize": "11px", "marginTop": "2px"})
                ])
            ]
        )
        return content, {"display": "inline-flex"}

    else:  # error / other
        content = html.Div(
            style={"display": "flex", "alignItems": "center", "gap": "10px"},
            children=[
                html.Span("✕", className="status-badge-icon error"),
                html.Div([
                    html.Strong(msg or "Location Error", style={"color": "#F43F5E", "fontSize": "13px"}),
                    html.Div(f"Entered address: '{label}'", style={"color": "#FDA4AF", "fontSize": "11px", "marginTop": "2px"})
                ])
            ]
        )
        return content, {"display": "inline-flex"}



from functools import lru_cache

@lru_cache(maxsize=32)
def _cached_recommendations(
    borough, neighborhood, category, vibes,
    search, price_level, primary_vibe,
    optional_prefs, surprise_seed
):
    return dl.compute_recommendations(
        df_recs,
        borough=borough,
        neighborhood=neighborhood,
        category=category,
        selected_vibes=list(vibes) if vibes is not None else None,
        search_text=search,
        price_level=price_level,
        primary_vibe=primary_vibe,
        optional_prefs=list(optional_prefs) if optional_prefs is not None else None,
        surprise_seed=surprise_seed
    ).head(40).copy()


# Callback G: Render Recommendations (Map, Count Badge, Venue Cards)
@app.callback(
    Output("recs-map", "figure"),
    Output("recs-count-badge", "children"),
    Output("recs-cards-container", "children"),
    State("recs-borough-filter", "value"),
    State("recs-neighborhood-filter", "value"),
    State("recs-category-filter", "value"),
    State("recs-vibe-checklist", "value"),
    State("recs-search-input", "value"),
    State("recs-price-filter", "value"),
    Input("plan-night-location-store", "data"),
    Input("travel-comparison-store", "data"),
    State("recs-primary-vibe-radio", "value"),
    State("recs-optional-preferences", "value"),
    Input("recs-surprise-seed-store", "data"),
    Input("recs-btn-find-night", "n_clicks"),
    State("favorites-store", "data"),
    State("recs-cards-container", "children"),
)
def render_recommendations(borough="All", neighborhood="All", category="All", vibes=None, search="", price_level="All", location_data=None, comparison_data=None, primary_vibe=None, optional_prefs=None, surprise_seed=0, n_clicks_find=None, favorite_ids=None, existing_cards=None):
    # Determine primary vibe vs legacy checklist
    # In live Dash, primary_vibe comes from recs-primary-vibe-radio ('dance_party', etc.)
    # In legacy unit tests, primary_vibe is None, and vibes is explicitly passed (e.g. ['dancing'])
    if vibes is not None and len(vibes) > 0 and primary_vibe is None:
        effective_primary = None
        effective_vibes = vibes
    else:
        effective_primary = primary_vibe or "dance_party"
        effective_vibes = None

    recs_df = _cached_recommendations(
        borough,
        neighborhood,
        category,
        tuple(effective_vibes) if effective_vibes is not None else None,
        search,
        price_level,
        effective_primary,
        tuple(optional_prefs) if optional_prefs is not None else None,
        surprise_seed or 0
    ).copy()

    top_recs_df = recs_df.head(40)
    match_count = len(top_recs_df)
    badge_text = f"Showing top {match_count} matches"

    vibe_str = ",".join(sorted(vibes or []))
    opt_str = ",".join(sorted(optional_prefs or []))
    recs_filter_key = f"rec_{borough}_{neighborhood}_{category}_{vibe_str}_{effective_primary}_{opt_str}_{surprise_seed}_{search}_{price_level}"

    if top_recs_df.empty:
        fig_map = go.Figure()
        fig_map.update_layout(
            map=dict(style="carto-darkmatter", center=dict(lat=40.728, lon=-73.935), zoom=10.6, uirevision=recs_filter_key),
            uirevision=recs_filter_key,
            paper_bgcolor="#0B0710",
            plot_bgcolor="#0B0710",
            margin=dict(l=0, r=0, t=0, b=0),
            legend_title_text="",
            annotations=[dict(
                text="<b>No matching nightlife venues found</b><br><span style='font-size:12px;color:#64748B'>Try selecting fewer vibe preferences or broadening your borough/neighborhood filter</span>",
                showarrow=False,
                xref="paper", yref="paper",
                x=0.5, y=0.5,
                font=dict(color="#94A3B8", size=14, family="Plus Jakarta Sans, sans-serif")
            )]
        )
        empty_cards = html.Div(
            className="empty-state",
            children=[
                html.H4("No Matching Venues Found", style={"color": "#F8FAFC", "marginBottom": "6px"}),
                html.P("Try selecting fewer vibe tags or expanding your borough/neighborhood filter.", style={"color": "#94A3B8", "fontSize": "13px"})
            ]
        )
        return fig_map, "Showing top 0 matches", empty_cards

    # If triggered ONLY by location store or comparison store change, return cards without re-evaluating or touching map
    triggered_id = None
    try:
        triggered_id = ctx.triggered_id
    except Exception:
        triggered_id = None

    if triggered_id == "plan-night-location-store" and existing_cards:
        return no_update, no_update, no_update

    if triggered_id == "travel-comparison-store":
        cards = [
            build_recommendation_card(row, starting_location=location_data, comparison_store=comparison_data, rank=idx + 1, favorite_ids=favorite_ids)
            for idx, (_, row) in enumerate(top_recs_df.iterrows())
        ]
        return no_update, no_update, cards

    # Dynamically compute optimal center and zoom fitted to displayed recommendations
    map_center, map_zoom = dl.compute_map_framing(top_recs_df, width=460, height=660, padding=0.15)

    # Map of recommended spots with dynamic framing and clean hover tooltips
    recs_df_with_hover = top_recs_df.copy()
    recs_df_with_hover["custom_tooltip"] = recs_df_with_hover.apply(build_recs_map_tooltip, axis=1)
    recs_df_with_hover["venue_id"] = recs_df_with_hover["id"].astype(str)
    recs_df_with_hover["safe_id"] = recs_df_with_hover["id"].astype(str).str.replace("/", "_").str.replace("\\", "_")

    fig_map = _safe_plotly(px.scatter_map, 
        recs_df_with_hover,
        lat="latitude",
        lon="longitude",
        color="primary_category",
        color_discrete_map=dl.CATEGORY_COLORS,
        custom_data=["custom_tooltip", "venue_id", "safe_id"],
        zoom=map_zoom,
        center=map_center,
        map_style="carto-darkmatter"
    )
    fig_map.update_traces(
        marker=dict(size=8.5, opacity=0.9),
        hovertemplate="%{customdata[0]}<extra></extra>",
        hoverlabel=MAP_HOVERLABEL_STYLE
    )

    # Card-to-map reverse highlight trace (pre-initialized, updated clientside)
    fig_map.add_trace(
        go.Scattermap(
            lat=[],
            lon=[],
            mode="markers+text",
            marker=dict(size=18, color="#39FF14", opacity=1.0),
            text=[],
            textposition="top center",
            textfont=dict(family="Plus Jakarta Sans, sans-serif", size=13, color="#39FF14"),
            hoverinfo="none",
            showlegend=False,
            name="__card_highlight__"
        )
    )

    map_dict = dict(
        style="carto-darkmatter",
        center=map_center,
        zoom=map_zoom,
        uirevision=recs_filter_key
    )

    fig_map.update_layout(
        map=map_dict,
        uirevision=recs_filter_key,
        paper_bgcolor="#0B0710",
        plot_bgcolor="#0B0710",
        margin=dict(l=0, r=0, t=0, b=85),
        hovermode="closest",
        hoverlabel=MAP_HOVERLABEL_STYLE,
        legend_title_text="",
        legend=dict(
            title=dict(text=""),
            orientation="h",
            yanchor="top",
            y=-0.05,
            xanchor="center",
            x=0.5,
            bgcolor="rgba(0, 0, 0, 0)",
            font=dict(color="#F8FAFC", size=10, family="Plus Jakarta Sans, sans-serif")
        )
    )

    # Render top 40 cards with starting location direction buttons, comparison tiles, and rank badges
    cards = [
        build_recommendation_card(row, starting_location=location_data, comparison_store=comparison_data, rank=idx + 1, favorite_ids=favorite_ids)
        for idx, (_, row) in enumerate(top_recs_df.iterrows())
    ]

    return fig_map, badge_text, cards


# Callback G4: Handle Travel Time Comparison Clicks (Request Management & Cost Protection)


# Callback G6: Toggle Surprise Controls Visibility based on Primary Vibe Radio
@app.callback(
    Output("recs-surprise-controls-container", "style"),
    Input("recs-primary-vibe-radio", "value")
)
def toggle_surprise_controls(vibe_val):
    if vibe_val == "surprise_me":
        return {"display": "flex", "marginTop": "10px"}
    return {"display": "none"}


# Callback G7: Handle Surprise Me Re-roll Click
@app.callback(
    Output("recs-surprise-seed-store", "data"),
    Input("recs-btn-surprise-reroll", "n_clicks"),
    State("recs-surprise-seed-store", "data"),
    prevent_initial_call=True
)
def reroll_surprise(n_clicks, current_seed):
    if not n_clicks:
        return 0
    return (current_seed or 0) + 1


# Clientside Callback: Smoothly scroll to matching card & trigger highlight on map marker click
app.clientside_callback(
    """
    function(clickData) {
        if (!clickData || !clickData.points || !clickData.points.length) {
            return window.dash_clientside.no_update;
        }

        const pt = clickData.points[0];
        let safeId = null;
        let venueId = null;

        if (pt.customdata && pt.customdata.length >= 2) {
            venueId = String(pt.customdata[1]);
            safeId = pt.customdata.length >= 3 ? String(pt.customdata[2]) : venueId.replace(/[\\/\\\\]/g, '_');
        }

        if (!safeId) {
            return window.dash_clientside.no_update;
        }

        function scrollToAndHighlight(attempts) {
            const card = document.getElementById('rec-card-' + safeId) ||
                         (venueId ? document.querySelector('[data-venue-id=\"' + venueId + '\"]') : null);
            if (card) {
                // Clear any existing card highlights
                const existing = document.querySelectorAll('.rec-card.card-highlighted');
                existing.forEach(function(el) {
                    el.classList.remove('card-highlighted');
                });

                // Add purple highlight class
                card.classList.add('card-highlighted');

                // Check user preference for reduced motion
                const prefersReduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

                // Scroll matching card into view smoothly centered without horizontal shift
                card.scrollIntoView({
                    behavior: prefersReduced ? 'auto' : 'smooth',
                    block: 'center',
                    inline: 'nearest'
                });

                // Fade/remove highlight after 2.5 seconds
                if (window._cardHighlightTimer) {
                    clearTimeout(window._cardHighlightTimer);
                }
                window._cardHighlightTimer = setTimeout(function() {
                    card.classList.remove('card-highlighted');
                }, 2500);
            } else if (attempts > 0) {
                setTimeout(function() {
                    scrollToAndHighlight(attempts - 1);
                }, 80);
            }
        }

        scrollToAndHighlight(12);
        return window.dash_clientside.no_update;
    }
    """,
    Output("map-nav-dummy", "children"),
    Input("recs-map", "clickData"),
    prevent_initial_call=True
)


# Clientside Callback: Card-to-Map Reverse Highlight (updates __card_highlight__ trace via figure)
app.clientside_callback(
    """
    function(selectedData, currentFig) {
        if (!selectedData || !currentFig || !currentFig.data) {
            return window.dash_clientside.no_update;
        }
        const venueId = selectedData.venue_id ? String(selectedData.venue_id) : null;
        const safeId = selectedData.safe_id ? String(selectedData.safe_id) : null;
        const venueName = selectedData.name || '';
        if (!venueId && !safeId) {
            return window.dash_clientside.no_update;
        }

        let targetLat = null;
        let targetLon = null;
        for (let t = 0; t < currentFig.data.length; t++) {
            const trace = currentFig.data[t];
            if (trace.name === '__card_highlight__' || !trace.customdata) continue;
            for (let i = 0; i < trace.customdata.length; i++) {
                const cd = trace.customdata[i];
                if (!cd) continue;
                if ((venueId && String(cd[1]) === venueId) ||
                    (safeId && String(cd[2]) === safeId) ||
                    (safeId && String(cd[1]) === safeId)) {
                    targetLat = trace.lat[i];
                    targetLon = trace.lon[i];
                    break;
                }
            }
            if (targetLat !== null) break;
        }

        if (targetLat === null || targetLon === null) {
            return window.dash_clientside.no_update;
        }

        const newData = currentFig.data.slice();
        const highlightIdx = newData.findIndex(function(t) { return t.name === '__card_highlight__'; });
        if (highlightIdx >= 0) {
            newData[highlightIdx] = Object.assign({}, newData[highlightIdx], {
                lat: [targetLat],
                lon: [targetLon],
                text: [venueName],
                visible: true
            });
        } else {
            const traceType = (newData[0] && newData[0].type) || 'scattermap';
            newData.push({
                type: traceType,
                lat: [targetLat],
                lon: [targetLon],
                mode: 'markers+text',
                text: [venueName],
                textposition: 'top center',
                textfont: { family: 'Plus Jakarta Sans, sans-serif', size: 13, color: '#39FF14' },
                marker: { size: 18, color: '#39FF14', opacity: 1.0 },
                hoverinfo: 'none',
                showlegend: false,
                name: '__card_highlight__'
            });
        }

        return Object.assign({}, currentFig, { data: newData });
    }
    """,
    Output("recs-map", "figure", allow_duplicate=True),
    Input("selected-venue-store", "data"),
    State("recs-map", "figure"),
    prevent_initial_call=True
)


# Callback G8: Smoothly scroll to results when 'Find My Night' is clicked
app.clientside_callback(
    """
    function(n_clicks) {
        if (!n_clicks) {
            return window.dash_clientside.no_update;
        }
        const el = document.getElementById('recs-results-header') || document.getElementById('recs-cards-container');
        if (el) {
            const y = el.getBoundingClientRect().top + window.pageYOffset - 16;
            window.scrollTo({ top: Math.max(0, y), left: 0, behavior: 'smooth' });
        }
        return window.dash_clientside.no_update;
    }
    """,
    Output("find-night-dummy", "children"),
    Input("recs-btn-find-night", "n_clicks"),
    prevent_initial_call=True
)


# Callback G9: Reset All Filters Button
@app.callback(
    Output("recs-borough-filter", "value"),
    Output("recs-price-filter", "value"),
    Output("recs-optional-preferences", "value"),
    Output("recs-search-input", "value"),
    Output("recs-neighborhood-filter", "value"),
    Output("recs-category-filter", "value"),
    Output("recs-vibe-checklist", "value"),
    Input("recs-btn-clear-tags", "n_clicks"),
    prevent_initial_call=True
)
def clear_optional_tags(n_clicks):
    if n_clicks:
        return "All", "All", [], "", "All", "All", []
    return (dash.no_update,) * 7


# Callback H: Render Neighborhood Insights
@app.callback(
    Output("insights-density-chart", "figure"),
    Output("insights-catmix-chart", "figure"),
    Output("insights-borough-chart", "figure"),
    Output("insights-borough-donut", "figure"),
    Input("insights-borough-filter", "value")
)
def render_insights(borough):
    summary = dl.get_neighborhood_summary(df_clean, borough=borough)
    borough_label = "All Boroughs" if (not borough or borough == "All") else str(borough)
    hover_style = dict(
        bgcolor="#17171f",
        bordercolor="#7837B8",
        font=dict(color="#F5F5F7", size=12, family="Plus Jakarta Sans, sans-serif")
    )

    # 1. Density Chart (Top 15 Hubs)
    top_n = summary["top_neighborhoods"].sort_values(by="venue_count", ascending=True)
    fig_density = _safe_plotly(
        px.bar,
        top_n,
        x="venue_count",
        y="neighborhood",
        orientation="h",
        text="venue_count",
        title=f"Top 15 Nightlife Neighborhoods ({borough_label})"
    )
    fig_density.update_traces(
        marker=dict(color="#884ce8", line=dict(width=0)),
        textposition="outside",
        textfont=dict(color="#E2E8F0", size=11),
        cliponaxis=False,
        hoverinfo="skip",
        hovertemplate=None
    )
    fig_density.update_layout(
        autosize=True,
        bargap=0.28,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=12, r=42, t=48, b=16),
        title=dict(x=0, xanchor="left"),
        title_font=dict(color="#F5F5F7", size=15, family="Plus Jakarta Sans, sans-serif"),
        xaxis=dict(showgrid=True, gridcolor="rgba(255, 255, 255, 0.06)", zeroline=False, color="#94A3B8", title=None),
        yaxis=dict(automargin=True, color="#E2E8F0", title=None, tickfont=dict(size=11.5)),
        font=dict(family="Plus Jakarta Sans, sans-serif")
    )

    # 2. Category Mix across top neighborhoods
    cat_mix = summary["cat_mix"]
    fig_mix = _safe_plotly(
        px.bar,
        cat_mix,
        x="count",
        y="neighborhood",
        color="primary_category",
        orientation="h",
        color_discrete_map=dl.CATEGORY_COLORS,
        title="Category Mix in Top Neighborhoods",
        barmode="stack"
    )
    fig_mix.update_traces(
        marker_line_width=0,
        hovertemplate="<b>%{y}</b> · %{fullData.name} | %{x:,} venues<extra></extra>",
        hoverlabel=hover_style
    )
    fig_mix.update_layout(
        autosize=True,
        bargap=0.28,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=12, r=20, t=48, b=20),
        title=dict(x=0, xanchor="left"),
        title_font=dict(color="#F5F5F7", size=15, family="Plus Jakarta Sans, sans-serif"),
        showlegend=False,
        xaxis=dict(showgrid=True, gridcolor="rgba(255, 255, 255, 0.06)", zeroline=False, color="#94A3B8", title=None),
        yaxis=dict(
            automargin=True,
            color="#E2E8F0",
            title=None,
            tickfont=dict(size=11.5),
            categoryorder="array",
            categoryarray=top_n["neighborhood"].tolist()
        ),
        font=dict(family="Plus Jakarta Sans, sans-serif")
    )

    # 3. Manhattan vs. Brooklyn vs. Queens Comparison
    boro_summary = summary["boro_summary"]
    is_single_boro = bool(borough and borough != "All")
    if is_single_boro:
        boro_summary = boro_summary[boro_summary["borough"] == borough]
    fig_boro_title = f"Venues by Category ({borough})" if is_single_boro else "Venues by Category & Borough"
    fig_boro = _safe_plotly(
        px.bar,
        boro_summary,
        x="primary_category",
        y="count",
        color="borough",
        text="count",
        barmode="group",
        color_discrete_map={"Manhattan": "#A855F7", "Brooklyn": "#A8FF60", "Queens": "#38BDF8"},
        title=fig_boro_title
    )
    fig_boro.update_traces(
        marker_line_width=0,
        textposition="outside",
        textfont=dict(color="#CBD5E1", size=10),
        cliponaxis=False,
        hoverinfo="skip",
        hovertemplate=None
    )
    fig_boro.update_layout(
        autosize=True,
        bargap=0.34 if is_single_boro else 0.24,
        bargroupgap=0.12,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=16, r=20, t=58, b=48),
        title=dict(x=0, xanchor="left"),
        title_font=dict(color="#F5F5F7", size=15, family="Plus Jakarta Sans, sans-serif"),
        legend_title_text="",
        legend=dict(
            title=dict(text=""),
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            font=dict(color="#E2E8F0", size=11)
        ),
        xaxis=dict(automargin=True, showgrid=False, color="#E2E8F0", title=None, tickangle=-12, tickfont=dict(size=11)),
        yaxis=dict(automargin=True, autorange=True, showgrid=True, gridcolor="rgba(255, 255, 255, 0.06)", zeroline=False, color="#94A3B8", title=None),
        font=dict(family="Plus Jakarta Sans, sans-serif")
    )

    # 4. NYC Nightlife by Borough Donut Chart
    boro_order = ["Manhattan", "Brooklyn", "Queens"]
    boro_color_map = {"Manhattan": "#A855F7", "Brooklyn": "#A8FF60", "Queens": "#38BDF8"}
    boro_vc = df_clean["borough"].value_counts()
    donut_labels = [b for b in boro_order if b in boro_vc.index]
    donut_values = [int(boro_vc[b]) for b in donut_labels]
    donut_colors = [boro_color_map[b] for b in donut_labels]
    donut_pulls = [0.06 if (borough and borough != "All" and b == borough) else 0.0 for b in donut_labels]
    total_active = sum(donut_values)

    fig_donut = go.Figure(
        data=[
            go.Pie(
                labels=donut_labels,
                values=donut_values,
                hole=0.60,
                sort=False,
                pull=donut_pulls,
                marker=dict(colors=donut_colors, line=dict(color="#15151b", width=2)),
                textinfo="label+value+percent",
                textposition="outside",
                textfont=dict(color="#E2E8F0", size=11),
                hovertemplate="<b>%{label}</b> | %{value:,} venues (%{percent})<extra></extra>",
                hoverlabel=hover_style,
            )
        ]
    )
    fig_donut.update_layout(
        autosize=True,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=16, r=16, t=52, b=20),
        title=dict(text="NYC Nightlife by Borough", x=0, xanchor="left"),
        title_font=dict(color="#F5F5F7", size=15, family="Plus Jakarta Sans, sans-serif"),
        showlegend=False,
        annotations=[
            dict(
                text=f"<b>{total_active:,}</b><br><span style='font-size:11px;color:#94A3B8'>Active Venues</span>",
                x=0.5,
                y=0.5,
                font=dict(size=20, color="#F5F5F7", family="Plus Jakarta Sans, sans-serif"),
                showarrow=False,
            )
        ],
        font=dict(family="Plus Jakarta Sans, sans-serif"),
    )

    return fig_density, fig_mix, fig_boro, fig_donut


@app.callback(
    Output("insights-borough-filter", "value"),
    Input("insights-borough-donut", "clickData"),
    State("insights-borough-filter", "value"),
    prevent_initial_call=True,
)
def sync_insights_borough_from_donut(click_data, current_borough):
    if not click_data or not click_data.get("points"):
        return no_update
    clicked = click_data["points"][0].get("label")
    if clicked not in ("Manhattan", "Brooklyn", "Queens"):
        return no_update
    return "All" if clicked == current_borough else clicked


# AfterDark URL routing v4
@app.callback(
    Output("your-night-selection-store", "data"),
    Output("your-night-playlist-store", "data"),
    Output("your-night-spotify-save-store", "data"),
    Input("app-url", "href"),
    prevent_initial_call=False
)
def load_shared_night(href):
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(href or "").query)
    vid = q.get("night", [""])[0]
    if not vid:
        return no_update, no_update, no_update
    match = df_recs[df_recs["id"].astype(str) == vid]
    if match.empty:
        return no_update, no_update, no_update
    pv = q.get("vibe", ["social_lively"])[0]
    if pv not in dl.PRIMARY_VIBES:
        pv = "social_lively"
    allowed = {t["id"] for t in dl.TARGET_10_OPTIONAL_TAGS}
    opts = [x for x in q.get("prefs", [""])[0].split(",") if x in allowed]
    import datetime as _dt
    try:
        date = _dt.date.fromisoformat(q.get("date", [""])[0]).isoformat()
    except ValueError:
        date = None
    arrival = q.get("arrival", [""])[0]
    try:
        arrival = _dt.time.fromisoformat(arrival).strftime("%H:%M")
    except ValueError:
        arrival = None
    sel = {"venue_id": vid, "primary_vibe": pv, "optional_prefs": opts,
           "borough": "All", "price_level": "All", "ts": time.time(),
           "shared_date": date, "shared_arrival": arrival}
    return sel, playlist_service.generate_playlist(match.iloc[0], primary_vibe=pv, optional_prefs=opts, seed=0), None

# Callback I: Save Selected Venue & Preferences to Session Store + Generate Initial Mix
@app.callback(
    Output("your-night-selection-store", "data", allow_duplicate=True),
    Output("your-night-playlist-store", "data", allow_duplicate=True),
    Output("your-night-spotify-save-store", "data", allow_duplicate=True),
    Input({"type": "btn-make-my-night", "index": dash.ALL}, "n_clicks"),
    State("recs-primary-vibe-radio", "value"),
    State("recs-optional-preferences", "value"),
    State("recs-borough-filter", "value"),
    State("recs-price-filter", "value"),
    prevent_initial_call=True
)
def select_your_night(n_clicks_list, primary_vibe, optional_prefs, borough, price_level):
    if not n_clicks_list or not any(n_clicks_list):
        return no_update, no_update, no_update
    triggered = ctx.triggered_id
    if not isinstance(triggered, dict) or "index" not in triggered:
        return no_update, no_update, no_update
    vid = str(triggered["index"])

    if not ctx.triggered or not ctx.triggered[0].get("value"):
        return no_update, no_update, no_update

    from_explore = vid.startswith("explore:")
    from_fav = vid.startswith("fav:")

    if from_explore or from_fav:
        vid = vid.split(":", 1)[1]

    pv = primary_vibe or "dance_party"
    opts = optional_prefs or []

    if from_explore:
        match = df_recs[df_recs["id"].astype(str) == vid]

        if match.empty:
            return no_update, no_update, no_update

        selected_category = str(match.iloc[0].get("primary_category", ""))

        pv = {
            "Nightclub": "dance_party",
            "Casual Bar/Pub": "social_lively",
            "Cocktail/Lounge": "chill_cocktails",
            "Live Music": "live_music",
            "Rooftop": "chill_cocktails",
            "Entertainment/Activity": "social_lively"
        }.get(selected_category, "social_lively")

        opts = []
        borough = str(match.iloc[0].get("borough", "All"))
        price_level = "All"
    sel = {
        "venue_id": vid,
        "primary_vibe": pv,
        "optional_prefs": opts,
        "borough": borough or "All",
        "price_level": price_level or "All",
        "ts": time.time(),
    }
    match = df_recs[df_recs["id"].astype(str) == vid]
    playlist = (
        playlist_service.generate_playlist(match.iloc[0], primary_vibe=pv, optional_prefs=opts, seed=0)
        if not match.empty else None
    )
    return sel, playlist, None


def _build_itinerary_timeline_ui(itin):
    """Renders the vertical timeline steps and metadata notes for the Your Night itinerary."""
    timeline_items = []
    for step in itin.get("steps", []):
        is_final = bool(step.get("is_final"))
        step_cls = "yn-timeline-step yn-timeline-step-final" if is_final else "yn-timeline-step"
        icon_cls = "yn-timeline-icon-final" if is_final else "yn-timeline-icon"
        timeline_items.append(
            html.Div(
                className=step_cls,
                children=[
                    html.Div(
                        className="yn-timeline-marker",
                        children=[svg_icon(step.get("icon", "compass"), icon_cls)]
                    ),
                    html.Div(
                        className="yn-timeline-body",
                        children=[
                            html.Div(
                                className="yn-timeline-time-row",
                                children=[
                                    html.Span(step.get("time_label", ""), className="yn-timeline-time"),
                                    *( [html.Span("AfterDark Mix · Playlist Ready", className="yn-upcoming-badge")] if step.get("is_pregame") else [] )
                                ]
                            ),
                            html.H5(step.get("title", ""), className="yn-timeline-title"),
                            html.P(step.get("description", ""), className="yn-timeline-desc")
                        ]
                    )
                ]
            )
        )
    return html.Div(
        children=[
            html.Div(className="yn-timeline-list", children=timeline_items),
            html.Div(
                className="yn-itinerary-notes",
                children=[
                    html.Span(itin.get("hours_note", ""), className="yn-muted-note"),
                    html.Span(itin.get("travel_note", ""), className="yn-muted-note")
                ]
            )
        ]
    )


def _build_outfit_body_ui(outfit):
    """Renders the 3 editorial outfit cards, purple style tags, styling tip, and disclaimer."""
    cards_ui = []
    for c in outfit.get("cards", []):
        media = (
            html.Img(src=c["image_url"], alt=c["title"], className="yn-look-img")
            if c.get("image_url") else
            html.Div(
                className="yn-look-illustration",
                children=[svg_icon(c.get("icon", "outfit_top"), "yn-look-svg")]
            )
        )
        cards_ui.append(
            html.Div(
                className="yn-look-item-card",
                children=[
                    media,
                    html.H5(c.get("title", ""), className="yn-look-item-title"),
                    html.P(c.get("description", ""), className="yn-look-item-desc")
                ]
            )
        )
    return html.Div(
        children=[
            html.Div([html.Div("THE LOOK", className="yn-hero-eyebrow"), html.H3(outfit.get("look_name", "After Hours"), className="ad-look-name")], className="ad-look-intro"),
            html.Div(className="yn-look-cards-grid", children=cards_ui),
            html.Div(
                className="yn-look-tags-row",
                children=[html.Span(t, className="vibe-tag-pill") for t in outfit.get("tags", [])]
            ),
            html.Div(
                className="yn-look-tip-footer",
                children=[
                    html.Div(
                        className="yn-look-tip-row",
                        children=[
                            svg_icon("outfit_top", "yn-look-tip-icon"),
                            html.Div([
                                html.Strong("Style tip: ", style={"color": "#F8FAFC"}),
                                html.Span(outfit.get("tip", ""), style={"color": "#CBD5E1"})
                            ])
                        ]
                    ),
                    html.P(outfit.get("dress_note", ""), className="yn-muted-note", style={"marginTop": "6px"})
                ]
            )
        ]
    )


def _build_playlist_body_ui(playlist):
    """Renders the 20-25 track AfterDark Mix preview with energy phases and disclaimer."""
    if not isinstance(playlist, dict) or not playlist.get("tracks"):
        return html.P("Playlist unavailable.", className="yn-muted-note")
    track_rows = []
    for idx, t in enumerate(playlist["tracks"], start=1):
        track_rows.append(
            html.Div(
                className="yn-mix-track-row",
                children=[
                    html.Span(f"{idx:02d}", className="yn-mix-track-num"),
                    html.Div(
                        className="yn-mix-track-info",
                        children=[
                            html.Div(t.get("title", ""), className="yn-mix-track-title"),
                            html.Div(t.get("artist", ""), className="yn-mix-track-artist")
                        ]
                    ),
                    html.Span(t.get("phase_label", ""), className="yn-mix-phase-pill"),
                    html.Span(t.get("genre", ""), className="yn-mix-genre-pill")
                ]
            )
        )
    return html.Div(
        children=[
            html.Div(
                className="yn-mix-meta-row",
                children=[
                    html.Strong(playlist.get("title", "AfterDark Mix"), className="yn-mix-title-text"),
                    html.Span(playlist.get("genre_summary", ""), className="yn-mix-genres-text")
                ]
            ),
            html.P(playlist.get("description", ""), className="yn-module-body", style={"marginBottom": "10px"}),
            html.Div(className="yn-mix-tracklist", children=track_rows),
            html.P(playlist.get("disclaimer", ""), className="yn-muted-note", style={"marginTop": "10px"})
        ]
    )


def _build_spotify_controls_ui(venue_id, playlist, saved_state=None, url_search=None):
    """Renders Connect to Spotify, Save to Spotify, or Open in Spotify + status message."""
    sid = _get_or_create_sid()
    connected = spotify_service.is_session_connected(sid)
    pl_seed = int(playlist.get("seed", 0)) if isinstance(playlist, dict) else 0

    already_saved = (
        isinstance(saved_state, dict)
        and str(saved_state.get("venue_id")) == str(venue_id)
        and int(saved_state.get("seed", -1)) == pl_seed
        and saved_state.get("playlist_url")
        and int(saved_state.get("inserted_count", 0)) > 0
    )

    status_msg = None
    if url_search and "spotify_auth=error" in str(url_search):
        status_msg = html.Span("Spotify authorization was canceled or restricted.", className="yn-spotify-status-err")
    elif url_search and "spotify_auth=success" in str(url_search) and connected and not already_saved:
        status_msg = html.Span("Connected to Spotify. Ready to save your mix.", className="yn-spotify-status-ok")

    if already_saved:
        action_el = html.A(
            "Open in Spotify ↗",
            href=saved_state["playlist_url"],
            target="_blank",
            rel="noopener noreferrer",
            className="btn-spotify"
        )
        status_msg = html.Span(
            f"Saved {saved_state.get('inserted_count', saved_state.get('matched_count', 0))}/{saved_state.get('total_count', 0)} tracks to private playlist.",
            className="yn-spotify-status-ok"
        )
    elif connected:
        action_el = html.Button(
            "Save to Spotify",
            id="your-night-spotify-save-btn",
            type="button",
            className="btn-spotify"
        )
    else:
        action_el = html.A(
            "Connect to Spotify",
            href="/spotify/login",
            className="btn-spotify"
        )

    return html.Div(
        className="yn-spotify-controls",
        children=[
            action_el,
            *( [status_msg] if status_msg else [] )
        ]
    )


# Callback J: Render Dedicated Your Night Experience
def _ad_card_address(row, neighborhood, borough):
    def clean(key):
        value = row.get(key)
        return "" if value is None or pd.isna(value) or str(value).strip().lower() in ("", "nan", "none", "unknown", "unavailable") else str(value).strip()
    for key in ("full_address", "street_address", "address", "formatted_address", "addr:full"):
        value = clean(key)
        if value and any(ch.isdigit() for ch in value):
            return value
    number = clean("addr:housenumber") or clean("addr_housenumber") or clean("house_number")
    street = clean("addr:street") or clean("addr_street") or clean("street")
    if number and street:
        return f"{number} {street}, {neighborhood}, {borough}"
    return ""


@app.callback(
    Output("your-night-content", "children"),
    Input("your-night-selection-store", "data"),
    Input("plan-night-location-store", "data"),
    Input("app-url", "search"),
    State("your-night-itinerary-store", "data"),
    State("travel-comparison-store", "data"),
    State("your-night-outfit-store", "data"),
    State("your-night-playlist-store", "data"),
    State("your-night-spotify-save-store", "data"),
    State("active-tab-store", "data"),
    State("your-night-content", "children"),
    State("favorites-store", "data"),
    prevent_initial_call=False
)
def render_your_night(selection_data, starting_location, url_search=None, itinerary_state=None, comparison_data=None, outfit_style="gender_neutral", playlist_state=None, saved_spotify_state=None, active_tab=None, existing_yn_children=None, favorite_ids=None):
    triggered_props = {t.get("prop_id") for t in (ctx.triggered or [])}
    has_rendered_yn = isinstance(existing_yn_children, list) and len(existing_yn_children) > 1
    if triggered_props == {"plan-night-location-store.data"} and active_tab != "your_night" and has_rendered_yn:
        return no_update
    if not selection_data or not selection_data.get("venue_id"):
        # Recover a valid deep link even if the session store has not hydrated.
        q = urllib.parse.parse_qs((url_search or "").lstrip("?"))
        vid = q.get("night", [""])[0]
        if vid:
            pv = q.get("vibe", ["social_lively"])[0]
            if pv not in dl.PRIMARY_VIBES:
                pv = "social_lively"
            allowed = {t["id"] for t in dl.TARGET_10_OPTIONAL_TAGS}
            selection_data = {"venue_id": vid, "primary_vibe": pv,
                              "optional_prefs": [x for x in q.get("prefs", [""])[0].split(",") if x in allowed]}
    if not selection_data or not selection_data.get("venue_id"):
        if ctx.triggered_id == "plan-night-location-store":
            return no_update
        return html.Div(
            className="yn-empty-state",
            children=[
                html.Button("Change Venue", id="your-night-change-btn", type="button", className="yn-change-btn", style={"display": "none"}),
                html.P("Select a venue from Recommendations to build your night.", style={"color": "#94A3B8"})
            ]
        )

    venue_id = str(selection_data["venue_id"])
    match = df_recs[df_recs["id"].astype(str) == venue_id]
    if match.empty:
        return html.Div(
            className="yn-empty-state",
            children=[
                html.Button("← Change Venue", id="your-night-change-btn", type="button", className="yn-change-btn"),
                html.P("Selected venue could not be found. Return to recommendations to choose another.", style={"color": "#94A3B8"})
            ]
        )

    row = match.iloc[0]
    venue_name = str(row.get("name", "Unnamed Venue"))
    neighborhood = str(row.get("neighborhood", "NYC"))
    borough = str(row.get("borough", "Manhattan"))
    category = str(row.get("primary_category", "Nightlife"))
    cat_color = dl.CATEGORY_COLORS.get(category, "#A855F7")

    img_info = venue_image_service.resolve_venue_image(row, category_color=cat_color)
    if img_info["url"]:
        hero_media = html.Div(
            children=[
                html.Div(
                    className="yn-hero-media-wrap",
                    children=[
                        html.Img(
                            src=img_info["url"],
                            alt=venue_name if img_info["is_authentic"] else "Representative venue atmosphere",
                            className="yn-hero-photo"
                        )
                    ]
                ),
                html.Div(
                    "Authentic venue photo" if img_info["is_authentic"] else "AI-generated atmosphere preview",
                    style={
                        "fontSize": "11px",
                        "color": "#9696A3",
                        "textAlign": "right",
                        "marginTop": "8px",
                        "lineHeight": "1.4"
                    }
                )
            ]
        )
    else:
        hero_media = html.Div(
            className="yn-hero-artwork",
            style={"borderColor": f"{cat_color}55", "background": f"radial-gradient(circle at 30% 30%, {cat_color}33, #130B20 75%)"},
            children=[
                svg_icon(img_info["icon"], "yn-hero-artwork-icon"),
                html.Span(category, className="yn-hero-artwork-label", style={"color": cat_color}),
                html.Span("Representative imagery", className="yn-representative-label")
            ]
        )

    est_str = str(row.get("budget_estimate", "")).strip()
    has_est = bool(est_str and est_str != "Budget unavailable" and est_str.lower() not in ("nan", "none"))
    tier = str(row.get("pricing_confidence", "")).strip().upper()
    conf_label = "Verified estimate" if tier == "A" else ("Estimated" if tier == "B" else ("Approximate estimate" if tier == "C" else ""))
    conf_cls = "badge-tier-a" if tier == "A" else ("badge-tier-b" if tier == "B" else "badge-tier-c")

    pv_id = selection_data.get("primary_vibe", "dance_party")
    pv_title = dl.PRIMARY_VIBES.get(pv_id, {}).get("title", "Your Vibe")
    opt_ids = selection_data.get("optional_prefs") or []
    opt_labels = [
        t["label"] for t in dl.TARGET_10_OPTIONAL_TAGS
        if t["id"] in opt_ids
    ]

    ext_url, ext_label, _ = dl.resolve_venue_external_link(row)

    # Getting There directions
    is_origin_resolved = (
        starting_location is not None
        and starting_location.get("validation_status") == "valid"
        and isinstance(starting_location.get("resolved_coords"), dict)
        and "lat" in starting_location["resolved_coords"]
        and "lon" in starting_location["resolved_coords"]
    )
    v_lat, v_lon = row.get("latitude"), row.get("longitude")
    if is_origin_resolved and pd.notna(v_lat) and pd.notna(v_lon):
        o_lat = starting_location["resolved_coords"]["lat"]
        o_lon = starting_location["resolved_coords"]["lon"]
        directions_ui = html.Div(
            className="yn-directions-btns",
            children=[
                html.A([svg_icon("train", "ad-icon-white"), "Subway Directions"], href=build_google_maps_directions_url(o_lat, o_lon, v_lat, v_lon, "transit"), target="_blank", rel="noopener noreferrer", className="btn-direction btn-transit"),
                html.A([svg_icon("car", "ad-icon-white"), "Driving Directions"], href=build_google_maps_directions_url(o_lat, o_lon, v_lat, v_lon, "driving"), target="_blank", rel="noopener noreferrer", className="btn-direction btn-driving"),
            ]
        )
    else:
        directions_ui = html.P("Set a starting location on the Recommendations page to enable live Subway and Driving directions.", className="yn-muted-note")

    # Generate personalized outfit recommendation
    saved_style = outfit_style.get("style") if isinstance(outfit_style, dict) else outfit_style
    saved_style = saved_style if saved_style in outfit_service.VALID_STYLING_PREFERENCES else "gender_neutral"
    outfit = outfit_service.generate_outfit(
        row,
        primary_vibe=pv_id,
        optional_prefs=opt_ids,
        styling_preference=saved_style,
        variation=outfit_style.get("variation", 0) if isinstance(outfit_style, dict) and outfit_style.get("venue_id") == venue_id else 0,
    )

    desc_raw = str(row.get("description", "")).strip()
    generic_ph = f"{category} in {neighborhood}, {borough}."
    has_real_desc = bool(desc_raw and desc_raw.lower() not in ("nan", "none") and desc_raw != generic_ph)

    saved_date = itinerary_state.get("date") if isinstance(itinerary_state, dict) else None
    saved_time = itinerary_state.get("target_arrival") if isinstance(itinerary_state, dict) else None
    if selection_data.get("shared_date"):
        saved_date = selection_data["shared_date"]
    if selection_data.get("shared_arrival"):
        saved_time = selection_data["shared_arrival"]
    venue_comp = comparison_data.get(venue_id) if isinstance(comparison_data, dict) else None
    itin = itinerary_service.generate_itinerary(
        row,
        primary_vibe=pv_id,
        optional_prefs=opt_ids,
        target_date=saved_date,
        target_arrival_time=saved_time,
        travel_comparison=venue_comp,
    )

    # Use session-preserved playlist or generate initial mix if missing
    playlist = playlist_state if (isinstance(playlist_state, dict) and playlist_state.get("tracks")) else playlist_service.generate_playlist(
        row, primary_vibe=pv_id, optional_prefs=opt_ids, seed=0
    )

    venue_addr = _ad_card_address(row, neighborhood, borough)
    display_address = venue_addr if venue_addr else f"{neighborhood}, {borough}"
    dest_query = urllib.parse.quote(f"{venue_name}, {display_address}")
    standalone_directions_url = f"https://www.google.com/maps/search/?api=1&query={dest_query}"

    start_lbl = ""
    if is_origin_resolved and starting_location.get("display_label"):
        start_lbl = starting_location["display_label"]

    return [
        # Top Action Bar
        html.Div(
            className="yn-topbar",
            children=[
                html.Button("← Change Venue", id="your-night-change-btn", type="button", className="yn-change-btn"),
                html.Div(
                    style={"display": "flex", "alignItems": "center", "gap": "10px", "flexWrap": "wrap"},
                    children=[
                        html.Button(
                            [html.Span(className="fav-heart-icon"), html.Span("Saved" if venue_id in [str(x) for x in (favorite_ids or [])] else "Save Venue", className="fav-yn-label")],
                            id={"type": "btn-fav-venue", "index": f"yn:{venue_id}"},
                            type="button",
                            className="yn-change-btn btn-fav-yn" + (" is-saved" if venue_id in [str(x) for x in (favorite_ids or [])] else ""),
                            **{"data-fav-vid": str(venue_id)},
                        ),
                        html.A(ext_label, href=ext_url, target="_blank", rel="noopener noreferrer", className="btn-neon"),
                    ],
                ),
            ]
        ),
        # Immersive Hero Section
        html.Div(
            className="yn-hero-card",
            children=[
                html.Div(
                    className="yn-hero-left",
                    children=[
                        html.Div("YOUR NIGHT IS SET", className="yn-hero-eyebrow"),
                        html.Div("Tonight, you're going to", className="yn-hero-intro"),
                        html.H2(venue_name, className="yn-hero-title"),
                        html.Div(
                            className="yn-hero-meta",
                            children=[
                                html.Span([svg_icon("map_pin"), f"{neighborhood}, {borough}"], className="yn-meta-item"),
                                html.Span(category, className="yn-meta-cat", style={"color": cat_color}),
                            ]
                        ),
                        html.Div(
                            className="yn-hero-chips",
                            children=[
                                html.Span(pv_title, className="vibe-tag-pill rec-matched-tag-pill"),
                                *[html.Span(lbl, className="vibe-tag-pill") for lbl in opt_labels]
                            ]
                        ),
                        html.Div(
                            className="yn-hero-budget",
                            children=[
                                html.Span("Est. night out:", className="rec-budget-label"),
                                html.Span(est_str if has_est else "Budget unavailable", className="rec-budget-amount"),
                                *( [html.Span(conf_label, className=f"rec-budget-confidence {conf_cls}")] if has_est and conf_label else [] )
                            ]
                        )
                    ]
                ),
                html.Div(className="yn-hero-right", children=[hero_media])
            ]
        ),
        # Prominent Personalized Itinerary Section
        html.Div(
            className="yn-itinerary-card",
            children=[
                html.Div(
                    className="yn-itinerary-header",
                    children=[
                        html.Div(
                            children=[
                                html.H3("Your Itinerary", className="yn-itinerary-heading"),
                                html.P("Suggested evening flow tailored to your venue & target arrival.", className="yn-muted-note")
                            ]
                        ),
                        html.Div(
                            className="yn-itinerary-controls",
                            children=[
                                html.Div(
                                    className="yn-itinerary-field",
                                    children=[
                                        html.Label("Date", htmlFor="your-night-itinerary-date", className="yn-field-label"),
                                        dcc.DatePickerSingle(
                                            id="your-night-itinerary-date",
                                            date=itin["date"],
                                            display_format="MMM D, YYYY",
                                            className="yn-date-picker"
                                        )
                                    ]
                                ),
                                html.Div(
                                    className="yn-itinerary-field",
                                    children=[
                                        html.Label("Target Arrival", htmlFor="your-night-itinerary-time", className="yn-field-label"),
                                        dcc.Dropdown(
                                            id="your-night-itinerary-time",
                                            options=[
                                                {"label": "5:00 PM", "value": "17:00"},
                                                {"label": "5:30 PM", "value": "17:30"},
                                                {"label": "6:00 PM", "value": "18:00"},
                                                {"label": "6:30 PM", "value": "18:30"},
                                                {"label": "7:00 PM", "value": "19:00"},
                                                {"label": "7:30 PM", "value": "19:30"},
                                                {"label": "8:00 PM", "value": "20:00"},
                                                {"label": "8:30 PM", "value": "20:30"},
                                                {"label": "9:00 PM", "value": "21:00"},
                                                {"label": "9:30 PM", "value": "21:30"},
                                                {"label": "10:00 PM", "value": "22:00"},
                                                {"label": "10:30 PM", "value": "22:30"},
                                                {"label": "11:00 PM", "value": "23:00"},
                                                {"label": "11:30 PM", "value": "23:30"},
                                                {"label": "12:00 AM", "value": "00:00"},
                                                {"label": "12:30 AM", "value": "00:30"},
                                                {"label": "1:00 AM", "value": "01:00"},
                                                {"label": "1:30 AM", "value": "01:30"},
                                                {"label": "2:00 AM", "value": "02:00"},
                                            ],
                                            value=itin["target_arrival"],
                                            clearable=False,
                                            searchable=False,
                                            className="yn-time-dropdown"
                                        )
                                    ]
                                )
                            ]
                        )
                    ]
                ),
                html.Div(id="your-night-itinerary-timeline", children=_build_itinerary_timeline_ui(itin))
            ]
        ),
        # Personalized Outfit Recommendation Section (Your AfterDark Look)
        html.Div(
            className="yn-look-card",
            children=[
                html.Div(
                    className="yn-look-header",
                    children=[
                        html.Div(
                            children=[
                                html.Div("DRESS FOR THE NIGHT", className="yn-hero-eyebrow"),
                                html.H3("Your AfterDark Look", className="yn-itinerary-heading"),
                                html.P(f"Inspired by your night in {neighborhood}", className="yn-muted-note")
                            ]
                        ),
                        dcc.RadioItems(
                            id="your-night-outfit-style-radio",
                            options=[
                                {"label": "Masculine", "value": "masculine"},
                                {"label": "Feminine", "value": "feminine"},
                                {"label": "Gender-neutral", "value": "gender_neutral"},
                            ],
                            value=saved_style,
                            className="yn-look-style-pills",
                            inline=True
                        ),
                        html.Button(
                            "Switch Up My Look",
                            id="ad-look-shuffle",
                            n_clicks=0,
                            className="ad-look-shuffle"
                        )
                    ]
                ),
                html.Div(id="your-night-outfit-body", children=_build_outfit_body_ui(outfit))
            ]
        ),
        # AfterDark Mix Pregame Playlist Section
        html.Div(
            className="yn-mix-card",
            children=[
                html.Div(
                    className="yn-mix-header",
                    children=[
                        html.Div(
                            children=[
                                html.Div("PREGAME SOUNDTRACK", className="yn-hero-eyebrow"),
                                html.H3("Your AfterDark Mix", className="yn-itinerary-heading")
                            ]
                        ),
                        html.Div(
                            className="yn-mix-actions",
                            children=[
                                dcc.Loading(
                                    type="circle",
                                    color="#1ED760",
                                    delay_show=0,
                                    children=html.Div(
                                        id="your-night-spotify-controls",
                                        children=_build_spotify_controls_ui(venue_id, playlist, saved_spotify_state, url_search)
                                    )
                                ),
                                html.Button(
                                    [svg_icon("surprise_me", "ad-icon-reset"), "Regenerate Mix"],
                                    id="your-night-regen-mix-btn",
                                    type="button",
                                    className="yn-change-btn"
                                )
                            ]
                        )
                    ]
                ),
                html.Div(id="your-night-mix-body", children=_build_playlist_body_ui(playlist))
            ]
        ),
        # Secondary Modular Sections Grid
        html.Div(
            className="yn-modules-grid",
            children=[
                # Card 1: Before You Go
                html.Div(
                    className="yn-module-card yn-card-before-go",
                    children=[
                        html.H4("Before You Go", className="yn-module-title"),
                        html.Div(
                            className="yn-price-standalone-box",
                            children=[
                                html.Div("ESTIMATED SPEND", className="yn-price-standalone-label"),
                                html.Div(
                                    est_str if has_est else "Unavailable",
                                    className="yn-price-standalone-val" if has_est else "yn-price-standalone-val yn-price-standalone-muted"
                                ),
                                html.Div(
                                    f"{conf_label} • admission + 2 drinks" if has_est else "Pricing varies by event & date",
                                    className="yn-price-standalone-sub"
                                )
                            ]
                        ),
                        html.P(desc_raw if has_real_desc else f"{category} in {neighborhood}, {borough}.", className="yn-module-body")
                    ]
                ),
                # Card 2: Getting There
                html.Div(
                    className="yn-module-card yn-card-getting-there",
                    children=[
                        html.H4("Getting There", className="yn-module-title"),
                        html.Div(
                            className="yn-venue-address-block",
                            children=[
                                html.Div(venue_name, className="yn-venue-name-bold"),
                                html.Div([svg_icon("map_pin", "yn-address-pin-icon"), display_address], className="yn-venue-address-line")
                            ]
                        ),
                        *(
                            [html.Div(f"Departing from {start_lbl}", className="yn-departing-from-line")]
                            if (is_origin_resolved and start_lbl) else []
                        ),
                        html.Div(
                            className="yn-directions-actions",
                            children=[
                                *(
                                    [directions_ui] if is_origin_resolved else [
                                        html.A(
                                            [svg_icon("compass", "ad-icon-white"), "Get Directions"],
                                            href=standalone_directions_url,
                                            target="_blank",
                                            rel="noopener noreferrer",
                                            className="btn-direction btn-transit"
                                        )
                                    ]
                                )
                            ]
                        )
                    ]
                ),
                # Card 3: Share Your Night
                html.Div(
                    className="yn-module-card yn-card-share-night",
                    children=[
                        html.H4("Share Your Night", className="yn-module-title"),
                        html.P("Good nights are better together.", className="yn-module-body yn-share-body"),
                        html.Div(
                            className="ad-share-actions yn-share-actions-layout",
                            children=[
                                html.Button(
                                    [svg_icon("share", "ad-icon-white"), "Share Night"],
                                    type="button",
                                    className="btn-share-primary",
                                    **{"data-ad-share": "native"}
                                ),
                                html.Div(
                                    className="yn-share-secondary-row",
                                    children=[
                                        html.Button(
                                            [svg_icon("bookmark", "ad-icon-subtle"), "Copy Link"],
                                            type="button",
                                            className="btn-share-secondary",
                                            **{"data-ad-share": "copy"}
                                        ),
                                        html.Button(
                                            [svg_icon("download", "ad-icon-subtle"), "Save Card"],
                                            type="button",
                                            className="btn-share-secondary",
                                            **{"data-ad-share": "png"}
                                        )
                                    ]
                                )
                            ],
                            **{
                                "data-venue": venue_id,
                                "data-vibe": pv_id,
                                "data-prefs": ",".join(opt_ids),
                                "data-address": venue_addr if venue_addr else display_address
                            }
                        ),
                        html.P("", role="status", className="ad-share-status")
                    ]
                )
            ]
        )
    ]


# Callback K: Dynamically Update Itinerary Timeline & Persist Session State
@app.callback(
    Output("your-night-itinerary-timeline", "children"),
    Output("your-night-itinerary-store", "data"),
    Input("your-night-itinerary-date", "date", allow_optional=True),
    Input("your-night-itinerary-time", "value", allow_optional=True),
    State("travel-comparison-store", "data"),
    State("your-night-selection-store", "data"),
    prevent_initial_call=True
)
def update_your_night_itinerary(target_date, target_time, comparison_data, selection_data):
    if not target_date or not target_time:
        return no_update, no_update
    if not selection_data or not selection_data.get("venue_id"):
        return no_update, no_update
    venue_id = str(selection_data["venue_id"])
    match = df_recs[df_recs["id"].astype(str) == venue_id]
    if match.empty:
        return no_update, no_update
    row = match.iloc[0]
    venue_comp = comparison_data.get(venue_id) if isinstance(comparison_data, dict) else None
    itin = itinerary_service.generate_itinerary(
        row,
        primary_vibe=selection_data.get("primary_vibe", "dance_party"),
        optional_prefs=selection_data.get("optional_prefs") or [],
        target_date=target_date,
        target_arrival_time=target_time,
        travel_comparison=venue_comp,
    )
    return _build_itinerary_timeline_ui(itin), {"date": itin["date"], "target_arrival": itin["target_arrival"]}


# Callback L: Update Outfit Recommendations When Styling Preference Changes
@app.callback(
    Output("your-night-outfit-body", "children"),
    Output("your-night-outfit-store", "data"),
    Input("your-night-outfit-style-radio", "value"),
    Input("ad-look-shuffle", "n_clicks"),
    State("your-night-outfit-store", "data"),
    State("your-night-selection-store", "data"),
    prevent_initial_call=True
)
def update_your_night_outfit(styling_pref, shuffle_clicks, previous, selection_data):
    if not selection_data or not selection_data.get("venue_id"):
        return no_update, no_update
    venue_id = str(selection_data["venue_id"])
    match = df_recs[df_recs["id"].astype(str) == venue_id]
    if match.empty:
        return no_update, no_update
    row = match.iloc[0]
    outfit = outfit_service.generate_outfit(
        row,
        primary_vibe=selection_data.get("primary_vibe", "dance_party"),
        optional_prefs=selection_data.get("optional_prefs") or [],
        styling_preference=styling_pref or "gender_neutral",
        variation=(int(previous.get("variation", 0)) + 1) % 2 if ctx.triggered_id == "ad-look-shuffle" and isinstance(previous, dict) and previous.get("venue_id") == venue_id else (1 if ctx.triggered_id == "ad-look-shuffle" else 0),
    )
    return _build_outfit_body_ui(outfit), {"style": outfit["styling_preference"], "variation": outfit["variation"], "venue_id": venue_id}


# Callback M: Regenerate AfterDark Mix Playlist (Controlled Variation)
@app.callback(
    Output("your-night-mix-body", "children"),
    Output("your-night-playlist-store", "data", allow_duplicate=True),
    Output("your-night-spotify-save-store", "data", allow_duplicate=True),
    Output("your-night-spotify-controls", "children", allow_duplicate=True),
    Input("your-night-regen-mix-btn", "n_clicks"),
    State("your-night-selection-store", "data"),
    State("your-night-playlist-store", "data"),
    prevent_initial_call=True
)
def regenerate_your_night_mix(n_clicks, selection_data, current_playlist):
    if not n_clicks or not selection_data or not selection_data.get("venue_id"):
        return no_update, no_update, no_update, no_update
    venue_id = str(selection_data["venue_id"])
    match = df_recs[df_recs["id"].astype(str) == venue_id]
    if match.empty:
        return no_update, no_update, no_update, no_update
    prev_seed = int(current_playlist.get("seed", 0)) if isinstance(current_playlist, dict) else 0
    new_playlist = playlist_service.generate_playlist(
        match.iloc[0],
        primary_vibe=selection_data.get("primary_vibe", "dance_party"),
        optional_prefs=selection_data.get("optional_prefs") or [],
        seed=prev_seed + 1,
    )
    return _build_playlist_body_ui(new_playlist), new_playlist, None, _build_spotify_controls_ui(venue_id, new_playlist, None, None)


# Callback N: Save Generated AfterDark Mix to Private Spotify Playlist
@app.callback(
    Output("your-night-spotify-controls", "children", allow_duplicate=True),
    Output("your-night-spotify-save-store", "data", allow_duplicate=True),
    Input("your-night-spotify-save-btn", "n_clicks"),
    State("your-night-selection-store", "data"),
    State("your-night-playlist-store", "data"),
    State("your-night-spotify-save-store", "data"),
    prevent_initial_call=True
)
def save_mix_to_spotify(n_clicks, selection_data, playlist_state, saved_state):
    if not n_clicks or not selection_data or not selection_data.get("venue_id") or not playlist_state:
        return no_update, no_update
    venue_id = str(selection_data["venue_id"])
    pl_seed = int(playlist_state.get("seed", 0))

    # Prevent duplicate playlist creation for same venue + mix seed
    if (
        isinstance(saved_state, dict)
        and str(saved_state.get("venue_id")) == venue_id
        and int(saved_state.get("seed", -1)) == pl_seed
        and saved_state.get("playlist_url")
        and int(saved_state.get("inserted_count", 0)) > 0
    ):
        return _build_spotify_controls_ui(venue_id, playlist_state, saved_state, None), no_update

    sid = _get_or_create_sid()
    token, tok_err = spotify_service.get_valid_access_token(sid)
    if tok_err or not token:
        err_ui = html.Div(
            className="yn-spotify-controls",
            children=[
                html.A("Reconnect Spotify", href="/spotify/login", className="btn-spotify"),
                html.Span(tok_err or "Session expired. Please reconnect.", className="yn-spotify-status-err")
            ]
        )
        return err_ui, no_update

    pending_id = None
    pending_url = None
    if (
        isinstance(saved_state, dict)
        and str(saved_state.get("venue_id")) == venue_id
        and int(saved_state.get("seed", -1)) == pl_seed
        and int(saved_state.get("inserted_count", 0)) == 0
    ):
        pending_id = saved_state.get("playlist_id")
        pending_url = saved_state.get("playlist_url")

    result = spotify_service.create_and_populate_playlist(
        token,
        playlist_state,
        existing_playlist_id=pending_id,
        existing_playlist_url=pending_url,
    )
    if not result.get("ok"):
        pending_state = None
        if result.get("playlist_id"):
            pending_state = {
                "venue_id": venue_id,
                "seed": pl_seed,
                "playlist_id": result["playlist_id"],
                "playlist_url": result.get("playlist_url", ""),
                "inserted_count": 0,
            }
        err_ui = html.Div(
            className="yn-spotify-controls",
            children=[
                html.Button("Retry Save to Spotify", id="your-night-spotify-save-btn", type="button", className="btn-spotify"),
                html.Span(result.get("error", "Could not save playlist."), className="yn-spotify-status-err")
            ]
        )
        return err_ui, pending_state if pending_state is not None else no_update

    new_saved = {
        "venue_id": venue_id,
        "seed": pl_seed,
        "playlist_id": result["playlist_id"],
        "playlist_url": result["playlist_url"],
        "matched_count": result["matched_count"],
        "inserted_count": result["inserted_count"],
        "total_count": result["total_count"],
    }
    return _build_spotify_controls_ui(venue_id, playlist_state, new_saved, None), new_saved


# -----------------------------------------------------------------------------
# 8. LOCAL DEVELOPMENT RUNNER
# -----------------------------------------------------------------------------


# AfterDark Explore venue selection
@app.callback(
    Output("overview-selected-venue", "children"),
    Output("overview-selected-venue", "style"),
    Input("overview-map", "clickData"),
    Input("overview-borough-filter", "value"),
    Input("overview-category-filter", "value"),
    Input("overview-neighborhood-filter", "value"),
    Input("overview-search-input", "value"),
    prevent_initial_call=True
)
def preview_overview_venue(click_data, borough, category, neighborhood, search):
    hidden = {"display": "none"}

    if ctx.triggered_id != "overview-map":
        return [], hidden

    if not click_data or not click_data.get("points"):
        return [], hidden

    custom = click_data["points"][0].get("customdata")

    if not custom or len(custom) < 2:
        return [], hidden

    venue_id = str(custom[1])

    match = df_recs[df_recs["id"].astype(str) == venue_id]

    if match.empty:
        return html.Div(
            "Night planning is unavailable for this venue.",
            className="ad-explore-preview"
        ), {"display": "block"}

    row = match.iloc[0]
    name = str(row.get("name", "Selected Venue"))
    category = str(row.get("primary_category", "Nightlife"))
    neighborhood = str(row.get("neighborhood", ""))
    borough = str(row.get("borough", ""))

    return html.Div(
        className="ad-explore-preview",
        children=[
            html.Div([
                html.Div(
                    "EXPLORE NYC / SELECTED VENUE",
                    className="ad-explore-eyebrow"
                ),
                html.H3(name, className="ad-explore-name"),
                html.Div(
                    f"{category} | {neighborhood}, {borough}",
                    className="ad-explore-meta"
                )
            ]),
            html.Button(
                "Make This My Night",
                id={"type": "btn-make-my-night", "index": "explore:" + venue_id},
                type="button",
                className="btn-make-my-night"
            )
        ]
    ), {"display": "block"}


auth_service.register_auth_callbacks(app, df_recs=df_recs, venue_image_service=venue_image_service)


@app.callback(
    Output("favorites-store", "data"),
    Output("favorites-guest-toast", "children"),
    Output("favorites-guest-toast", "style"),
    Input("auth-session-store", "data"),
    Input({"type": "btn-fav-venue", "index": dash.ALL}, "n_clicks"),
    Input("fav-toast-close-btn", "n_clicks", allow_optional=True),
    State("favorites-store", "data"),
    prevent_initial_call=False,
)
def sync_and_toggle_favorites(session_data, fav_clicks, toast_close_clicks, current_favs):
    trig = ctx.triggered_id
    hide_toast = {"display": "none"}

    if trig == "fav-toast-close-btn":
        return no_update, no_update, hide_toast

    if trig == "auth-session-store" or trig is None:
        if not session_data:
            return None, no_update, hide_toast
        ok, ids, _ = favorites_service.fetch_user_favorites(session_data)
        if not ok:
            return ([] if current_favs is None else no_update), no_update, hide_toast
        return ids, no_update, hide_toast

    if isinstance(trig, dict) and trig.get("type") == "btn-fav-venue":
        if not ctx.triggered or not ctx.triggered[0].get("value"):
            return no_update, no_update, hide_toast
        raw_idx = str(trig.get("index", ""))
        vid = raw_idx.split(":", 1)[1] if ":" in raw_idx else raw_idx

        if not session_data or not session_data.get("access_token"):
            toast_ui = html.Div(
                className="fav-guest-toast-inner",
                children=[
                    html.Span("Sign in or create an account to save venues to your Favorites."),
                    html.Button("✕", id="fav-toast-close-btn", type="button", className="fav-toast-close"),
                ],
            )
            return no_update, toast_ui, {"display": "flex"}

        ok, _is_saved, updated_ids, msg = favorites_service.toggle_favorite(session_data, vid, current_favs=current_favs)
        if ok:
            return updated_ids, no_update, hide_toast
        err_toast = html.Div(
            className="fav-guest-toast-inner",
            children=[
                html.Span(msg or "Could not update Favorites. Please try again."),
                html.Button("✕", id="fav-toast-close-btn", type="button", className="fav-toast-close"),
            ],
        )
        return list(current_favs or []), err_toast, {"display": "flex"}

    return no_update, no_update, hide_toast


app.clientside_callback(
    """
    function(favIds) {
        const saved = new Set((favIds || []).map(String));
        window.__adFavSet = saved;
        document.querySelectorAll('[data-fav-vid]').forEach(btn => {
            btn.removeAttribute('data-fav-pending');
        });
        if (window.__adSyncFavHearts) {
            window.__adSyncFavHearts(saved);
        }
        return Date.now();
    }
    """,
    Output("favorites-sync-dummy-store", "data"),
    Input("favorites-store", "data"),
    Input("your-night-content", "children"),
)


app.clientside_callback(
    """
    function(locationData, recsChildren) {
        var resolved = Boolean(
            locationData &&
            locationData.validation_status === 'valid' &&
            locationData.resolved_coords &&
            locationData.resolved_coords.lat !== undefined &&
            locationData.resolved_coords.lon !== undefined
        );
        var oLat = resolved ? locationData.resolved_coords.lat : null;
        var oLon = resolved ? locationData.resolved_coords.lon : null;
        var startLabel = (locationData && locationData.display_label) ? locationData.display_label : 'starting point';
        var disabledMsg = (locationData && locationData.message) ? locationData.message : 'Choose a starting location above to get directions.';

        document.querySelectorAll('.rec-directions-row[data-vlat][data-vlon]').forEach(function(row) {
            var vLat = row.getAttribute('data-vlat');
            var vLon = row.getAttribute('data-vlon');
            row.querySelectorAll('a[data-dir-mode]').forEach(function(a) {
                var mode = a.getAttribute('data-dir-mode');
                if (resolved) {
                    var url = 'https://www.google.com/maps/dir/?api=1&origin=' + encodeURIComponent(oLat + ',' + oLon) + '&destination=' + encodeURIComponent(vLat + ',' + vLon) + '&travelmode=' + mode;
                    a.setAttribute('href', url);
                    a.setAttribute('target', '_blank');
                    a.setAttribute('rel', 'noopener noreferrer');
                    a.removeAttribute('aria-disabled');
                    a.className = 'btn-direction ' + (mode === 'transit' ? 'btn-transit' : 'btn-driving');
                    a.setAttribute('title', 'Open Google Maps ' + mode + ' directions from ' + startLabel);
                } else {
                    a.setAttribute('href', '#');
                    a.removeAttribute('target');
                    a.setAttribute('aria-disabled', 'true');
                    a.className = 'btn-direction btn-direction-disabled';
                    a.setAttribute('title', disabledMsg);
                }
            });
        });
        return window.dash_clientside.no_update;
    }
    """,
    Output("location-cards-sync-dummy", "children"),
    Input("plan-night-location-store", "data"),
    Input("recs-cards-container", "children"),
)

if __name__ == "__main__":
    app.run(debug=True, port=8050)
