from typing import Any, Dict, List, Optional, Tuple
from supabase import Client
import auth_service


def _get_authed_client(session_data: Optional[Dict[str, Any]]) -> Tuple[Optional[Client], Optional[str], str]:
    """
    Create a fresh Supabase client and verify the user's identity server-side.
    Never trusts client-supplied user_id.
    """
    if not isinstance(session_data, dict):
        return None, None, "Please sign in to save venues."
    access_token = session_data.get("access_token")
    refresh_token = session_data.get("refresh_token")
    if not access_token or not refresh_token:
        return None, None, "Please sign in to save venues."

    try:
        client = auth_service._new_client()
        user_res = client.auth.get_user(access_token)
        user = getattr(user_res, "user", None)
        if user and getattr(user, "id", None):
            client.postgrest.auth(access_token)
            return client, str(user.id), ""
    except Exception:
        pass

    # Fallback: refresh expired access_token once using refresh_token
    try:
        client = auth_service._new_client()
        refreshed = client.auth.refresh_session(refresh_token)
        new_sess = getattr(refreshed, "session", None)
        new_user = getattr(refreshed, "user", None)
        if new_sess and new_user and getattr(new_user, "id", None):
            client.postgrest.auth(new_sess.access_token)
            return client, str(new_user.id), ""
    except Exception:
        pass

    return None, None, "Your session expired. Please sign in again."


def fetch_user_favorites(session_data: Optional[Dict[str, Any]]) -> Tuple[bool, List[str], str]:
    client, user_id, err = _get_authed_client(session_data)
    if not client or not user_id:
        return False, [], err

    try:
        resp = (
            client.table("favorites")
            .select("venue_id, created_at")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .execute()
        )
        rows = resp.data if isinstance(resp.data, list) else []
        ids = [str(r["venue_id"]) for r in rows if r.get("venue_id") is not None]
        return True, ids, ""
    except Exception:
        return False, [], "Could not load your favorites right now."


def toggle_favorite(session_data: Optional[Dict[str, Any]], venue_id: str, current_favs: Optional[List[str]] = None) -> Tuple[bool, bool, List[str], str]:
    vid = str(venue_id or "").strip()
    if not vid:
        return False, False, list(current_favs or []), "Invalid venue."

    client, user_id, err = _get_authed_client(session_data)
    if not client or not user_id:
        return False, False, list(current_favs or []), err

    fav_list = [str(x) for x in (current_favs or [])]
    already_saved = vid in fav_list

    try:
        if already_saved:
            client.table("favorites").delete().eq("user_id", user_id).eq("venue_id", vid).execute()
            updated_ids = [x for x in fav_list if x != vid]
            return True, False, updated_ids, "Removed from Favorites."
        else:
            client.table("favorites").upsert(
                {"user_id": user_id, "venue_id": vid},
                on_conflict="user_id,venue_id",
            ).execute()
            updated_ids = [vid] + [x for x in fav_list if x != vid]
            return True, True, updated_ids, "Saved to Favorites."
    except Exception:
        return False, already_saved, fav_list, "Could not update Favorites. Please try again."
