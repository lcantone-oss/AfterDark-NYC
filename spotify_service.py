"""
AfterDark NYC — Spotify Web API Integration Service (Phase 7B)
Handles OAuth 2.0 Authorization Code flow, session-isolated token management,
track matching/validation, private playlist creation, and graceful error handling.
"""

import os
import re
import secrets
import time
import unicodedata
from urllib.parse import urlencode
import requests

# AfterDark Spotify performance
import threading
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict

_search_workers = ThreadPoolExecutor(max_workers=4)
_search_local = threading.local()
_track_cache = OrderedDict()
_cache_lock = threading.Lock()
_CACHE_TTL = 3600

def _search_session():
    if not hasattr(_search_local, "session"):
        _search_local.session = requests.Session()
    return _search_local.session




SPOTIFY_AUTHORIZE_URL = "https://accounts.spotify.com/authorize"
SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SPOTIFY_API_BASE = "https://api.spotify.com/v1"
SPOTIFY_SCOPES = "playlist-modify-private playlist-read-private"

# Server-side in-memory token store keyed by opaque session ID (never exposed to client/logs)
_SERVER_TOKEN_STORE = {}


def get_spotify_config():
    return {
        "client_id": os.environ.get("SPOTIFY_CLIENT_ID", "").strip(),
        "client_secret": os.environ.get("SPOTIFY_CLIENT_SECRET", "").strip(),
        "redirect_uri": os.environ.get("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8053/spotify/callback").strip(),
    }


def is_spotify_configured():
    cfg = get_spotify_config()
    return bool(cfg["client_id"] and cfg["client_secret"] and cfg["redirect_uri"])


def build_authorize_url(state=None):
    cfg = get_spotify_config()
    if not cfg["client_id"]:
        return None, None
    oauth_state = state or secrets.token_urlsafe(24)
    params = {
        "client_id": cfg["client_id"],
        "response_type": "code",
        "redirect_uri": cfg["redirect_uri"],
        "scope": SPOTIFY_SCOPES,
        "state": oauth_state,
        "show_dialog": "false",
    }
    return f"{SPOTIFY_AUTHORIZE_URL}?{urlencode(params)}", oauth_state


def exchange_code_for_token(code):
    cfg = get_spotify_config()
    if not cfg["client_id"] or not cfg["client_secret"]:
        return None, "Spotify credentials are not configured in environment variables."
    try:
        resp = requests.post(
            SPOTIFY_TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": cfg["redirect_uri"],
                "client_id": cfg["client_id"],
                "client_secret": cfg["client_secret"],
            },
            timeout=10,
        )
        if resp.status_code != 200:
            return None, f"Spotify token exchange failed (HTTP {resp.status_code})."
        payload = resp.json()
        return {
            "access_token": payload.get("access_token"),
            "refresh_token": payload.get("refresh_token"),
            "expires_at": time.time() + int(payload.get("expires_in", 3600)) - 30,
        }, None
    except requests.RequestException:
        return None, "Network error while contacting Spotify authentication service."


def refresh_access_token(refresh_token):
    cfg = get_spotify_config()
    if not refresh_token or not cfg["client_id"] or not cfg["client_secret"]:
        return None, "Missing refresh token or Spotify credentials."
    try:
        resp = requests.post(
            SPOTIFY_TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": cfg["client_id"],
                "client_secret": cfg["client_secret"],
            },
            timeout=10,
        )
        if resp.status_code != 200:
            return None, f"Spotify session expired (HTTP {resp.status_code}). Please reconnect."
        payload = resp.json()
        return {
            "access_token": payload.get("access_token"),
            "refresh_token": payload.get("refresh_token") or refresh_token,
            "expires_at": time.time() + int(payload.get("expires_in", 3600)) - 30,
        }, None
    except requests.RequestException:
        return None, "Network error while refreshing Spotify session."


def store_session_tokens(session_id, token_data):
    if session_id and isinstance(token_data, dict):
        _SERVER_TOKEN_STORE[session_id] = token_data


def get_valid_access_token(session_id):
    """Returns (access_token, error_msg) for a given opaque session_id, refreshing if expired."""
    if not session_id or session_id not in _SERVER_TOKEN_STORE:
        return None, "Not connected to Spotify."
    tok = _SERVER_TOKEN_STORE[session_id]
    if time.time() < float(tok.get("expires_at", 0)) and tok.get("access_token"):
        return tok["access_token"], None
    new_tok, err = refresh_access_token(tok.get("refresh_token"))
    if err or not new_tok:
        _SERVER_TOKEN_STORE.pop(session_id, None)
        return None, err or "Spotify session expired. Please reconnect."
    _SERVER_TOKEN_STORE[session_id] = new_tok
    return new_tok["access_token"], None


def is_session_connected(session_id):
    token, _ = get_valid_access_token(session_id)
    return bool(token)


def _norm_text(s):
    decomposed = unicodedata.normalize("NFKD", str(s or ""))
    ascii_str = decomposed.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9\s]", "", ascii_str.lower()).strip()


def _is_valid_track_match(item, target_title, target_artist):
    """Validates candidate Spotify track against expected title & artist while avoiding karaoke/tributes."""
    item_name = _norm_text(item.get("name", ""))
    req_title = _norm_text(target_title)
    if not item_name or not req_title:
        return False

    # Reject karaoke/tribute/instrumental knockoffs unless requested
    for bad in ("karaoke", "tribute", "cover version", "ringtone"):
        if bad in item_name and bad not in req_title:
            return False

    title_ok = (req_title in item_name) or (item_name in req_title)
    if not title_ok:
        req_words = set(req_title.split())
        item_words = set(item_name.split())
        if not req_words or (len(req_words & item_words) / len(req_words)) < 0.6:
            return False

    primary_artist = _norm_text(str(target_artist).split(",")[0])
    cand_artists = [_norm_text(a.get("name", "")) for a in item.get("artists", [])]
    if primary_artist and not any(primary_artist in ca or ca in primary_artist for ca in cand_artists if ca):
        return False
    return True


def _search_spotify_track_uncached(access_token, title, artist):
    """Searches Spotify /v1/search and validates the best matching track URI."""
    headers = {"Authorization": f"Bearer {access_token}"}
    clean_artist = str(artist).split(",")[0].strip()
    queries = [
        f'track:"{title}" artist:"{clean_artist}"',
        f"{title} {clean_artist}",
    ]
    for q in queries:
        try:
            resp = _search_session().get(
                f"{SPOTIFY_API_BASE}/search",
                headers=headers,
                params={"q": q, "type": "track", "limit": 5},
                timeout=8,
            )
            if resp.status_code == 429:
                retry_after = resp.headers.get("Retry-After", "a few seconds")
                return None, f"Spotify rate limit reached. Try again in {retry_after}."
            if resp.status_code == 401:
                return None, "Spotify authorization expired. Please reconnect."
            if resp.status_code == 403:
                return None, "Spotify access restricted (verify Development Mode user allowlist)."
            if resp.status_code != 200:
                continue
            items = resp.json().get("tracks", {}).get("items", [])
            for item in items:
                if _is_valid_track_match(item, title, artist):
                    return item.get("uri"), None
        except requests.RequestException:
            return None, "Network error while searching Spotify tracks."
    return None, None



def search_spotify_track(access_token, title, artist):
    import hashlib

    token_key = hashlib.sha256(access_token.encode()).hexdigest()
    key = (token_key, str(title), str(artist))

    with _cache_lock:
        cached = _track_cache.get(key)
        if cached and time.monotonic() - cached[1] < _CACHE_TTL:
            _track_cache.move_to_end(key)
            return cached[0], None

    uri, err = _search_spotify_track_uncached(
        access_token, title, artist
    )

    if uri and not err:
        with _cache_lock:
            _track_cache[key] = (uri, time.monotonic())
            _track_cache.move_to_end(key)
            while len(_track_cache) > 3000:
                _track_cache.popitem(last=False)

    return uri, err


def _extract_error_detail(resp):
    try:
        err_obj = resp.json().get("error", {})
        if isinstance(err_obj, dict) and err_obj.get("message"):
            return str(err_obj["message"])
    except Exception:
        pass
    return f"HTTP {resp.status_code}"


def create_and_populate_playlist(access_token, playlist_dict, existing_playlist_id=None, existing_playlist_url=None):
    """
    Matches tracks in energy-progression order, creates a private Spotify playlist
    via POST /v1/me/playlists (or reuses existing_playlist_id on retry), inserts items
    via POST /v1/playlists/{id}/items, and reads back GET /v1/playlists/{id}/items
    to verify tracks were actually added.
    """
    if not access_token:
        return {"ok": False, "error": "Not authorized with Spotify."}
    if not isinstance(playlist_dict, dict) or not playlist_dict.get("tracks"):
        return {"ok": False, "error": "No playlist tracks available to save."}

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }

    total_count = len(playlist_dict["tracks"])
    matched_uris = []
    seen_uris = set()
    unmatched = []

    tracks = playlist_dict["tracks"]
    search_started = time.monotonic()

    def resolve_track(tr):
        return search_spotify_track(
            access_token,
            tr.get("title", ""),
            tr.get("artist", "")
        )

    def resolve_batches():
        for offset in range(0, len(tracks), 4):
            batch = tracks[offset:offset + 4]
            results = list(_search_workers.map(resolve_track, batch))
            for tr, result in zip(batch, results):
                yield tr, result
            if any(err for _, err in results):
                return

    for tr, (uri, err) in resolve_batches():
        title = tr.get("title", "")
        artist = tr.get("artist", "")
        if err:
            return {
                "ok": False,
                "error": err,
                "generated_count": total_count,
                "matched_count": len(matched_uris),
                "unmatched": unmatched,
                "inserted_count": 0,
                "playlist_id": existing_playlist_id,
                "playlist_url": existing_playlist_url,
            }
        if uri and uri not in seen_uris:
            seen_uris.add(uri)
            matched_uris.append(uri)
        elif not uri:
            unmatched.append(f"{title} — {artist}")

    print(f"[Spotify] Track matching completed in {time.monotonic() - search_started:.2f}s", flush=True)

    if not matched_uris:
        return {
            "ok": False,
            "error": "Could not match any tracks on Spotify.",
            "generated_count": total_count,
            "matched_count": 0,
            "unmatched": unmatched,
            "inserted_count": 0,
            "playlist_id": existing_playlist_id,
            "playlist_url": existing_playlist_url,
        }

    playlist_id = existing_playlist_id
    playlist_url = existing_playlist_url or ""
    is_public = None

    try:
        if not playlist_id:
            create_resp = requests.post(
                f"{SPOTIFY_API_BASE}/me/playlists",
                headers=headers,
                json={
                    "name": playlist_dict.get("title", "AfterDark Mix")[:100],
                    "description": f"{playlist_dict.get('description', '')} {playlist_dict.get('disclaimer', '')}".strip()[:300],
                    "public": False,
                    "collaborative": False,
                },
                timeout=10,
            )
            if create_resp.status_code == 401:
                return {"ok": False, "error": "Spotify authorization expired. Please reconnect.", "generated_count": total_count, "matched_count": len(matched_uris), "unmatched": unmatched, "inserted_count": 0}
            if create_resp.status_code == 403:
                return {"ok": False, "error": f"Spotify rejected playlist creation ({_extract_error_detail(create_resp)}).", "generated_count": total_count, "matched_count": len(matched_uris), "unmatched": unmatched, "inserted_count": 0}
            if create_resp.status_code == 429:
                return {"ok": False, "error": "Spotify rate limit reached while creating playlist.", "generated_count": total_count, "matched_count": len(matched_uris), "unmatched": unmatched, "inserted_count": 0}
            if create_resp.status_code not in (200, 201):
                return {"ok": False, "error": f"Failed to create Spotify playlist ({_extract_error_detail(create_resp)}).", "generated_count": total_count, "matched_count": len(matched_uris), "unmatched": unmatched, "inserted_count": 0}

            pl_data = create_resp.json()
            playlist_id = pl_data.get("id")
            playlist_url = pl_data.get("external_urls", {}).get("spotify", "")
            is_public = pl_data.get("public")

            # Enforce private visibility if Spotify defaulted the created playlist to public
            if is_public is True and playlist_id:
                requests.put(
                    f"{SPOTIFY_API_BASE}/playlists/{playlist_id}",
                    headers=headers,
                    json={"public": False},
                    timeout=8,
                )

        def _read_playlist_items(pl_id):
            vr = requests.get(
                f"{SPOTIFY_API_BASE}/playlists/{pl_id}/items",
                headers={"Authorization": f"Bearer {access_token}"},
                params={"limit": 100},
                timeout=8,
            )
            if vr.status_code != 200:
                return None, []
            vj = vr.json()
            v_items = vj.get("items") if isinstance(vj.get("items"), list) else []
            v_uris = []
            for it in v_items:
                tr_obj = (it.get("track") or it.get("item")) if isinstance(it, dict) else None
                if isinstance(tr_obj, dict) and tr_obj.get("uri"):
                    v_uris.append(tr_obj["uri"])
            cnt = int(vj["total"]) if "total" in vj else len(v_items)
            return cnt, v_uris

        # When retrying with an existing playlist, avoid re-inserting tracks already present
        uris_to_insert = list(matched_uris)
        if existing_playlist_id and playlist_id == existing_playlist_id:
            pre_cnt, pre_uris = _read_playlist_items(playlist_id)
            if pre_uris:
                pre_set = set(pre_uris)
                uris_to_insert = [u for u in matched_uris if u not in pre_set]
            elif pre_cnt and pre_cnt > 0:
                uris_to_insert = []

        # Insert tracks in energy-progression order using the February 2026 /items endpoint
        for i in range(0, len(uris_to_insert), 100):
            batch = uris_to_insert[i : i + 100]
            add_resp = requests.post(
                f"{SPOTIFY_API_BASE}/playlists/{playlist_id}/items",
                headers=headers,
                json={"uris": batch},
                timeout=10,
            )
            if add_resp.status_code == 401:
                return {"ok": False, "error": "Spotify authorization expired while adding tracks. Please reconnect.", "playlist_id": playlist_id, "playlist_url": playlist_url, "generated_count": total_count, "matched_count": len(matched_uris), "unmatched": unmatched, "inserted_count": 0}
            if add_resp.status_code == 403:
                return {"ok": False, "error": f"Spotify rejected adding tracks ({_extract_error_detail(add_resp)}).", "playlist_id": playlist_id, "playlist_url": playlist_url, "generated_count": total_count, "matched_count": len(matched_uris), "unmatched": unmatched, "inserted_count": 0}
            if add_resp.status_code == 429:
                return {"ok": False, "error": "Spotify rate limit reached while adding tracks. Please retry.", "playlist_id": playlist_id, "playlist_url": playlist_url, "generated_count": total_count, "matched_count": len(matched_uris), "unmatched": unmatched, "inserted_count": 0}
            if add_resp.status_code not in (200, 201):
                return {"ok": False, "error": f"Playlist created, but failed adding tracks ({_extract_error_detail(add_resp)}).", "playlist_id": playlist_id, "playlist_url": playlist_url, "generated_count": total_count, "matched_count": len(matched_uris), "unmatched": unmatched, "inserted_count": 0}

        # Verify inserted items via GET /v1/playlists/{playlist_id}/items
        # Bounded retry handles brief Spotify read-after-write eventual consistency without unconditional delays.
        inserted_count = 0
        for attempt, delay in enumerate((0.0, 0.35, 0.7)):
            if delay > 0:
                time.sleep(delay)
            cnt, _ = _read_playlist_items(playlist_id)
            if cnt is not None and cnt > 0:
                inserted_count = cnt
                break

        if inserted_count <= 0:
            return {
                "ok": False,
                "error": "Playlist was created, but 0 tracks were confirmed inside it. Please retry.",
                "playlist_id": playlist_id,
                "playlist_url": playlist_url,
                "generated_count": total_count,
                "matched_count": len(matched_uris),
                "unmatched": unmatched,
                "inserted_count": 0,
            }

        return {
            "ok": True,
            "playlist_id": playlist_id,
            "playlist_url": playlist_url,
            "generated_count": total_count,
            "matched_count": len(matched_uris),
            "inserted_count": inserted_count,
            "total_count": total_count,
            "unmatched": unmatched,
        }
    except requests.RequestException:
        return {
            "ok": False,
            "error": "Network error while saving playlist to Spotify.",
            "playlist_id": playlist_id,
            "playlist_url": playlist_url,
            "generated_count": total_count,
            "matched_count": len(matched_uris),
            "unmatched": unmatched,
            "inserted_count": 0,
        }
