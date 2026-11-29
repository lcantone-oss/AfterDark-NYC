import os
import re
from typing import Any, Dict, Optional, Tuple

from dotenv import load_dotenv
from supabase import Client, create_client
import dash
from dash import Input, Output, State, ctx, html, dcc, no_update

load_dotenv()

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _get_supabase_config() -> Tuple[str, str]:
    url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip()
    return url, key


def _new_client() -> Client:
    """Create a fresh, isolated Supabase client per request (never shared globally)."""
    url, key = _get_supabase_config()
    if not url or not key:
        raise RuntimeError("Supabase authentication is not configured.")
    return create_client(url, key)


def _friendly_auth_error(err: Exception) -> str:
    msg = str(err or "").strip()
    low = msg.lower()
    if "invalid login credentials" in low:
        return "Incorrect email or password. Please try again."
    if "email not confirmed" in low:
        return "Please confirm your email address before signing in. Check your inbox for the confirmation link."
    if "user already registered" in low or "already been registered" in low:
        return "An account with this email already exists. Try signing in instead."
    if "password should be at least" in low:
        return "Password must be at least 8 characters long."
    if "rate limit" in low or "too many requests" in low:
        return "Too many attempts. Please wait a moment and try again."
    if "not configured" in low:
        return "Authentication service is currently unavailable."
    return "Authentication failed. Please check your details and try again."


def _extract_user_info(user_obj: Any, client: Optional[Client] = None) -> Dict[str, str]:
    if not user_obj:
        return {}
    uid = str(getattr(user_obj, "id", "") or "")
    email = str(getattr(user_obj, "email", "") or "")
    meta = getattr(user_obj, "user_metadata", None) or {}
    display_name = str(meta.get("display_name") or meta.get("full_name") or "").strip()

    # Optionally enrich display_name from profiles table under user's own RLS session
    if not display_name and client is not None and uid:
        try:
            resp = client.table("profiles").select("display_name").eq("id", uid).limit(1).execute()
            if resp.data and isinstance(resp.data, list) and resp.data[0].get("display_name"):
                display_name = str(resp.data[0]["display_name"]).strip()
        except Exception:
            pass

    if not display_name and email:
        display_name = email.split("@")[0]

    return {
        "id": uid,
        "email": email,
        "display_name": display_name,
    }


def sign_in(email: str, password: str) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    email_clean = (email or "").strip()
    if not email_clean or not _EMAIL_RE.match(email_clean):
        return False, None, "Please enter a valid email address."
    if not password:
        return False, None, "Please enter your password."

    try:
        client = _new_client()
        res = client.auth.sign_in_with_password({"email": email_clean, "password": password})
        session = getattr(res, "session", None)
        user = getattr(res, "user", None)
        if not session or not user:
            return False, None, "Unable to sign in. Please verify your credentials."

        user_info = _extract_user_info(user, client=client)
        session_payload = {
            "access_token": session.access_token,
            "refresh_token": session.refresh_token,
            "user": user_info,
        }
        return True, session_payload, f"Welcome back, {user_info.get('display_name', 'Night Owl')}!"
    except Exception as exc:
        return False, None, _friendly_auth_error(exc)


def sign_up(display_name: str, email: str, password: str, confirm_password: str) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    name_clean = (display_name or "").strip()
    email_clean = (email or "").strip()

    if len(name_clean) < 2:
        return False, None, "Please enter a display name (at least 2 characters)."
    if not email_clean or not _EMAIL_RE.match(email_clean):
        return False, None, "Please enter a valid email address."
    if not password or len(password) < 8:
        return False, None, "Password must be at least 8 characters long."
    if password != confirm_password:
        return False, None, "Passwords do not match."

    try:
        client = _new_client()
        res = client.auth.sign_up({
            "email": email_clean,
            "password": password,
            "options": {"data": {"display_name": name_clean}},
        })
        session = getattr(res, "session", None)
        user = getattr(res, "user", None)

        if session and user:
            user_info = _extract_user_info(user, client=client)
            session_payload = {
                "access_token": session.access_token,
                "refresh_token": session.refresh_token,
                "user": user_info,
            }
            return True, session_payload, "Account created! You are now signed in."

        if user:
            return True, None, "Account created! Check your email to confirm your account before signing in."

        return False, None, "Could not complete registration. Please try again."
    except Exception as exc:
        return False, None, _friendly_auth_error(exc)


def sign_out(session_data: Optional[Dict[str, Any]]) -> None:
    try:
        client = _new_client()
        if isinstance(session_data, dict) and session_data.get("access_token") and session_data.get("refresh_token"):
            client.auth.set_session(session_data["access_token"], session_data["refresh_token"])
        client.auth.sign_out()
    except Exception:
        pass


def validate_or_refresh_session(session_data: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not isinstance(session_data, dict):
        return None
    access_token = session_data.get("access_token")
    refresh_token = session_data.get("refresh_token")
    if not access_token or not refresh_token:
        return None

    try:
        client = _new_client()
        user_res = client.auth.get_user(access_token)
        user = getattr(user_res, "user", None)
        if user:
            return {
                "access_token": access_token,
                "refresh_token": refresh_token,
                "user": _extract_user_info(user, client=client),
            }
    except Exception:
        pass

    try:
        client = _new_client()
        refreshed = client.auth.refresh_session(refresh_token)
        new_session = getattr(refreshed, "session", None)
        new_user = getattr(refreshed, "user", None)
        if new_session and new_user:
            return {
                "access_token": new_session.access_token,
                "refresh_token": new_session.refresh_token,
                "user": _extract_user_info(new_user, client=client),
            }
    except Exception:
        pass

    return None


def _render_favorites_section(fav_ids, df_recs=None, venue_image_service=None):
    if fav_ids is None:
        return html.Div(
            className="auth-favorites-section",
            children=[
                html.Div("MY FAVORITES", className="auth-eyebrow"),
                html.H3("Saved Venues", className="auth-fav-heading"),
                html.Div(
                    className="auth-fav-loading",
                    children=[
                        html.Span(className="auth-fav-spinner", **{"aria-hidden": "true"}),
                        html.Span("Loading your favorites...", className="auth-fav-loading-text"),
                    ],
                ),
            ],
        )

    ids = [str(v) for v in fav_ids if v is not None]
    if not ids or df_recs is None or df_recs.empty:
        return html.Div(
            className="auth-favorites-section",
            children=[
                html.Div("MY FAVORITES", className="auth-eyebrow"),
                html.H3("Saved Venues", className="auth-fav-heading"),
                html.Div(
                    className="auth-fav-empty",
                    children=[
                        html.Span(className="fav-heart-icon fav-heart-empty"),
                        html.P("No saved venues yet. Tap the heart on any venue to build your NYC shortlist.", className="auth-fav-empty-text"),
                    ],
                ),
            ],
        )

    cards = []
    for vid in ids:
        match = df_recs[df_recs["id"].astype(str) == vid]
        if match.empty:
            continue
        row = match.iloc[0]
        name = str(row.get("name", "Unnamed Venue"))
        cat = str(row.get("primary_category", "Nightlife"))
        nbh = str(row.get("neighborhood", "NYC"))
        bor = str(row.get("borough", ""))
        loc_str = f"{nbh}, {bor}" if bor else nbh

        img_url = None
        if venue_image_service is not None:
            try:
                info = venue_image_service.resolve_venue_image(row)
                img_url = info.get("url")
            except Exception:
                img_url = None

        thumb = (
            html.Img(src=img_url, alt=name, className="auth-fav-thumb")
            if img_url
            else html.Div(className="auth-fav-thumb auth-fav-thumb-placeholder")
        )

        cards.append(
            html.Div(
                className="auth-fav-card",
                children=[
                    thumb,
                    html.Div(
                        className="auth-fav-info",
                        children=[
                            html.Div(cat, className="auth-fav-cat"),
                            html.Div(name, className="auth-fav-name"),
                            html.Div(loc_str, className="auth-fav-loc"),
                        ],
                    ),
                    html.Div(
                        className="auth-fav-actions",
                        children=[
                            html.Button(
                                "Customize Night",
                                id={"type": "btn-make-my-night", "index": f"fav:{vid}"},
                                type="button",
                                className="auth-fav-open-btn",
                            ),
                            html.Button(
                                html.Span(className="fav-heart-icon"),
                                id={"type": "btn-fav-venue", "index": f"acc:{vid}"},
                                type="button",
                                className="btn-fav-heart is-saved",
                                title="Remove from Favorites",
                                **{"data-fav-vid": vid},
                            ),
                        ],
                    ),
                ],
            )
        )

    return html.Div(
        className="auth-favorites-section",
        children=[
            html.Div("MY FAVORITES", className="auth-eyebrow"),
            html.H3(f"Saved Venues ({len(cards)})", className="auth-fav-heading"),
            html.Div(className="auth-fav-grid", children=cards),
        ],
    )


def _render_account_body(session_data: Optional[Dict[str, Any]], mode: str = "login", feedback: Optional[Tuple[str, str]] = None, draft: Optional[Dict[str, str]] = None, fav_ids=None, df_recs=None, venue_image_service=None):
    draft = draft if isinstance(draft, dict) else {}
    fb_kind, fb_text = feedback if feedback else ("", "")
    fb_el = html.Div(
        fb_text,
        className=f"auth-feedback auth-feedback-{fb_kind}" if fb_kind else "auth-feedback",
    ) if fb_text else html.Div(className="auth-feedback")

    user = session_data.get("user") if isinstance(session_data, dict) else None
    if user and user.get("email"):
        display_name = user.get("display_name") or user["email"].split("@")[0]
        return html.Div(
            className="auth-authed-stack",
            children=[
                html.Div(
                    className="auth-card auth-profile-card",
                    children=[
                        html.Div("AFTERDARK ACCOUNT", className="auth-eyebrow"),
                        html.H2(display_name, className="auth-title"),
                        html.P(user["email"], className="auth-subtitle"),
                        html.Div(
                            className="auth-status-pill",
                            children="Signed in · Session active",
                        ),
                        fb_el,
                        html.Button(
                            "Sign Out",
                            id="auth-logout-btn",
                            type="button",
                            className="auth-btn-secondary",
                        ),
                    ],
                ),
                _render_favorites_section(fav_ids, df_recs=df_recs, venue_image_service=venue_image_service),
            ],
        )

    is_register = mode == "register"
    return html.Div(
        className="auth-card",
        children=[
            html.Div("AFTERDARK ACCOUNT", className="auth-eyebrow"),
            html.H2("Create Your Account" if is_register else "Welcome Back", className="auth-title"),
            html.P(
                "Save your nightlife profile for upcoming personalized features."
                if is_register
                else "Sign in to access your AfterDark NYC account.",
                className="auth-subtitle",
            ),
            html.Div(
                className="auth-mode-tabs",
                children=[
                    html.Button(
                        "Sign In",
                        id="auth-tab-login",
                        type="button",
                        className="auth-mode-tab active" if not is_register else "auth-mode-tab",
                    ),
                    html.Button(
                        "Create Account",
                        id="auth-tab-register",
                        type="button",
                        className="auth-mode-tab active" if is_register else "auth-mode-tab",
                    ),
                ],
            ),
            *(
                [
                    html.Div(
                        className="auth-form",
                        children=[
                            html.Label("Display Name", className="auth-label", htmlFor="auth-reg-name"),
                            dcc.Input(id="auth-reg-name", type="text", value=draft.get("name", ""), placeholder="e.g. Alex", className="auth-input"),
                            html.Label("Email", className="auth-label", htmlFor="auth-reg-email"),
                            dcc.Input(id="auth-reg-email", type="email", value=draft.get("email", ""), placeholder="you@example.com", className="auth-input"),
                            html.Label("Password", className="auth-label", htmlFor="auth-reg-password"),
                            dcc.Input(id="auth-reg-password", type="password", placeholder="At least 8 characters", className="auth-input"),
                            html.Label("Confirm Password", className="auth-label", htmlFor="auth-reg-confirm"),
                            dcc.Input(id="auth-reg-confirm", type="password", placeholder="Re-enter password", className="auth-input"),
                            fb_el,
                            html.Button("Create Account", id="auth-register-submit", type="button", className="auth-btn-primary"),
                        ],
                    )
                ]
                if is_register
                else [
                    html.Div(
                        className="auth-form",
                        children=[
                            html.Label("Email", className="auth-label", htmlFor="auth-login-email"),
                            dcc.Input(id="auth-login-email", type="email", value=draft.get("login_email", ""), placeholder="you@example.com", className="auth-input"),
                            html.Label("Password", className="auth-label", htmlFor="auth-login-password"),
                            dcc.Input(id="auth-login-password", type="password", placeholder="Enter your password", className="auth-input"),
                            fb_el,
                            html.Button("Sign In", id="auth-login-submit", type="button", className="auth-btn-primary"),
                        ],
                    )
                ]
            ),
        ],
    )


def get_page_account():
    return html.Div(
        id="page-account-container",
        className="page-view-container auth-page",
        style={"display": "none"},
        children=[
            dcc.Store(id="auth-session-store", storage_type="local"),
            dcc.Store(id="auth-mode-store", data="login"),
            dcc.Store(id="auth-feedback-store", data=None),
            dcc.Store(id="auth-draft-store", data={}),
            dcc.Store(id="auth-url-clean-store", data=None),
            html.Div(
                id="auth-page-body",
                className="auth-page-wrap",
                children=_render_account_body(None, "login"),
            ),
        ],
    )


def register_auth_callbacks(app, df_recs=None, venue_image_service=None):
    app.clientside_callback(
        """
        function(href) {
            if (!href) return window.dash_clientside.no_update;
            const u = new URL(href);
            const hasAuthHash = /access_token=|refresh_token=|error_description=|type=signup|type=recovery/i.test(u.hash || "");
            const hasAuthQuery = u.searchParams.has("code") || u.searchParams.has("token_hash") || u.searchParams.has("access_token");
            if (hasAuthHash || hasAuthQuery) {
                u.searchParams.delete("code");
                u.searchParams.delete("token_hash");
                u.searchParams.delete("access_token");
                u.searchParams.delete("refresh_token");
                u.searchParams.delete("type");
                window.history.replaceState(null, "", u.pathname + (u.search || ""));
                return Date.now();
            }
            return window.dash_clientside.no_update;
        }
        """,
        Output("auth-url-clean-store", "data"),
        Input("app-url", "href"),
    )

    @app.callback(
        Output("auth-mode-store", "data"),
        Input("auth-tab-login", "n_clicks", allow_optional=True),
        Input("auth-tab-register", "n_clicks", allow_optional=True),
        prevent_initial_call=True,
    )
    def switch_auth_mode(login_clicks, reg_clicks):
        trig = ctx.triggered_id
        if trig == "auth-tab-register":
            return "register"
        if trig == "auth-tab-login":
            return "login"
        return no_update

    @app.callback(
        Output("auth-session-store", "data"),
        Output("auth-feedback-store", "data"),
        Output("auth-mode-store", "data", allow_duplicate=True),
        Output("auth-draft-store", "data"),
        Input("auth-login-submit", "n_clicks", allow_optional=True),
        Input("auth-register-submit", "n_clicks", allow_optional=True),
        Input("auth-logout-btn", "n_clicks", allow_optional=True),
        Input("dock-btn-account", "n_clicks", allow_optional=True),
        State("auth-login-email", "value", allow_optional=True),
        State("auth-login-password", "value", allow_optional=True),
        State("auth-reg-name", "value", allow_optional=True),
        State("auth-reg-email", "value", allow_optional=True),
        State("auth-reg-password", "value", allow_optional=True),
        State("auth-reg-confirm", "value", allow_optional=True),
        State("auth-session-store", "data"),
        prevent_initial_call=True,
    )
    def handle_auth_actions(
        login_clicks,
        reg_clicks,
        logout_clicks,
        account_clicks,
        login_email,
        login_pw,
        reg_name,
        reg_email,
        reg_pw,
        reg_confirm,
        current_session,
    ):
        trig = ctx.triggered_id

        if trig == "auth-logout-btn" and logout_clicks:
            sign_out(current_session)
            return None, ("info", "You have been signed out."), "login", {}

        if trig == "auth-login-submit" and login_clicks:
            ok, new_sess, msg = sign_in(login_email, login_pw)
            if ok:
                return new_sess, ("success", msg), no_update, {}
            return no_update, ("error", msg), no_update, {"login_email": login_email or ""}

        if trig == "auth-register-submit" and reg_clicks:
            ok, new_sess, msg = sign_up(reg_name, reg_email, reg_pw, reg_confirm)
            if ok and new_sess:
                return new_sess, ("success", msg), no_update, {}
            if ok:
                return no_update, ("success", msg), "login", {"login_email": reg_email or ""}
            return no_update, ("error", msg), no_update, {"name": reg_name or "", "email": reg_email or ""}

        if trig == "dock-btn-account":
            if account_clicks and current_session:
                validated = validate_or_refresh_session(current_session)
                if validated is None:
                    return None, ("info", "Your session expired. Please sign in again."), no_update, no_update
                return validated, no_update, no_update, no_update

        return no_update, no_update, no_update, no_update

    @app.callback(
        Output("auth-page-body", "children"),
        Input("auth-session-store", "data"),
        Input("auth-mode-store", "data"),
        Input("auth-feedback-store", "data"),
        Input("favorites-store", "data"),
        State("auth-draft-store", "data"),
    )
    def render_auth_page(session_data, mode, feedback, fav_ids, draft):
        fb = tuple(feedback) if isinstance(feedback, (list, tuple)) and len(feedback) == 2 else None
        return _render_account_body(
            session_data,
            mode or "login",
            fb,
            draft=draft,
            fav_ids=fav_ids,
            df_recs=df_recs,
            venue_image_service=venue_image_service,
        )
