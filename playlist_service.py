"""
AfterDark NYC — Advanced Personalized Playlist Engine (Phase 7C)
Generates 20-25 track pregame playlists using 17 granular venue musical profiles,
600+ distinct real tracks, 75-85% profile-specific + 15-25% discovery blend,
energy progression, and session-level track repetition penalties.
"""

import random
from music_library import _RAW_POOLS


ENERGY_PHASES = {
    1: "Getting Ready",
    2: "Building Energy",
    3: "Peak Pregame",
    4: "Ready to Head Out",
}

# Build normalized pools & global library count
MUSIC_POOLS = {}
_ALL_TRACK_KEYS = set()
for _pool_name, _rows in _RAW_POOLS.items():
    MUSIC_POOLS[_pool_name] = []
    for _title, _artist, _genre, _subgenre, _energy, _atmos in _rows:
        MUSIC_POOLS[_pool_name].append({
            "title": _title,
            "artist": _artist,
            "genre": _genre,
            "subgenre": _subgenre,
            "energy": _energy,
            "atmospheres": _atmos,
        })
        _ALL_TRACK_KEYS.add((_title, _artist))

LIBRARY_SIZE = len(_ALL_TRACK_KEYS)

GRANULAR_PROFILES = {
    "underground_nightclub": {
        "label": "Underground Club Warm-Up",
        "primary_pools": ["underground_techno_house"],
        "discovery_pools": ["upscale_chill_electronic", "house_tech_house"],
        "genre_label": "Techno • Melodic • Underground",
    },
    "mainstream_nightclub": {
        "label": "Mainstream Club Energy",
        "primary_pools": ["mainstream_edm_club", "hip_hop_trap_club"],
        "discovery_pools": ["house_tech_house", "rnb_slow_jams"],
        "genre_label": "Dance-Pop • EDM • Club Hip-Hop",
    },
    "house_techno_club": {
        "label": "House & Tech House Floor",
        "primary_pools": ["house_tech_house", "underground_techno_house"],
        "discovery_pools": ["upscale_chill_electronic"],
        "genre_label": "House • Tech House • Afro House",
    },
    "dive_bar": {
        "label": "Late-Night Dive Bar",
        "primary_pools": ["classic_rock_punk"],
        "discovery_pools": ["indie_alt", "sports_bar_anthems"],
        "genre_label": "Garage Rock • Punk • Classic Rock",
    },
    "irish_pub": {
        "label": "Irish Pub Session",
        "primary_pools": ["irish_celtic_folk"],
        "discovery_pools": ["classic_rock_punk", "craft_brewery_americana"],
        "genre_label": "Irish Folk • Celtic Punk • Pub Rock",
    },
    "sports_bar": {
        "label": "Game-Night Sports Bar",
        "primary_pools": ["sports_bar_anthems"],
        "discovery_pools": ["classic_rock_punk", "hip_hop_trap_club"],
        "genre_label": "Stadium Rock • Throwbacks • Hip-Hop",
    },
    "craft_brewery": {
        "label": "Craft Taproom Sessions",
        "primary_pools": ["craft_brewery_americana"],
        "discovery_pools": ["wine_bar_acoustic", "indie_alt"],
        "genre_label": "Americana • Indie Folk • Jam",
    },
    "neighborhood_bar": {
        "label": "Neighborhood Bar Hang",
        "primary_pools": ["indie_alt", "classic_rock_punk"],
        "discovery_pools": ["neosoul_lounge", "craft_brewery_americana"],
        "genre_label": "Indie • Classic Rock • Soul",
    },
    "speakeasy": {
        "label": "Speakeasy Velvet Hour",
        "primary_pools": ["speakeasy_vintage"],
        "discovery_pools": ["jazz_blues", "neosoul_lounge"],
        "genre_label": "Vintage Jazz • Bossa • Noir Lounge",
    },
    "upscale_cocktail_lounge": {
        "label": "Upscale Cocktail Lounge",
        "primary_pools": ["upscale_chill_electronic", "neosoul_lounge"],
        "discovery_pools": ["rnb_slow_jams", "jazz_blues"],
        "genre_label": "Deep House • Neo-Soul • Downtempo",
    },
    "wine_bar": {
        "label": "Candlelit Wine Bar",
        "primary_pools": ["wine_bar_acoustic"],
        "discovery_pools": ["jazz_blues", "speakeasy_vintage"],
        "genre_label": "Acoustic Folk • Soft Jazz • Indie",
    },
    "rooftop_lounge": {
        "label": "Skyline Rooftop Sunset",
        "primary_pools": ["rooftop_sunset"],
        "discovery_pools": ["upscale_chill_electronic", "house_tech_house"],
        "genre_label": "Tropical House • Nu-Disco • Skyline Pop",
    },
    "jazz_venue": {
        "label": "NYC Jazz Room",
        "primary_pools": ["jazz_blues"],
        "discovery_pools": ["neosoul_lounge", "speakeasy_vintage"],
        "genre_label": "Modal Jazz • Hard Bop • Soul-Jazz",
    },
    "indie_live_music": {
        "label": "Indie Live Stage",
        "primary_pools": ["indie_alt"],
        "discovery_pools": ["classic_rock_punk", "wine_bar_acoustic"],
        "genre_label": "NYC Indie • Alt-Rock • Synth-Pop",
    },
    "rock_venue": {
        "label": "Live Rock & Punk Stage",
        "primary_pools": ["classic_rock_punk", "indie_alt"],
        "discovery_pools": ["irish_celtic_folk"],
        "genre_label": "Alt-Rock • Punk • Garage",
    },
    "karaoke_bar": {
        "label": "Karaoke Singalong Warm-Up",
        "primary_pools": ["karaoke_singalongs"],
        "discovery_pools": ["mainstream_edm_club", "rnb_slow_jams"],
        "genre_label": "Pop Icons • Duets • Singalongs",
    },
    "entertainment_arcade": {
        "label": "Arcade & Neon Retro",
        "primary_pools": ["arcade_synth_retro"],
        "discovery_pools": ["indie_alt", "mainstream_edm_club"],
        "genre_label": "80s Synth • Synthwave • French Electro",
    },
}

# Session-level track history: session_id -> dict[(title, artist), count]
_SESSION_TRACK_HISTORY = {}


def reset_session_history(session_id="default"):
    _SESSION_TRACK_HISTORY.pop(session_id, None)


def resolve_music_profile(venue_row, primary_vibe="dance_party", optional_prefs=None):
    """
    Resolves granular musical profile using priority:
    1. Verified venue music metadata
    2. Explicit user music preferences
    3. Venue subtype from name, description, sub_category, amenity, cuisine
    4. Atmosphere tags & primary user vibe
    Never infers music from demographic or LGBTQ+ labels.
    """
    opt_set = set(optional_prefs or [])
    category = str(venue_row.get("primary_category", "")).strip()
    text_blob = " ".join([
        str(venue_row.get("name", "")),
        str(venue_row.get("description", "")),
        str(venue_row.get("sub_category", "")),
        str(venue_row.get("amenity", "")),
        str(venue_row.get("cuisine", "")),
        str(venue_row.get("vibe_tags", "")),
    ]).lower()

    verified_house = str(venue_row.get("house_music", "")).lower() == "yes"
    verified_dj = str(venue_row.get("live_dj", "")).lower() == "yes"
    user_house = "house_music" in opt_set
    user_dj = "live_dj" in opt_set

    # 1 & 2. Verified house music or explicit user house preference
    if verified_house or user_house:
        if any(k in text_blob for k in ("underground", "warehouse", "techno", "basement", "subterranean", "industrial")):
            return "underground_nightclub"
        return "house_techno_club"

    # 3. Granular venue subtype from metadata
    if any(k in text_blob for k in ("karaoke", "singalong", "sing-along")):
        return "karaoke_bar"
    if any(k in text_blob for k in ("arcade", "pinball", "billiard", "pool hall", "bowling", "ping pong")):
        return "entertainment_arcade"
    if any(k in text_blob for k in ("jazz", "blues", "blue note", "smalls", "village vanguard")):
        return "jazz_venue"
    if any(k in text_blob for k in ("speakeasy", "hidden bar", "prohibition", "parlor")):
        return "speakeasy"
    if any(k in text_blob for k in ("wine bar", "vin", "enoteca", "vino", "natural wine", "sommelier")):
        return "wine_bar"
    if any(k in text_blob for k in ("brewery", "taproom", "brewing", "beer hall", "beer garden", "cidery", "distillery")):
        return "craft_brewery"
    if any(k in text_blob for k in ("irish", "dublin", "celtic", "shamrock", "paddy", "mcsorley", "o'connor", "murphy")):
        return "irish_pub"
    if any(k in text_blob for k in ("sports bar", "sports pub", "watch party", "nfl", "nba")):
        return "sports_bar"
    if any(k in text_blob for k in ("dive bar", "dive", "jukebox", "punk")):
        return "dive_bar"
    if category == "Rooftop Bar" or "rooftop" in text_blob:
        return "rooftop_lounge"

    if category == "Nightclub / Dance Club":
        if any(k in text_blob for k in ("underground", "warehouse", "techno", "subterranean", "experimental")):
            return "underground_nightclub"
        if verified_dj or user_dj:
            return "house_techno_club"
        return "mainstream_nightclub"

    if category == "Live Music Venue":
        if any(k in text_blob for k in ("punk", "metal", "hardcore", "rock")):
            return "rock_venue"
        return "indie_live_music"

    if category == "Cocktail Bar / Lounge":
        if "upscale" in text_blob or "dressy" in text_blob or "hotel" in text_blob or primary_vibe == "dress_up":
            return "upscale_cocktail_lounge"
        return "upscale_cocktail_lounge"

    if category == "Entertainment / Activity":
        return "entertainment_arcade"

    # 4. Atmosphere & primary user vibe fallbacks for Casual Bar / Pub
    if verified_dj or user_dj or primary_vibe == "dance_party":
        return "mainstream_nightclub"
    if primary_vibe == "chill_cocktails":
        return "upscale_cocktail_lounge"
    if primary_vibe == "live_music":
        return "indie_live_music"
    return "neighborhood_bar"


def _pick_tracks_for_bucket(candidates, count, rng, session_hist, artist_counts, used_keys):
    """Picks tracks prioritizing unused session tracks, capping artist repetition."""
    # Sort into (never_seen_in_session, seen_count, random_tiebreak)
    scored = []
    for t in candidates:
        key = (t["title"], t["artist"])
        if key in used_keys:
            continue
        hist_penalty = session_hist.get(key, 0)
        scored.append((hist_penalty, rng.random(), t))
    scored.sort(key=lambda x: (x[0], x[1]))

    picked = []
    for _, _, t in scored:
        if len(picked) >= count:
            break
        key = (t["title"], t["artist"])
        main_artist = t["artist"].split(",")[0].strip()
        if key in used_keys or artist_counts.get(main_artist, 0) >= 2:
            continue
        used_keys.add(key)
        artist_counts[main_artist] = artist_counts.get(main_artist, 0) + 1
        picked.append(t)
    return picked


def generate_playlist(
    venue_row,
    primary_vibe="dance_party",
    optional_prefs=None,
    seed=0,
    target_count=22,
    session_id="default",
    record_history=True,
):
    """
    Generates a 20-25 track personalized playlist with 75-85% profile-specific tracks
    and 15-25% discovery tracks, deliberate energy progression, and session repetition penalties.
    """
    rng = random.Random(int(seed or 0))
    profile_id = resolve_music_profile(venue_row, primary_vibe=primary_vibe, optional_prefs=optional_prefs)
    profile = GRANULAR_PROFILES[profile_id]

    session_hist = _SESSION_TRACK_HISTORY.setdefault(session_id, {})

    primary_candidates = []
    seen_p = set()
    for p_name in profile["primary_pools"]:
        for t in MUSIC_POOLS.get(p_name, []):
            k = (t["title"], t["artist"])
            if k not in seen_p:
                seen_p.add(k)
                primary_candidates.append(t)

    discovery_candidates = []
    seen_d = set()
    for d_name in profile["discovery_pools"]:
        for t in MUSIC_POOLS.get(d_name, []):
            k = (t["title"], t["artist"])
            if k not in seen_p and k not in seen_d:
                seen_d.add(k)
                discovery_candidates.append(t)

    # 80% profile-specific (~18 tracks), 20% discovery (~4 tracks) for target_count=22
    primary_target = max(16, int(round(target_count * 0.80)))
    discovery_target = max(3, target_count - primary_target)

    artist_counts = {}
    used_keys = set()
    chosen_raw = []

    # Balanced energy progression (phases 1, 2, 3, 4) from primary pools
    phase_quotas = {1: 4, 2: 5, 3: 5, 4: 4}
    for phase in (1, 2, 3, 4):
        need = phase_quotas[phase]
        phase_pool = [t for t in primary_candidates if t["energy"] == phase]
        got = _pick_tracks_for_bucket(phase_pool, need, rng, session_hist, artist_counts, used_keys)
        chosen_raw.extend(got)

    # Top up primary if any phase was short
    if len(chosen_raw) < primary_target:
        chosen_raw.extend(
            _pick_tracks_for_bucket(
                primary_candidates, primary_target - len(chosen_raw), rng, session_hist, artist_counts, used_keys
            )
        )

    # Add ~20% compatible discovery tracks
    chosen_raw.extend(
        _pick_tracks_for_bucket(
            discovery_candidates, discovery_target, rng, session_hist, artist_counts, used_keys
        )
    )

    # Ensure at least 20 tracks if constrained
    if len(chosen_raw) < 20:
        chosen_raw.extend(
            _pick_tracks_for_bucket(
                primary_candidates + discovery_candidates,
                20 - len(chosen_raw),
                rng,
                session_hist,
                artist_counts,
                used_keys,
            )
        )

    chosen_raw.sort(key=lambda x: x["energy"])

    tracks = []
    for t in chosen_raw:
        key = (t["title"], t["artist"])
        if record_history:
            session_hist[key] = session_hist.get(key, 0) + 1
        tracks.append({
            "title": t["title"],
            "artist": t["artist"],
            "genre": t["genre"],
            "subgenre": t.get("subgenre", t["genre"]),
            "energy": t["energy"],
            "phase_label": ENERGY_PHASES[t["energy"]],
        })

    venue_name = str(venue_row.get("name", "Tonight's Spot")).strip()
    return {
        "profile_id": profile_id,
        "title": f"AfterDark Mix: {profile['label']}",
        "description": f"A {len(tracks)}-track {profile['label'].lower()} arc built for {venue_name}.",
        "genre_summary": profile["genre_label"],
        "disclaimer": f"Inspired by {venue_name} — not an official venue playlist.",
        "tracks": tracks,
        "seed": int(seed or 0),
        "spotify_ready": True,
    }
