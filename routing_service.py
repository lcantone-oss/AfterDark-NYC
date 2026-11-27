"""
routing_service.py
AFTERDARK NYC — Phase 2: Transportation Routing Architecture

Provides transit-versus-driving travel-time comparisons for NYC nightlife venues.
Designed as a pluggable, provider-agnostic adapter.

SAFETY & COMPLIANCE:
- Provider calls remain strictly disabled until explicit configuration and approval:
    ROUTING_PROVIDER_APPROVED must be set to 'true' in environment.
- Zero routing requests on page load or filter changes.
- Maximum 2 requests per user comparison (1 transit, 1 driving).
- Strict in-memory rate limiting and budget controls.
- In-memory short-lived cache (10 min) to avoid duplicate requests; no disk or CSV storage.
- Never logs or stores user coordinates or secret API keys.
- Free allowances and ToS display terms documented.
"""

import os
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
import re
import time
from typing import Optional, Dict, Any, Tuple
import requests

# -----------------------------------------------------------------------------
# 1. PROVIDER STATES & CONFIGURATION
# -----------------------------------------------------------------------------
STATE_READY = "ready"
STATE_NOT_CONFIGURED = "not_configured"
STATE_LOADING = "loading"
STATE_NO_ROUTE = "no_route"
STATE_PROVIDER_ERROR = "provider_error"
STATE_RATE_LIMITED = "rate_limited"

# NYC Bounding Box for sanity checking: min_lon, min_lat, max_lon, max_lat
NYC_BBOX = (-74.25909, 40.477399, -73.700272, 40.917577)

# In-memory session cache for duplicate prevention:
# key: (round(orig_lat, 4), round(orig_lon, 4), round(dest_lat, 4), round(dest_lon, 4), departure_time) -> (timestamp, result_dict)
_ROUTING_CACHE: Dict[Tuple, Tuple[float, Dict[str, Any]]] = {}
CACHE_TTL_SECONDS = 600  # 10 minutes

# Request budget & rate limiting (per-process memory tracker)
_REQUEST_TIMESTAMPS = []
MAX_REQUESTS_PER_MINUTE = 20
DAILY_BUDGET = 200
_DAILY_REQUEST_COUNT = 0
_DAILY_RESET_TIME = time.time() + 86400


def is_provider_approved() -> bool:
    """Checks whether the external routing provider has been explicitly approved by the developer/owner."""
    return os.environ.get("ROUTING_PROVIDER_APPROVED", "false").strip().lower() in ("true", "1", "yes")


def get_routing_api_key() -> Optional[str]:
    """
    Safely retrieves the routing API key from environment variables or .env.
    Checks GOOGLE_ROUTES_API_KEY, GOOGLE_MAPS_API_KEY, and ROUTING_API_KEY.
    Does NOT assume Geoapify geocoding key enables Google Routes API.
    """
    for key_name in ("GOOGLE_ROUTES_API_KEY", "GOOGLE_MAPS_API_KEY", "ROUTING_API_KEY"):
        val = os.environ.get(key_name)
        if val and str(val).strip():
            return str(val).strip()

    # Check local .env file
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
                        if k in ("GOOGLE_ROUTES_API_KEY", "GOOGLE_MAPS_API_KEY", "ROUTING_API_KEY") and v:
                            return v
        except Exception:
            pass
    return None


def get_provider_status() -> str:
    """
    Returns the current readiness state of the routing service.
    Remains 'not_configured' until explicitly approved and configured with an API key.
    """
    if not is_provider_approved():
        return STATE_NOT_CONFIGURED
    key = get_routing_api_key()
    if not key:
        return STATE_NOT_CONFIGURED
    return STATE_READY


# -----------------------------------------------------------------------------
# 2. RATE LIMITING & CACHE MANAGEMENT
# -----------------------------------------------------------------------------
def _check_rate_limit() -> bool:
    """Enforces in-memory rate limiting and request budget. Returns True if allowed."""
    global _DAILY_REQUEST_COUNT, _DAILY_RESET_TIME, _REQUEST_TIMESTAMPS
    now = time.time()

    # Reset daily budget counter after 24h
    if now > _DAILY_RESET_TIME:
        _DAILY_REQUEST_COUNT = 0
        _DAILY_RESET_TIME = now + 86400

    if _DAILY_REQUEST_COUNT >= DAILY_BUDGET:
        return False

    # Filter timestamps from the last 60 seconds
    _REQUEST_TIMESTAMPS = [t for t in _REQUEST_TIMESTAMPS if now - t < 60]
    if len(_REQUEST_TIMESTAMPS) >= MAX_REQUESTS_PER_MINUTE:
        return False

    return True


def _record_request_made():
    """Records a single outbound request timestamp."""
    global _DAILY_REQUEST_COUNT
    _REQUEST_TIMESTAMPS.append(time.time())
    _DAILY_REQUEST_COUNT += 1


def clear_cache():
    """Clears in-memory route cache (useful for testing)."""
    global _ROUTING_CACHE, _REQUEST_TIMESTAMPS, _DAILY_REQUEST_COUNT
    _ROUTING_CACHE.clear()
    _REQUEST_TIMESTAMPS.clear()
    _DAILY_REQUEST_COUNT = 0


# -----------------------------------------------------------------------------
# 3. PROVIDER INTERFACE & ADAPTERS
# -----------------------------------------------------------------------------
class BaseRoutingProvider:
    """Abstract interface for transit and driving route providers."""

    def compute_comparison(
        self,
        orig_lat: float,
        orig_lon: float,
        dest_lat: float,
        dest_lon: float,
        departure_time: str = "now"
    ) -> Dict[str, Any]:
        raise NotImplementedError


class GoogleRoutesProvider(BaseRoutingProvider):
    """
    Adapter for Google Maps Routes API (ComputeRoutes v2).
    Docs: https://developers.google.com/maps/documentation/routes/compute_route_directions

    Supports:
    - Transit: MTA Subway, buses, and walking transfers.
    - Driving: Duration estimates with TRAFFIC_UNAWARE by default (no fabricated live traffic).
    """

    ENDPOINT = "https://routes.googleapis.com/directions/v2:computeRoutes"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def _call_compute_route(self, orig_lat: float, orig_lon: float, dest_lat: float, dest_lon: float, mode: str) -> Optional[int]:
        """
        Calls Google Routes API for a single travel mode.
        Returns duration in integer minutes, or None if route not found / error.
        Never logs API key or precise URLs with secrets.
        """
        if not _check_rate_limit():
            raise RuntimeError("Rate limit or request budget exceeded.")

        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.api_key,
            "X-Goog-FieldMask": "routes.duration,routes.distanceMeters"
        }

        body: Dict[str, Any] = {
            "origin": {
                "location": {"latLng": {"latitude": orig_lat, "longitude": orig_lon}}
            },
            "destination": {
                "location": {"latLng": {"latitude": dest_lat, "longitude": dest_lon}}
            },
            "travelMode": mode
        }

        if mode == "DRIVE":
            body["routingPreference"] = "TRAFFIC_UNAWARE"

        _record_request_made()
        resp = requests.post(self.ENDPOINT, json=body, headers=headers, timeout=5.0)

        if resp.status_code == 429:
            raise PermissionError("Quota or rate limit reached on provider.")
        if resp.status_code in (401, 403):
            raise ConnectionRefusedError("Provider authentication failed.")
        if resp.status_code >= 500:
            raise ConnectionError(f"Provider returned server error {resp.status_code}.")

        resp.raise_for_status()
        data = resp.json()

        routes = data.get("routes", [])
        if not routes:
            return None

        # Google returns duration as string e.g. '1440s'
        dur_str = routes[0].get("duration", "0s")
        match = re.match(r"^(\d+)s$", dur_str)
        if match:
            seconds = int(match.group(1))
            return max(1, round(seconds / 60))
        return None

    def compute_comparison(
        self,
        orig_lat: float,
        orig_lon: float,
        dest_lat: float,
        dest_lon: float,
        departure_time: str = "now"
    ) -> Dict[str, Any]:
        """Performs at most 2 requests (transit + driving) and returns structured comparison."""
        transit_mins = None
        driving_mins = None

        # 1. Transit route
        try:
            transit_mins = self._call_compute_route(orig_lat, orig_lon, dest_lat, dest_lon, "TRANSIT")
        except PermissionError:
            return {
                "status": STATE_RATE_LIMITED,
                "transit": None,
                "driving": None,
                "departure_label": "Depart Now",
                "message": "Comparison rate limit reached. Please try again shortly."
            }
        except (ConnectionError, ConnectionRefusedError, requests.exceptions.RequestException):
            return {
                "status": STATE_PROVIDER_ERROR,
                "transit": None,
                "driving": None,
                "departure_label": "Depart Now",
                "message": "Routing service temporarily unavailable. You can still open Google Maps directions."
            }

        # 2. Driving route
        try:
            driving_mins = self._call_compute_route(orig_lat, orig_lon, dest_lat, dest_lon, "DRIVE")
        except PermissionError:
            return {
                "status": STATE_RATE_LIMITED,
                "transit": None,
                "driving": None,
                "departure_label": "Depart Now",
                "message": "Comparison rate limit reached. Please try again shortly."
            }
        except Exception:
            # If driving fails but transit succeeded, partial is handled gracefully
            driving_mins = None

        if transit_mins is None and driving_mins is None:
            return {
                "status": STATE_NO_ROUTE,
                "transit": None,
                "driving": None,
                "departure_label": "Depart Now",
                "message": "No direct transit or driving route found between these locations."
            }

        return {
            "status": STATE_READY,
            "transit": {
                "duration_minutes": transit_mins,
                "duration_text": f"{transit_mins} mins" if transit_mins else "N/A",
                "mode": "Subway / Transit"
            } if transit_mins else None,
            "driving": {
                "duration_minutes": driving_mins,
                "duration_text": f"{driving_mins} mins" if driving_mins else "N/A",
                "mode": "Driving / Uber"
            } if driving_mins else None,
            "departure_label": "Depart Now",
            "message": "Estimates depend on departure time. Uber pickup and waiting time not included."
        }


# -----------------------------------------------------------------------------
# 4. PUBLIC API
# -----------------------------------------------------------------------------
def compare_travel_times(
    origin: Tuple[float, float],
    destination: Tuple[float, float],
    departure_time: str = "now",
    provider: Optional[BaseRoutingProvider] = None
) -> Dict[str, Any]:
    """
    Main entry point for comparing transit vs driving travel times.

    Arguments:
        origin: (lat, lon) tuple for starting location.
        destination: (lat, lon) tuple for venue location.
        departure_time: Departure time specifier ('now' for initial stage).
        provider: Optional dependency-injected provider (used for testing).

    Returns:
        Structured dictionary with status, transit, driving, and message fields.
    """
    # 1. Validate inputs
    if not origin or len(origin) != 2 or not destination or len(destination) != 2:
        return {
            "status": STATE_PROVIDER_ERROR,
            "transit": None,
            "driving": None,
            "departure_label": "Depart Now",
            "message": "Invalid origin or destination coordinates provided."
        }

    orig_lat, orig_lon = origin
    dest_lat, dest_lon = destination

    try:
        orig_lat = float(orig_lat)
        orig_lon = float(orig_lon)
        dest_lat = float(dest_lat)
        dest_lon = float(dest_lon)
    except (TypeError, ValueError):
        return {
            "status": STATE_PROVIDER_ERROR,
            "transit": None,
            "driving": None,
            "departure_label": "Depart Now",
            "message": "Coordinates must be valid numbers."
        }

    # Verify coordinate bounds
    if not (-90.0 <= orig_lat <= 90.0 and -180.0 <= orig_lon <= 180.0 and
            -90.0 <= dest_lat <= 90.0 and -180.0 <= dest_lon <= 180.0):
        return {
            "status": STATE_PROVIDER_ERROR,
            "transit": None,
            "driving": None,
            "departure_label": "Depart Now",
            "message": "Coordinates are out of geographical range."
        }

    # 2. Check in-memory cache to prevent duplicate calls
    cache_key = (
        round(orig_lat, 4), round(orig_lon, 4),
        round(dest_lat, 4), round(dest_lon, 4),
        departure_time
    )
    now = time.time()
    if cache_key in _ROUTING_CACHE:
        cached_time, cached_val = _ROUTING_CACHE[cache_key]
        if now - cached_time < CACHE_TTL_SECONDS:
            return cached_val

    # 3. Check provider readiness / approval gate
    if provider is None:
        status = get_provider_status()
        if status == STATE_NOT_CONFIGURED:
            return {
                "status": STATE_NOT_CONFIGURED,
                "transit": None,
                "driving": None,
                "departure_label": "Depart Now",
                "message": "Travel-time comparison is not connected yet. You can still open directions in Google Maps."
            }
        key = get_routing_api_key()
        provider = GoogleRoutesProvider(api_key=key)

    # 4. Perform comparison calculation
    try:
        result = provider.compute_comparison(orig_lat, orig_lon, dest_lat, dest_lon, departure_time)
    except Exception as e:
        result = {
            "status": STATE_PROVIDER_ERROR,
            "transit": None,
            "driving": None,
            "departure_label": "Depart Now",
            "message": "Routing service encountered an unexpected error. You can still use Google Maps directions."
        }

    # 5. Cache result in memory
    _ROUTING_CACHE[cache_key] = (now, result)
    return result
