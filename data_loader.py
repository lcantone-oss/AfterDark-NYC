"""
data_loader.py

Data access, filtering, ranking, and analytics engine for AfterDark NYC.
Separates data processing, scoring algorithms, and chart data formatting from app.py.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import venue_intelligence as vi

# Paths
BASE_DIR = Path(__file__).resolve().parent
CLEAN_DATA_PATH = BASE_DIR / 'data' / 'processed' / 'nyc_nightlife_clean.csv'
RECS_DATA_PATH = BASE_DIR / 'data' / 'processed' / 'nyc_nightlife_recommendations.csv'
ENRICHMENT_DATA_PATH = BASE_DIR / 'data' / 'enrichment' / 'phase4_3a_validated_music_crowd.csv'
HOURS_ENRICHMENT_PATH = BASE_DIR / 'data' / 'enrichment' / 'phase4_4a_open_late.csv'
LGBTQ_ENRICHMENT_PATH = BASE_DIR / 'data' / 'enrichment' / 'phase4_4b_lgbtq.csv'
FINAL_TAGS_ENRICHMENT_PATH = BASE_DIR / 'data' / 'enrichment' / 'phase4_5b_final_tags.csv'
EXCLUSIONS_PATH = BASE_DIR / 'data' / 'enrichment' / 'phase4_5a_venue_exclusions.csv'
PHASE8D_INTELLIGENCE_PATH = BASE_DIR / 'data' / 'enrichment' / 'phase8d_full_intelligence.csv'

# Enrichment data in-memory cache
_ENRICHMENT_CACHE = None
_HOURS_ENRICHMENT_CACHE = None
_LGBTQ_ENRICHMENT_CACHE = None
_FINAL_TAGS_CACHE = None
_EXCLUSIONS_CACHE = None
_PHASE8D_CACHE = None

def load_validated_music_enrichment():
    """
    Loads validated Phase 4.3A music enrichment data into memory.
    Cached after first load to avoid reading CSV on every recommendation request.
    Handles missing or malformed enrichment file gracefully without crashing.
    """
    global _ENRICHMENT_CACHE
    if _ENRICHMENT_CACHE is not None:
        return _ENRICHMENT_CACHE

    enrichment_dict = {}
    if ENRICHMENT_DATA_PATH.exists():
        try:
            df_enrich = pd.read_csv(ENRICHMENT_DATA_PATH)
            if 'venue_id' in df_enrich.columns:
                enrichment_dict = df_enrich.set_index('venue_id', drop=False).to_dict('index')
        except Exception as e:
            # Graceful error handling: log and return empty dict
            print(f"Warning: Failed to load enrichment data from {ENRICHMENT_DATA_PATH}: {e}")
            enrichment_dict = {}

    _ENRICHMENT_CACHE = enrichment_dict
    return enrichment_dict


def load_validated_hours_enrichment():
    """
    Loads validated Phase 4.4A operating-hours enrichment data into memory.
    Cached after first load to avoid reading CSV on every recommendation request.
    Handles missing or malformed enrichment file gracefully without crashing.
    """
    global _HOURS_ENRICHMENT_CACHE
    if _HOURS_ENRICHMENT_CACHE is not None:
        return _HOURS_ENRICHMENT_CACHE

    hours_dict = {}
    if HOURS_ENRICHMENT_PATH.exists():
        try:
            df_hours = pd.read_csv(HOURS_ENRICHMENT_PATH)
            if 'venue_id' in df_hours.columns:
                hours_dict = df_hours.set_index('venue_id', drop=False).to_dict('index')
        except Exception as e:
            print(f"Warning: Failed to load hours enrichment data from {HOURS_ENRICHMENT_PATH}: {e}")
            hours_dict = {}

    _HOURS_ENRICHMENT_CACHE = hours_dict
    return hours_dict


def load_validated_lgbtq_enrichment():
    """
    Loads validated Phase 4.4B LGBTQ+ enrichment data into memory.
    Cached after first load to avoid reading CSV on every recommendation request.
    Handles missing or malformed enrichment file gracefully without crashing.
    """
    global _LGBTQ_ENRICHMENT_CACHE
    if _LGBTQ_ENRICHMENT_CACHE is not None:
        return _LGBTQ_ENRICHMENT_CACHE

    lgbtq_dict = {}
    if LGBTQ_ENRICHMENT_PATH.exists():
        try:
            df_lgbtq = pd.read_csv(LGBTQ_ENRICHMENT_PATH)
            if 'venue_id' in df_lgbtq.columns:
                lgbtq_dict = df_lgbtq.set_index('venue_id', drop=False).to_dict('index')
        except Exception as e:
            print(f"Warning: Failed to load LGBTQ+ enrichment data from {LGBTQ_ENRICHMENT_PATH}: {e}")
            lgbtq_dict = {}

    _LGBTQ_ENRICHMENT_CACHE = lgbtq_dict
    return lgbtq_dict


def load_validated_final_tags_enrichment():
    """
    Loads validated Phase 4.5B final tags (Cheap Drinks, No Cover, Young Crowd) enrichment data into memory.
    Cached after first load to avoid reading CSV on every recommendation request.
    Handles missing or malformed enrichment file gracefully without crashing.
    """
    global _FINAL_TAGS_CACHE
    if _FINAL_TAGS_CACHE is not None:
        return _FINAL_TAGS_CACHE

    final_dict = {}
    if FINAL_TAGS_ENRICHMENT_PATH.exists():
        try:
            df_final = pd.read_csv(FINAL_TAGS_ENRICHMENT_PATH)
            if 'venue_id' in df_final.columns:
                final_dict = df_final.set_index('venue_id', drop=False).to_dict('index')
        except Exception as e:
            print(f"Warning: Failed to load final tags enrichment data from {FINAL_TAGS_ENRICHMENT_PATH}: {e}")
            final_dict = {}

    _FINAL_TAGS_CACHE = final_dict
    return final_dict


def load_phase8d_intelligence():
    """
    Loads Phase 8D full-dataset venue intelligence into memory, keyed by venue_id.
    Provides enriched website, social links, atmosphere, music genre, hours,
    operating status, and evidence confidence for all 2,366 venues.
    Cached after first load. Used as a supplementary enrichment layer in load_full_matching_data().
    """
    global _PHASE8D_CACHE
    if _PHASE8D_CACHE is not None:
        return _PHASE8D_CACHE

    phase8d_dict = {}
    if PHASE8D_INTELLIGENCE_PATH.exists():
        try:
            df_8d = pd.read_csv(PHASE8D_INTELLIGENCE_PATH)
            if 'venue_id' in df_8d.columns:
                phase8d_dict = df_8d.set_index('venue_id', drop=False).to_dict('index')
        except Exception as e:
            print(f"Warning: Failed to load Phase 8D intelligence from {PHASE8D_INTELLIGENCE_PATH}: {e}")
            phase8d_dict = {}

    _PHASE8D_CACHE = phase8d_dict
    return phase8d_dict


def load_venue_exclusions():
    """
    Loads Phase 4.5A verified venue exclusions into memory.
    Cached after first load to avoid reading CSV on every recommendation request.
    Handles missing or malformed exclusions file gracefully without crashing.
    """
    global _EXCLUSIONS_CACHE
    if _EXCLUSIONS_CACHE is not None:
        return _EXCLUSIONS_CACHE

    exclusions_dict = {}
    if EXCLUSIONS_PATH.exists():
        try:
            df_ex = pd.read_csv(EXCLUSIONS_PATH)
            if 'venue_id' in df_ex.columns:
                exclusions_dict = df_ex.set_index('venue_id', drop=False).to_dict('index')
        except Exception as e:
            print(f"Warning: Failed to load exclusions data from {EXCLUSIONS_PATH}: {e}")
            exclusions_dict = {}

    _EXCLUSIONS_CACHE = exclusions_dict
    return exclusions_dict

# Palette matching the dark/neon aesthetic
CATEGORY_COLORS = {
    'Nightclub / Dance Club': '#A855F7',       # Vibrant Purple
    'Cocktail Bar / Lounge': '#EC4899',        # Neon Magenta
    'Casual Bar / Pub': '#38BDF8',             # Electric Sky Blue
    'Live Music Venue': '#F59E0B',             # Amber / Neon Gold
    'Rooftop Bar': '#A8FF60',                  # Neon Green
    'Entertainment / Activity': '#06B6D4',     # Bright Cyan
    'Other / Unknown': '#94A3B8'               # Slate / Silver
}

ALL_VIBES = [
    'dancing', 'high-energy', 'casual', 'intimate',
    'upscale', 'live music', 'creative', 'performances'
]

def load_clean_data(include_excluded=False):
    """Loads the master cleaned venues dataset (2,348 active venues)."""
    df = pd.read_csv(CLEAN_DATA_PATH)
    if 'is_active' in df.columns and not include_excluded:
        df = df[df['is_active'] == True].copy()
    elif 'eligibility_status' in df.columns and not include_excluded:
        df = df[df['eligibility_status'] != 'excluded'].copy()
    df['latitude'] = pd.to_numeric(df['latitude'], errors='coerce')
    df['longitude'] = pd.to_numeric(df['longitude'], errors='coerce')
    df['vibe_tags'] = df['vibe_tags'].fillna('')
    df['website'] = df['website'].fillna('')
    df['address'] = df['address'].fillna('')
    df['description'] = df['description'].fillna('')
    df['neighborhood'] = df['neighborhood'].fillna('Other NYC')
    return df

def load_recommendations_data(include_excluded=False):
    """Loads the verified recommendation-ready venues dataset (192 active recommendations)."""
    df = pd.read_csv(RECS_DATA_PATH)
    if 'is_active_recommendation' in df.columns and not include_excluded:
        df = df[df['is_active_recommendation'] == True].copy()
    elif 'eligibility_status' in df.columns and not include_excluded:
        df = df[df['eligibility_status'] != 'excluded'].copy()
    df['latitude'] = pd.to_numeric(df['latitude'], errors='coerce')
    df['longitude'] = pd.to_numeric(df['longitude'], errors='coerce')
    df['vibe_tags'] = df['vibe_tags'].fillna('')
    df['website'] = df['website'].fillna('')
    df['address'] = df['address'].fillna('')
    df['description'] = df['description'].fillna('Verified NYC nightlife venue with official web presence.')
    df['neighborhood'] = df['neighborhood'].fillna('Other NYC')
    df['budget_tier'] = df['budget_tier'].fillna('Unknown')
    if 'budget_estimate' in df.columns:
        df['budget_estimate'] = df['budget_estimate'].fillna('Budget unavailable')
    else:
        df['budget_estimate'] = 'Budget unavailable'
    
    if 'budget_min' in df.columns:
        df['budget_min'] = pd.to_numeric(df['budget_min'], errors='coerce')
    if 'budget_max' in df.columns:
        df['budget_max'] = pd.to_numeric(df['budget_max'], errors='coerce')
    if 'pricing_confidence' in df.columns:
        df['pricing_confidence'] = df['pricing_confidence'].fillna('C').astype(str)
    if 'pricing_method' in df.columns:
        df['pricing_method'] = df['pricing_method'].fillna('modeled').astype(str)
    
    # Pre-parse vibe tags as lists
    df['vibe_list'] = df['vibe_tags'].apply(
        lambda s: [t.strip().lower() for t in s.split(',') if t.strip()]
    )
    return df

CATEGORY_TIERED_BUDGETS = {
    "Casual Bar / Pub": {
        "budget": ("$10 - $25*", 10.0, 25.0),
        "standard": ("$15 - $35*", 15.0, 35.0),
        "upscale": ("$25 - $50*", 25.0, 50.0),
        "luxury": ("$35 - $65*", 35.0, 65.0),
    },
    "Cocktail Bar / Lounge": {
        "budget": ("$15 - $30*", 15.0, 30.0),
        "standard": ("$25 - $45*", 25.0, 45.0),
        "upscale": ("$35 - $70*", 35.0, 70.0),
        "luxury": ("$50 - $95*", 50.0, 95.0),
    },
    "Nightclub / Dance Club": {
        "budget": ("$15 - $35*", 15.0, 35.0),
        "standard": ("$30 - $65*", 30.0, 65.0),
        "upscale": ("$45 - $95*", 45.0, 95.0),
        "luxury": ("$70 - $140*", 70.0, 140.0),
    },
    "Rooftop Bar": {
        "budget": ("$20 - $40*", 20.0, 40.0),
        "standard": ("$30 - $65*", 30.0, 65.0),
        "upscale": ("$40 - $85*", 40.0, 85.0),
        "luxury": ("$60 - $115*", 60.0, 115.0),
    },
    "Live Music Venue": {
        "budget": ("$10 - $30*", 10.0, 30.0),
        "standard": ("$20 - $45*", 20.0, 45.0),
        "upscale": ("$35 - $75*", 35.0, 75.0),
        "luxury": ("$50 - $105*", 50.0, 105.0),
    },
    "Entertainment / Activity": {
        "budget": ("$20 - $45*", 20.0, 45.0),
        "standard": ("$45 - $95*", 45.0, 95.0),
        "upscale": ("$55 - $115*", 55.0, 115.0),
        "luxury": ("$85 - $160*", 85.0, 160.0),
    },
}


def estimate_fallback_budget(row_dict):
    """Lightweight tiered pricing fallback using category, verified tags, subtypes, and metadata."""
    cat = str(row_dict.get("primary_category", "")).strip()
    if cat not in CATEGORY_TIERED_BUDGETS:
        return "Budget unavailable", np.nan, np.nan, "Unavailable", "unclassifiable"

    bt = str(row_dict.get("budget_tier", "")).strip()
    text_blob = " ".join([
        str(row_dict.get("name", "")),
        str(row_dict.get("description", "")),
        str(row_dict.get("sub_category", "")),
        str(row_dict.get("amenity", "")),
        str(row_dict.get("cuisine", "")),
    ]).lower()

    tier = "standard"
    if bt == "$$$$" or any(k in text_blob for k in ("bottle service", "vip", "michelin", "luxury", "members only", "private club")):
        tier = "luxury"
    elif bt == "$$$" or any(k in text_blob for k in (
        "upscale", "speakeasy", "dressy", "gastropub", "craft beer", "craft cocktail",
        "mixology", "wine bar", "champagne", "oyster", "brasserie", "supper club",
        "hotel", "cabaret", "concert hall", "theater", "immersive", "jazz club"
    )):
        tier = "upscale"
    elif bt == "$" or any(k in text_blob for k in (
        "dive", "cheap", "happy hour", "irish pub", "sports bar", "sports pub",
        "tavern", "pool hall", "billiards", "darts", "arcade", "pinball",
        "no cover", "free entry"
    )):
        tier = "budget"

    est_str, b_min, b_max = CATEGORY_TIERED_BUDGETS[cat][tier]
    return est_str, b_min, b_max, "B", f"category_tiered_{tier}"


from urllib.parse import quote_plus

def resolve_venue_external_link(row):
    """
    Resolves the best external link for a venue using priority:
    1. Official venue website
    2. Confirmed Instagram profile
    3. Confirmed Facebook page
    4. Google search fallback (venue name, address if available, borough, NYC)
    Returns (url, label, link_type).
    """
    official_candidate = None
    insta_candidate = None
    fb_candidate = None

    for col in ("evidence_url", "website", "contact:website", "url", "instagram", "facebook"):
        val = row.get(col) if hasattr(row, "get") else None
        if pd.isna(val) or not val:
            continue
        raw = str(val).strip()
        if not raw or raw.lower() in ("nan", "none", "#"):
            continue
        if not (raw.startswith("http://") or raw.startswith("https://")):
            raw = "https://" + raw
        low = raw.lower()
        if "instagram.com" in low and not insta_candidate:
            insta_candidate = raw
        elif ("facebook.com" in low or "fb.com" in low) and not fb_candidate:
            fb_candidate = raw
        elif not official_candidate:
            official_candidate = raw

    if official_candidate:
        return official_candidate, "Official Website ↗", "official"
    if insta_candidate:
        return insta_candidate, "Instagram ↗", "instagram"
    if fb_candidate:
        return fb_candidate, "Facebook ↗", "facebook"

    parts = [str(row.get("name", "")).strip()]
    addr = str(row.get("address", "")).strip()
    if addr and addr.lower() not in ("nan", "none"):
        parts.append(addr)
    boro = str(row.get("borough", "")).strip()
    if boro and boro.lower() not in ("nan", "none"):
        parts.append(boro)
    parts.append("NYC")
    query = " ".join(p for p in parts if p)
    return f"https://www.google.com/search?q={quote_plus(query)}", "Search on Google ↗", "google_search"


def load_full_matching_data(include_excluded=False):
    """
    Loads all 2,348 eligible master venues from nyc_nightlife_clean.csv and
    merges the 192 curated recommendations from nyc_nightlife_recommendations.csv
    by stable venue ID.

    Guarantees:
    - Exactly 2,348 unique eligible venues (zero duplicates).
    - Preserves 100% of curated pricing, confidence tiers, exact formulas, notes, and descriptions.
    - Uncurated venues have 'Budget unavailable' and numerical budget min/max set to NaN.
    - Pre-computes vibe_list, safe_id, venue_id, and metadata completeness signals.
    - Excluded venues (18 confirmed closed / non-nightlife) remain strictly hidden when include_excluded=False.
    """
    df_clean = load_clean_data(include_excluded=include_excluded)
    df_recs = load_recommendations_data(include_excluded=include_excluded)

    curated_cols = [
        'budget_estimate', 'budget_exact', 'budget_min', 'budget_max',
        'pricing_confidence', 'pricing_method', 'pricing_source',
        'pricing_checked_date', 'pricing_notes'
    ]

    recs_dict = df_recs.set_index('id').to_dict('index')
    enrich_dict = load_validated_music_enrichment()
    hours_dict = load_validated_hours_enrichment()
    lgbtq_dict = load_validated_lgbtq_enrichment()
    final_tags_dict = load_validated_final_tags_enrichment()
    exclusions_dict = load_venue_exclusions()
    phase8d_dict = load_phase8d_intelligence()

    merged_rows = []
    for _, row in df_clean.iterrows():
        vid = row['id']
        vid_str = str(vid)
        row_dict = row.to_dict()
        if vid in recs_dict:
            c_row = recs_dict[vid]
            row_dict['is_curated'] = True
            for col in curated_cols:
                row_dict[col] = c_row.get(col, '')
            if c_row.get('description'):
                row_dict['description'] = c_row['description']
            if c_row.get('vibe_tags'):
                row_dict['vibe_tags'] = c_row['vibe_tags']
            if c_row.get('website'):
                row_dict['website'] = c_row['website']
            if c_row.get('evidence_url'):
                row_dict['evidence_url'] = c_row['evidence_url']
        else:
            row_dict['is_curated'] = False
            est_str, b_min, b_max, conf, method = estimate_fallback_budget(row_dict)
            row_dict['budget_estimate'] = est_str
            row_dict['budget_exact'] = ''
            row_dict['budget_min'] = b_min
            row_dict['budget_max'] = b_max
            row_dict['pricing_confidence'] = conf
            row_dict['pricing_method'] = method
            row_dict['pricing_source'] = 'Category & metadata model' if conf != 'Unavailable' else ''
            row_dict['pricing_checked_date'] = ''
            row_dict['pricing_notes'] = ''
            desc = str(row_dict.get('description', '')).strip()
            if not desc or desc.lower() in ('nan', 'none'):
                row_dict['description'] = f"{row_dict.get('primary_category', 'Nightlife venue')} in {row_dict.get('neighborhood', 'NYC')}, {row_dict.get('borough', 'Manhattan')}."

        # Join Phase 4.3A validated music and crowd enrichment by exact venue_id match
        if vid_str in enrich_dict:
            e_row = enrich_dict[vid_str]
            row_dict['house_music'] = str(e_row.get('house_music', 'unknown')).lower()
            row_dict['house_music_frequency'] = str(e_row.get('house_music_frequency', 'unknown')).lower()
            row_dict['live_dj'] = str(e_row.get('live_dj', 'unknown')).lower()
            row_dict['live_dj_frequency'] = str(e_row.get('live_dj_frequency', 'unknown')).lower()
            row_dict['crowd_category'] = str(e_row.get('crowd_category', 'Unknown'))
            row_dict['music_genres'] = str(e_row.get('music_genres', ''))
            row_dict['house_music_evidence'] = str(e_row.get('house_music_evidence', ''))
            row_dict['live_dj_evidence'] = str(e_row.get('live_dj_evidence', ''))
            row_dict['crowd_evidence'] = str(e_row.get('crowd_evidence', ''))
            row_dict['venue_operating_status'] = str(e_row.get('venue_operating_status', 'active')).lower()
            row_dict['enrichment_confidence'] = str(e_row.get('confidence', 'High'))
            row_dict['enrichment_review_status'] = str(e_row.get('review_status', 'verified'))
            row_dict['has_music_enrichment'] = True
        else:
            row_dict['house_music'] = 'unknown'
            row_dict['house_music_frequency'] = 'unknown'
            row_dict['live_dj'] = 'unknown'
            row_dict['live_dj_frequency'] = 'unknown'
            row_dict['crowd_category'] = 'Unknown'
            row_dict['music_genres'] = ''
            row_dict['house_music_evidence'] = ''
            row_dict['live_dj_evidence'] = ''
            row_dict['crowd_evidence'] = ''
            row_dict['venue_operating_status'] = 'active'
            row_dict['enrichment_confidence'] = 'None'
            row_dict['enrichment_review_status'] = 'unreviewed'
            row_dict['has_music_enrichment'] = False

        # Join Phase 4.4A validated operating-hours enrichment by exact venue_id match
        if vid_str in hours_dict:
            h_row = hours_dict[vid_str]
            row_dict['open_late'] = str(h_row.get('open_late', 'unknown')).lower()
            row_dict['raw_opening_hours'] = str(h_row.get('raw_opening_hours', ''))
            row_dict['parsed_schedule'] = str(h_row.get('parsed_schedule', ''))
            row_dict['latest_regular_closing_time'] = str(h_row.get('latest_regular_closing_time', 'unknown'))
            row_dict['qualifying_days'] = str(h_row.get('qualifying_days', 'None'))
            row_dict['hours_confidence'] = str(h_row.get('evidence_confidence', 'None'))
            row_dict['hours_parsing_status'] = str(h_row.get('parsing_status', 'no_hours_data'))
            row_dict['has_hours_enrichment'] = True
        else:
            row_dict['open_late'] = 'unknown'
            row_dict['raw_opening_hours'] = ''
            row_dict['parsed_schedule'] = 'No hours documented in source dataset'
            row_dict['latest_regular_closing_time'] = 'unknown'
            row_dict['qualifying_days'] = 'None'
            row_dict['hours_confidence'] = 'None'
            row_dict['hours_parsing_status'] = 'no_hours_data'
            row_dict['has_hours_enrichment'] = False

        # Join Phase 4.4B validated LGBTQ+ enrichment by exact venue_id match
        if vid_str in lgbtq_dict:
            l_row = lgbtq_dict[vid_str]
            row_dict['lgbtq'] = str(l_row.get('lgbtq', 'unknown')).lower()
            row_dict['lgbtq_evidence_source'] = str(l_row.get('evidence_source', 'none'))
            row_dict['lgbtq_evidence_detail'] = str(l_row.get('evidence_detail', ''))
            row_dict['lgbtq_confidence'] = str(l_row.get('evidence_confidence', 'None'))
            row_dict['lgbtq_validation_status'] = str(l_row.get('validation_status', 'unverified'))
            row_dict['has_lgbtq_enrichment'] = True
        else:
            row_dict['lgbtq'] = 'unknown'
            row_dict['lgbtq_evidence_source'] = 'none'
            row_dict['lgbtq_evidence_detail'] = 'No documented LGBTQ+ specialization in primary source datasets'
            row_dict['lgbtq_confidence'] = 'None'
            row_dict['lgbtq_validation_status'] = 'unverified'
            row_dict['has_lgbtq_enrichment'] = False

        # Join Phase 4.5B validated final tags (Cheap Drinks, No Cover, Young Crowd) enrichment by exact venue_id match
        if vid_str in final_tags_dict:
            f_row = final_tags_dict[vid_str]
            row_dict['cheap_drinks'] = str(f_row.get('cheap_drinks', 'unknown')).lower()
            row_dict['cheap_drinks_type'] = str(f_row.get('cheap_drinks_type', 'none'))
            row_dict['cheap_drinks_detail'] = str(f_row.get('cheap_drinks_detail', ''))
            row_dict['no_cover'] = str(f_row.get('no_cover', 'unknown')).lower()
            row_dict['no_cover_type'] = str(f_row.get('no_cover_type', 'none'))
            row_dict['no_cover_detail'] = str(f_row.get('no_cover_detail', ''))
            row_dict['young_crowd'] = str(f_row.get('young_crowd', 'unknown')).lower()
            row_dict['young_crowd_detail'] = str(f_row.get('young_crowd_detail', ''))
            row_dict['has_final_tags_enrichment'] = True
        else:
            row_dict['cheap_drinks'] = 'unknown'
            row_dict['cheap_drinks_type'] = 'none'
            row_dict['cheap_drinks_detail'] = 'No documented happy hour or affordable pricing specials'
            row_dict['no_cover'] = 'unknown'
            row_dict['no_cover_type'] = 'none'
            row_dict['no_cover_detail'] = 'No documented door cover policy in source datasets'
            row_dict['young_crowd'] = 'unknown'
            row_dict['young_crowd_detail'] = 'No documented demographic census data'
            row_dict['has_final_tags_enrichment'] = False

        # -----------------------------------------------------------------------
        # Phase 8D Full-Dataset Intelligence Integration
        # Supplies enriched website, social, atmosphere, music genre, hours,
        # and operating status as supplementary inputs to venue_intelligence.py.
        # Verified attributes override unknown fallbacks; existing Phase 4 enrichment
        # (music, hours, LGBTQ+) always takes precedence over Phase 8D for those fields.
        # Excluded venues and confirmed closures in Phase 8D suppress recommendation eligibility.
        # -----------------------------------------------------------------------
        if vid_str in phase8d_dict:
            p8 = phase8d_dict[vid_str]

            # Verified website: use Phase 8D live-verified URL when curated URL not present
            p8_website = str(p8.get('phase8d_official_website', '') or '').strip()
            if p8_website and p8_website.lower() not in ('unknown', 'nan', 'none', ''):
                if not row_dict.get('website') or str(row_dict.get('website', '')).strip().lower() in ('', 'nan', 'none'):
                    row_dict['website'] = p8_website

            # Verified social links from Phase 8D live extraction
            p8_ig = str(p8.get('phase8d_instagram', '') or '').strip()
            if p8_ig and p8_ig.lower() not in ('unknown', 'nan', 'none', ''):
                row_dict.setdefault('instagram', p8_ig)
            p8_fb = str(p8.get('phase8d_facebook', '') or '').strip()
            if p8_fb and p8_fb.lower() not in ('unknown', 'nan', 'none', ''):
                row_dict.setdefault('facebook', p8_fb)

            # Phase 8D evidence confidence (used as a signal in venue_intelligence.py)
            p8_conf_raw = str(p8.get('phase8d_evidence_confidence', '') or '').strip()
            try:
                p8_ev_conf = float(p8_conf_raw)
            except (ValueError, TypeError):
                p8_ev_conf = 0.0
            row_dict['phase8d_evidence_confidence'] = p8_ev_conf

            # Phase 8D derived identity signals (passed into venue_intelligence for override logic)
            row_dict['phase8d_primary_identity'] = str(p8.get('phase8d_primary_identity', '') or '').strip()
            row_dict['phase8d_granular_subtype'] = str(p8.get('phase8d_granular_subtype', '') or '').strip()
            row_dict['phase8d_secondary_experiences'] = str(p8.get('phase8d_secondary_experiences', '') or '').strip()
            row_dict['phase8d_music_genres'] = str(p8.get('phase8d_music_genres', '') or '').strip()
            row_dict['phase8d_atmosphere_energy'] = str(p8.get('phase8d_atmosphere_energy', '') or '').strip()
            row_dict['phase8d_dress_code'] = str(p8.get('phase8d_dress_code', '') or '').strip()
            row_dict['phase8d_pricing_cover'] = str(p8.get('phase8d_pricing_cover', '') or '').strip()
            row_dict['phase8d_hours_schedule'] = str(p8.get('phase8d_hours_schedule', '') or '').strip()
            row_dict['phase8d_cadence'] = str(p8.get('phase8d_cadence', '') or '').strip()
            row_dict['phase8d_crowd'] = str(p8.get('phase8d_crowd', '') or '').strip()
            row_dict['phase8d_web_summary'] = str(p8.get('phase8d_web_summary', '') or '').strip()

            # Supplement music genre when Phase 4.3A has nothing
            if not row_dict.get('music_genres') or str(row_dict.get('music_genres', '')).strip().lower() in ('', 'nan', 'none'):
                p8_genres = str(p8.get('phase8d_music_genres', '') or '').strip()
                if p8_genres and p8_genres.lower() not in ('unknown', 'nan', 'none', ''):
                    row_dict['music_genres'] = p8_genres

            # Supplement live_dj when Phase 4.3A has unknown
            p8_sec_exp = str(p8.get('phase8d_secondary_experiences', '') or '').lower()
            if row_dict.get('live_dj') == 'unknown' and 'live_dj' in p8_sec_exp:
                row_dict['live_dj'] = 'true'
                p8_cad = str(p8.get('phase8d_cadence', '') or '').lower()
                row_dict['live_dj_frequency'] = 'recurring' if p8_cad in ('recurring', 'dedicated', 'weekend_only') else 'occasional'

            # Supplement operating hours when Phase 4.4A has nothing
            if not row_dict.get('has_hours_enrichment', False):
                p8_hrs = str(p8.get('phase8d_hours_schedule', '') or '').strip()
                if p8_hrs and p8_hrs.lower() not in ('unknown', 'nan', 'none', ''):
                    row_dict['raw_opening_hours'] = p8_hrs
                    row_dict['parsed_schedule'] = p8_hrs
                    # Infer open_late from hours strings
                    if any(x in p8_hrs.lower() for x in ('4am', '5am', '6am', '4:00', '5:00', '6:00', '24', 'late night')):
                        row_dict['open_late'] = 'true'
                        row_dict['has_hours_enrichment'] = True

            # Phase 8D confirmed closures / non-nightlife suppress recommendations
            p8_status = str(p8.get('phase8d_operating_status', '') or '').strip().lower()
            p8_excluded = str(p8.get('phase8d_excluded', '') or '').strip().lower()
            if p8_excluded in ('true', '1') or any(
                p8_status.startswith(x) for x in ('permanently_closed', 'non_nightlife', 'misclassified_non_nightlife')
            ):
                # Only suppress if not already curated (curated entries have verified data)
                if not row_dict.get('is_curated', False):
                    row_dict['is_active_recommendation'] = False
                    row_dict['eligibility_status'] = 'excluded'
                    row_dict['exclusion_reason'] = p8_status
                    row_dict['is_excluded'] = True
        else:
            row_dict['phase8d_evidence_confidence'] = 0.0
            row_dict['phase8d_primary_identity'] = ''
            row_dict['phase8d_granular_subtype'] = ''
            row_dict['phase8d_secondary_experiences'] = ''
            row_dict['phase8d_music_genres'] = ''
            row_dict['phase8d_atmosphere_energy'] = ''
            row_dict['phase8d_dress_code'] = ''
            row_dict['phase8d_pricing_cover'] = ''
            row_dict['phase8d_hours_schedule'] = ''
            row_dict['phase8d_cadence'] = ''
            row_dict['phase8d_crowd'] = ''
            row_dict['phase8d_web_summary'] = ''

        # Apply Phase 4.5A verified venue exclusions
        if vid_str in exclusions_dict:
            ex_row = exclusions_dict[vid_str]
            row_dict['is_excluded'] = True
            row_dict['is_active_recommendation'] = False
            row_dict['eligibility_status'] = 'excluded'
            row_dict['exclusion_reason'] = str(ex_row.get('exclusion_reason', 'excluded'))
            row_dict['exclusion_evidence'] = str(ex_row.get('evidence_source', ''))
            row_dict['venue_operating_status'] = str(ex_row.get('exclusion_reason', 'permanently_closed'))
        else:
            row_dict['is_excluded'] = False
            row_dict['is_active_recommendation'] = True
            row_dict['eligibility_status'] = 'eligible'
            row_dict['exclusion_reason'] = ''
            row_dict['exclusion_evidence'] = ''

        row_dict['venue_id'] = str(vid)
        row_dict['safe_id'] = str(vid).replace('/', '_').replace('\\', '_')
        merged_rows.append(row_dict)

    df = pd.DataFrame(merged_rows)

    df['latitude'] = pd.to_numeric(df['latitude'], errors='coerce')
    df['longitude'] = pd.to_numeric(df['longitude'], errors='coerce')
    df['budget_min'] = pd.to_numeric(df['budget_min'], errors='coerce')
    df['budget_max'] = pd.to_numeric(df['budget_max'], errors='coerce')
    df['vibe_tags'] = df['vibe_tags'].fillna('')
    df['website'] = df['website'].fillna('')
    df['address'] = df['address'].fillna('')
    df['neighborhood'] = df['neighborhood'].fillna('Other NYC')
    df['budget_tier'] = df['budget_tier'].fillna('Unknown')
    df['is_active_recommendation'] = df['is_active_recommendation'].astype(bool)

    # Pre-parse vibe tags as lists
    df['vibe_list'] = df['vibe_tags'].apply(
        lambda s: [t.strip().lower() for t in str(s).split(',') if t.strip() and t.strip().lower() not in ('nan', 'none')]
    )

    # Compute metadata completeness score (0.0 to 1.0)
    has_website = (df['website'].astype(str).str.strip() != '').astype(float)
    is_verified = (df['classification_status'] == 'verified').astype(float)
    has_address = (df['address'].astype(str).str.strip() != '').astype(float)
    has_phone = (df['phone'].astype(str).str.strip() != '').astype(float) if 'phone' in df.columns else 0.0
    df['completeness'] = has_website * 0.4 + is_verified * 0.3 + has_address * 0.2 + has_phone * 0.1

    # Phase 8B: Derive non-circular, reversible venue intelligence columns
    df = vi.enrich_venue_intelligence(df)

    return df

def get_overview_kpis(df):
    """Calculates top-level KPI metrics for Overview page."""
    total_venues = len(df)
    m_count = len(df[df['borough'] == 'Manhattan'])
    b_count = len(df[df['borough'] == 'Brooklyn'])
    q_count = len(df[df['borough'] == 'Queens'])
    m_pct = (m_count / total_venues * 100) if total_venues else 0
    b_pct = (b_count / total_venues * 100) if total_venues else 0
    q_pct = (q_count / total_venues * 100) if total_venues else 0
    cat_count = df['primary_category'].nunique()
    verified_count = len(df[df['classification_status'] == 'verified'])
    verified_pct = (verified_count / total_venues * 100) if total_venues else 0
    
    return {
        'total_venues': total_venues,
        'cat_count': cat_count,
        'm_count': m_count,
        'm_pct': f"{m_pct:.1f}%",
        'b_count': b_count,
        'b_pct': f"{b_pct:.1f}%",
        'q_count': q_count,
        'q_pct': f"{q_pct:.1f}%",
        'verified_count': verified_count,
        'verified_pct': f"{verified_pct:.1f}%"
    }

def filter_overview_data(df, borough='All', category='All', neighborhood='All', search_text=''):
    """Filters the master clean dataset for overview map and charts."""
    filtered = df.copy()
    if borough and borough != 'All':
        filtered = filtered[filtered['borough'] == borough]
    if category and category != 'All':
        filtered = filtered[filtered['primary_category'] == category]
    if neighborhood and neighborhood != 'All':
        filtered = filtered[filtered['neighborhood'] == neighborhood]
    if search_text and search_text.strip():
        q = search_text.strip().lower()
        filtered = filtered[
            filtered['name'].str.lower().str.contains(q, na=False) |
            filtered['address'].str.lower().str.contains(q, na=False) |
            filtered['neighborhood'].str.lower().str.contains(q, na=False)
        ]
    return filtered

def round_outward(low, high):
    """Rounds lower bound DOWN to nearest $5, upper bound UP to nearest $5."""
    if low is None or high is None:
        return None, None
    import math
    r_low = int(math.floor(float(low) / 5.0) * 5)
    r_high = int(math.ceil(float(high) / 5.0) * 5)
    return float(r_low), float(r_high)


def parse_budget_range(est_str, round_bounds=True):
    """
    Safely parses an estimated night out budget range string (e.g. '$35 - $65*') into (low, high) floats.
    When round_bounds=True, rounds lower bound DOWN and upper bound UP to nearest $5 outward.
    Returns (None, None) for 'Budget unavailable' or missing/unparseable values.
    """
    if not est_str or not isinstance(est_str, str) or "unavailable" in est_str.lower() or est_str == "nan":
        return None, None
    import re
    nums = re.findall(r"\d+(?:\.\d+)?", est_str)
    if len(nums) >= 2:
        low, high = float(nums[0]), float(nums[1])
    elif len(nums) == 1:
        low, high = float(nums[0]), float(nums[0])
    else:
        return None, None
    if round_bounds:
        return round_outward(low, high)
    return low, high


# =============================================================================
# PHASE 3: PERSONALIZED MATCHING ENGINE CONFIGURATION & RULES
# =============================================================================

PRIMARY_VIBES = {
    "dance_party": {
        "id": "dance_party",
        "title": "Dance & Party",
        "icon": "🪩",
        "tagline": "High-energy music, dancing, and lively nightlife.",
        "target_vibes": ["dancing", "high-energy"],
        "boost_categories": ["Nightclub / Dance Club"],
        "explanation_prefix": "Matches your Dance & Party vibe"
    },
    "social_lively": {
        "id": "social_lively",
        "title": "Social & Lively",
        "icon": "🥂",
        "tagline": "Bustling bars, social atmospheres, and meeting people.",
        "target_vibes": ["casual", "high-energy"],
        "boost_categories": ["Casual Bar / Pub"],
        "explanation_prefix": "Matches your Social & Lively vibe"
    },
    "chill_cocktails": {
        "id": "chill_cocktails",
        "title": "Chill & Cocktails",
        "icon": "🍸",
        "tagline": "Intimate speakeasies, craft cocktails, and quiet booths.",
        "target_vibes": ["intimate", "casual"],
        "boost_categories": ["Cocktail Bar / Lounge"],
        "explanation_prefix": "Matches your Chill & Cocktails vibe"
    },
    "live_music": {
        "id": "live_music",
        "title": "Live Music",
        "icon": "🎸",
        "tagline": "Bands, jazz clubs, singer-songwriters, and live shows.",
        "target_vibes": ["live music", "performances"],
        "boost_categories": ["Live Music Venue", "Entertainment / Activity"],
        "explanation_prefix": "Matches your Live Music vibe"
    },
    "dress_up": {
        "id": "dress_up",
        "title": "Dress Up",
        "icon": "✨",
        "tagline": "Upscale lounges, rooftop spots, and memorable nights out.",
        "target_vibes": ["upscale", "intimate"],
        "boost_categories": ["Cocktail Bar / Lounge", "Rooftop Bar"],
        "explanation_prefix": "Matches your Dress Up vibe"
    },
    "surprise_me": {
        "id": "surprise_me",
        "title": "Surprise Me",
        "icon": "🎲",
        "tagline": "An eclectic, unexpected night out across NYC.",
        "target_vibes": [],
        "boost_categories": [],
        "explanation_prefix": "Curated surprise discovery pick"
    }
}

# =============================================================================
# PHASE 3.3: EXACT 10 OPTIONAL TAGS VOCABULARY
# =============================================================================

TARGET_10_OPTIONAL_TAGS = [
    {
        "id": "house_music",
        "label": "House Music",
        "icon": "🎧",
        "supported": True,
        "status": "Active",
        "description": "Venues featuring verified house and electronic dance music"
    },
    {
        "id": "young_crowd",
        "label": "Young Crowd",
        "icon": "🪩",
        "supported": True,
        "status": "Active",
        "description": "Venues popular with college students, early-20s, and young professionals"
    },
    {
        "id": "cheap_drinks",
        "label": "Cheap Drinks",
        "icon": "💸",
        "supported": True,
        "status": "Active",
        "description": "Verified regular affordable pricing and documented recurring happy hour specials"
    },
    {
        "id": "no_cover",
        "label": "No Cover",
        "icon": "🎟️",
        "supported": True,
        "status": "Active",
        "description": "Free admission with no mandatory door cover charge on regular nights"
    },
    {
        "id": "rooftop",
        "label": "Rooftop",
        "icon": "🌃",
        "supported": True,
        "status": "Active",
        "description": "Open-air and skyline rooftop bars",
        "tag": "rooftop"
    },
    {
        "id": "lgbtq",
        "label": "LGBTQ+",
        "icon": "🏳️‍🌈",
        "supported": True,
        "status": "Active",
        "description": "Dedicated LGBTQ+ bars, clubs, and queer-centered spaces"
    },
    {
        "id": "good_for_talking",
        "label": "Good for Talking",
        "icon": "💬",
        "supported": True,
        "status": "Active",
        "description": "Intimate and conversational settings",
        "tag": "intimate"
    },
    {
        "id": "live_dj",
        "label": "Live DJ",
        "icon": "🎶",
        "supported": True,
        "status": "Active",
        "description": "Venues with verified scheduled live DJ sets and selectors"
    },
    {
        "id": "open_late",
        "label": "Open Late",
        "icon": "🌙",
        "supported": True,
        "status": "Active",
        "description": "Late-night venues closing at or after 3:00 AM on regular nights"
    },
    {
        "id": "dressy",
        "label": "Dressy",
        "icon": "✨",
        "supported": True,
        "status": "Active",
        "description": "Upscale dress code and stylish atmospheres",
        "tag": "upscale"
    }
]

SUPPORTED_OPTIONAL_PREFERENCES = {
    "rooftop": {
        "id": "rooftop",
        "label": "Rooftop",
        "icon": "🌃",
        "description": "Open-air and skyline rooftop bars",
        "tag": "rooftop"
    },
    "good_for_talking": {
        "id": "good_for_talking",
        "label": "Good for Talking",
        "icon": "💬",
        "description": "Intimate and conversational settings",
        "tag": "intimate"
    },
    "dressy": {
        "id": "dressy",
        "label": "Dressy",
        "icon": "✨",
        "description": "Upscale dress code and stylish atmospheres",
        "tag": "upscale"
    },
    "house_music": {
        "id": "house_music",
        "label": "House Music",
        "icon": "🎧",
        "description": "Venues featuring verified house and electronic dance music",
        "tag": "house music"
    },
    "live_dj": {
        "id": "live_dj",
        "label": "Live DJ",
        "icon": "🎶",
        "description": "Venues with verified scheduled live DJ sets and selectors",
        "tag": "live dj"
    },
    "open_late": {
        "id": "open_late",
        "label": "Open Late",
        "icon": "🌙",
        "description": "Late-night venues closing at or after 3:00 AM on regular nights",
        "tag": "open late"
    },
    "lgbtq": {
        "id": "lgbtq",
        "label": "LGBTQ+",
        "icon": "🏳️‍🌈",
        "description": "Dedicated LGBTQ+ bars, clubs, and queer-centered spaces",
        "tag": "lgbtq"
    },
    "cheap_drinks": {
        "id": "cheap_drinks",
        "label": "Cheap Drinks",
        "icon": "💸",
        "description": "Verified regular affordable pricing and documented recurring happy hour specials",
        "tag": "cheap drinks"
    },
    "no_cover": {
        "id": "no_cover",
        "label": "No Cover",
        "icon": "🎟️",
        "description": "Free admission with no mandatory door cover charge on regular nights",
        "tag": "no cover"
    },
    "young_crowd": {
        "id": "young_crowd",
        "label": "Young Crowd",
        "icon": "🪩",
        "description": "Venues popular with college students, early-20s, and young professionals",
        "tag": "young crowd"
    },
    # Backward compatibility keys for legacy tests
    "dancing": {
        "id": "dancing",
        "label": "Dancing",
        "icon": "🪩",
        "description": "Active dance floors and nightclub spaces",
        "tag": "dancing"
    },
    "live_music": {
        "id": "live_music",
        "label": "Live Music",
        "icon": "🎸",
        "description": "Live jazz, bands, and stage concerts",
        "tag": "live music"
    },
    "performances": {
        "id": "performances",
        "label": "Live Performances",
        "icon": "🎭",
        "description": "Theater, comedy, and artistic performances",
        "tag": "performances"
    },
    "creative_arts": {
        "id": "creative_arts",
        "label": "Creative & Artsy",
        "icon": "🎨",
        "description": "Art-forward, eclectic, and community-centered spaces",
        "tag": "creative"
    }
}

DEFERRED_PREFERENCES_DOCUMENTATION = {}


def check_optional_preference_match(row, opt_id):
    """Checks whether an individual venue satisfies a supported optional preference without fabricating data."""
    venue_vibes = row['vibe_list'] if isinstance(row.get('vibe_list'), list) else [
        t.strip().lower() for t in str(row.get('vibe_tags', '')).split(',') if t.strip() and t.strip().lower() not in ('nan', 'none')
    ]
    name_desc = (str(row.get('name', '')) + " " + str(row.get('description', ''))).lower()
    cat = str(row.get('primary_category', ''))

    if opt_id == "rooftop":
        return cat == "Rooftop Bar" or "rooftop" in name_desc
    elif opt_id == "good_for_talking":
        return "intimate" in venue_vibes or ("casual" in venue_vibes and cat == "Cocktail Bar / Lounge")
    elif opt_id == "dressy":
        return "upscale" in venue_vibes
    elif opt_id == "house_music":
        is_active = str(row.get('venue_operating_status', 'active')).lower() == 'active'
        is_true = str(row.get('house_music', '')).lower() == 'true'
        freq = str(row.get('house_music_frequency', '')).lower()
        return is_active and is_true and freq in ('recurring', 'occasional')
    elif opt_id == "live_dj":
        is_active = str(row.get('venue_operating_status', 'active')).lower() == 'active'
        is_true = str(row.get('live_dj', '')).lower() == 'true'
        freq = str(row.get('live_dj_frequency', '')).lower()
        return is_active and is_true and freq in ('recurring', 'occasional')
    elif opt_id == "open_late":
        is_active = str(row.get('venue_operating_status', 'active')).lower() == 'active'
        is_true = str(row.get('open_late', '')).lower() == 'true'
        return is_active and is_true
    elif opt_id == "lgbtq":
        is_active = str(row.get('venue_operating_status', 'active')).lower() == 'active'
        is_true = str(row.get('lgbtq', '')).lower() == 'true'
        # Also match LGBTQ+ dedicated dance clubs via secondary_experiences
        if is_active and is_true:
            return True
        sec_exps = row.get('secondary_experiences', [])
        if isinstance(sec_exps, list) and 'lgbtq_space' in sec_exps:
            return is_active
        identity = str(row.get('primary_venue_identity', '')).lower()
        return is_active and identity in ('lgbtq_community_bar', 'lgbtq_dedicated_nightclub')
    elif opt_id in ("cheap_drinks", "no_cover", "young_crowd"):
        is_active = str(row.get('venue_operating_status', 'active')).lower() == 'active'
        is_true = str(row.get(opt_id, '')).lower() == 'true'
        return is_active and is_true
    elif opt_id == "dancing":
        return "dancing" in venue_vibes or cat == "Nightclub / Dance Club"
    elif opt_id == "live_music":
        return "live music" in venue_vibes or cat == "Live Music Venue"
    elif opt_id == "performances":
        return "performances" in venue_vibes or cat == "Entertainment / Activity"
    elif opt_id == "creative_arts":
        return "creative" in venue_vibes
    return False


def _evaluate_optional_preference(row, opt_id):
    """
    Evaluates whether a venue satisfies an optional preference, returning:
    (matches: bool, weight: float, label: str)
    Respects frequency distinctions and avoids false claims.
    """
    if not check_optional_preference_match(row, opt_id):
        return False, 0.0, ""

    if opt_id == "house_music":
        freq = str(row.get('house_music_frequency', '')).lower()
        if freq == 'recurring':
            return True, 1.0, "House Music (Resident Electronic Programming)"
        elif freq == 'occasional':
            return True, 0.85, "House Music (Occasional / Selected Nights)"
        return True, 0.5, "House Music"
    elif opt_id == "live_dj":
        freq = str(row.get('live_dj_frequency', '')).lower()
        if freq == 'recurring':
            return True, 1.0, "Live DJ (Resident Programming)"
        elif freq == 'occasional':
            return True, 0.85, "Live DJ (Guest / Selected Nights)"
        return True, 0.5, "Live DJ"
    elif opt_id == "open_late":
        latest = str(row.get('latest_regular_closing_time', '')).strip()
        if latest == '24/7':
            return True, 1.0, "Open Late (Open 24/7)"
        elif latest and latest not in ('unknown', 'None', ''):
            return True, 1.0, f"Open Late (Closes {latest})"
        return True, 1.0, "Open Late (Verified Schedule)"
    elif opt_id == "lgbtq":
        return True, 1.0, "LGBTQ+ (Verified Space / Community Programming)"
    elif opt_id == "cheap_drinks":
        cd_type = str(row.get('cheap_drinks_type', '')).lower()
        cd_det = str(row.get('cheap_drinks_detail', ''))
        if cd_type == 'happy_hour_specials' and 'happy hour:' in cd_det.lower():
            sched = cd_det.split('happy hour:', 1)[-1].strip()
            return True, 1.0, f"Cheap Drinks (Happy Hour: {sched})"
        return True, 1.0, "Cheap Drinks (Regular Affordable Pricing)"
    elif opt_id == "no_cover":
        nc_type = str(row.get('no_cover_type', '')).lower()
        if nc_type == 'conditional_event_exceptions':
            return True, 0.9, "No Cover (Free Entry / Event Exceptions May Apply)"
        return True, 1.0, "No Cover (Free Entry Policy)"
    elif opt_id == "young_crowd":
        yc_det = str(row.get('young_crowd_detail', '')).lower()
        if 'college' in yc_det or 'student' in yc_det:
            return True, 1.0, "Young Crowd (College / Student Programming)"
        return True, 1.0, "Young Crowd (Young Professionals / 20s–30s)"
    else:
        label = SUPPORTED_OPTIONAL_PREFERENCES.get(opt_id, {}).get('label', opt_id)
        return True, 1.0, label


def compute_recommendations(df_recs, borough='All', neighborhood='All', category='All', selected_vibes=None, search_text='', price_level='All', primary_vibe=None, optional_prefs=None, surprise_seed=0):
    """
    Ranks recommendation-ready venues based on actual supported vibe tags, categories, and estimated budgets.
    Supports both Phase 3 Personalized Matching (Primary Vibes + Optional Preferences + Surprise Me)
    and backwards-compatible tag checklist matching (selected_vibes).
    
    Consistent filtering behavior for overlapping budget ranges:
      - 'under_40': Venue can be experienced under $40 (low < 40.0).
      - '40_75': Venue's estimated range intersects $40–$75 (low <= 75.0 and high >= 40.0).
      - '75_100': Venue's estimated range intersects $75–$100 (low <= 100.0 and high >= 75.0).
      - '100_plus': Venue's estimated range reaches $100+ (high >= 100.0).
      - 'unavailable': Unpriced venues without verified numerical estimates.
    Generates verifiable match explanations.
    """
    filtered = df_recs.copy()
    
    # Hide excluded venues if passed dataset contains them
    if 'is_active_recommendation' in filtered.columns:
        filtered = filtered[filtered['is_active_recommendation'] == True]
    elif 'eligibility_status' in filtered.columns:
        filtered = filtered[filtered['eligibility_status'] != 'excluded']
    
    if borough and borough != 'All':
        filtered = filtered[filtered['borough'] == borough]
    if neighborhood and neighborhood != 'All':
        filtered = filtered[filtered['neighborhood'] == neighborhood]
    if category and category != 'All':
        filtered = filtered[filtered['primary_category'] == category]
    if price_level and price_level != 'All':
        pl_clean = str(price_level).strip().lower()
        if pl_clean in ("unknown", "unavailable", "budget unavailable"):
            filtered = filtered[
                filtered['budget_estimate'].isna() |
                (filtered['budget_estimate'].astype(str).str.strip() == '') |
                (filtered['budget_estimate'].astype(str).str.lower().str.contains('unavailable'))
            ]
        elif pl_clean in ("under_40", "$"):
            def matches_under_40(val):
                low, high = parse_budget_range(val)
                return low is not None and low < 40.0
            filtered = filtered[filtered['budget_estimate'].apply(matches_under_40)]
        elif pl_clean in ("40_75", "$$"):
            def matches_40_75(val):
                low, high = parse_budget_range(val)
                return low is not None and high is not None and low <= 75.0 and high >= 40.0
            filtered = filtered[filtered['budget_estimate'].apply(matches_40_75)]
        elif pl_clean in ("75_100", "$$$"):
            def matches_75_100(val):
                low, high = parse_budget_range(val)
                return low is not None and high is not None and low <= 100.0 and high >= 75.0
            filtered = filtered[filtered['budget_estimate'].apply(matches_75_100)]
        elif pl_clean in ("100_plus", "$$$$"):
            def matches_100_plus(val):
                low, high = parse_budget_range(val)
                return high is not None and high >= 100.0
            filtered = filtered[filtered['budget_estimate'].apply(matches_100_plus)]
    if search_text and search_text.strip():
        q = search_text.strip().lower()
        filtered = filtered[
            filtered['name'].str.lower().str.contains(q, na=False) |
            filtered['description'].str.lower().str.contains(q, na=False)
        ]
        
    if filtered.empty:
        return filtered

    # Calculate helper columns for secondary tie-breaking
    if 'is_curated' in filtered.columns:
        filtered['curated_rank'] = filtered['is_curated'].astype(int)
    else:
        filtered['curated_rank'] = 0

    if 'completeness' not in filtered.columns:
        has_website = (filtered['website'].astype(str).str.strip() != '').astype(float)
        is_verified = (filtered.get('classification_status', '') == 'verified').astype(float)
        filtered['completeness'] = has_website * 0.5 + is_verified * 0.5

    # -------------------------------------------------------------------------
    # MODE A: Surprise Me (Cross-Category Interleaving with Seeded Shuffle)
    # -------------------------------------------------------------------------
    if primary_vibe == "surprise_me":
        import random
        rng = random.Random(surprise_seed or 0)
        
        # Check active optional preferences for bonus scoring
        active_opts = [o for o in (optional_prefs or []) if o in SUPPORTED_OPTIONAL_PREFERENCES]
        verified_opts = [o for o in active_opts if o in ("house_music", "live_dj", "open_late", "lgbtq", "cheap_drinks", "no_cover", "young_crowd")]
        music_opts = [o for o in active_opts if o in ("house_music", "live_dj")]
        
        # Precompute optional matches
        opt_eval_dict = {}
        for idx, row in filtered.iterrows():
            evals = [_evaluate_optional_preference(row, o) for o in active_opts]
            opt_eval_dict[idx] = [ev for ev in evals if ev[0]]
            
        categories = sorted(filtered['primary_category'].dropna().unique())
        cat_buckets = {}
        for cat in categories:
            cat_df = filtered[filtered['primary_category'] == cat].copy()
            # Sort within category: curated first, completeness second, optional match third
            if verified_opts:
                cat_df['verified_count'] = [sum(1 for ev in opt_eval_dict.get(i, []) if any(m in ev[2] for m in ('House Music', 'Live DJ', 'Open Late', 'LGBTQ+', 'Cheap Drinks', 'No Cover', 'Young Crowd'))) for i in cat_df.index]
                cat_df['music_count'] = cat_df['verified_count']
                cat_df['opt_count'] = [len(opt_eval_dict.get(i, [])) for i in cat_df.index]
                cat_df_sorted = cat_df.sort_values(
                    by=['verified_count', 'curated_rank', 'opt_count', 'completeness', 'name'],
                    ascending=[False, False, False, False, True]
                )
            else:
                cat_df['opt_count'] = [len(opt_eval_dict.get(i, [])) for i in cat_df.index]
                cat_df_sorted = cat_df.sort_values(
                    by=['curated_rank', 'opt_count', 'completeness', 'name'],
                    ascending=[False, False, False, True]
                )
            indices = list(cat_df_sorted.index)
            # Shuffle within top tiers using seed to allow deterministic re-rolls
            if len(indices) > 1:
                # Keep top segment diverse: group into chunks and shuffle within chunks
                chunk_size = max(2, len(indices) // 3)
                top_chunk = indices[:chunk_size]
                rem_chunk = indices[chunk_size:]
                rng.shuffle(top_chunk)
                rng.shuffle(rem_chunk)
                indices = top_chunk + rem_chunk
            cat_buckets[cat] = indices

        # Seed-shuffled category order to vary which category is picked first
        cat_order = list(categories)
        rng.shuffle(cat_order)

        interleaved_indices = []
        max_bucket_len = max(len(b) for b in cat_buckets.values()) if cat_buckets else 0
        for r_idx in range(max_bucket_len):
            for cat in cat_order:
                if r_idx < len(cat_buckets[cat]):
                    interleaved_indices.append(cat_buckets[cat][r_idx])

        surprise_df = filtered.loc[interleaved_indices].copy()
        
        scores = []
        pcts = []
        explanations = []
        total_venues = len(surprise_df)
        
        for i, (idx, row) in enumerate(surprise_df.iterrows()):
            score = round(1.0 - (i / max(total_venues, 1)) * 0.5, 4)
            is_curated = bool(row.get('is_curated', False))
            matched_evals = opt_eval_dict.get(idx, [])
            
            if is_curated:
                base_expl = f"Curated surprise pick: {row['primary_category']} in {row['neighborhood']} with verified pricing."
            else:
                base_expl = f"Discovery surprise pick: {row['primary_category']} in {row['neighborhood']}, {row['borough']}."
                
            if matched_evals:
                opt_labels = [ev[2] for ev in matched_evals]
                base_expl += f" Features: {', '.join(opt_labels)}."
                
            if verified_opts:
                matched_opt_ids = [o for o in active_opts if check_optional_preference_match(row, o)]
                unmatched_verified = [SUPPORTED_OPTIONAL_PREFERENCES[o]['label'] for o in verified_opts if o not in matched_opt_ids]
                if unmatched_verified:
                    base_expl += f" (Note: Not verified for {' / '.join(unmatched_verified)})."
                
            scores.append(score)
            pcts.append(None)  # Surprise picks do not fabricate fixed percentage numbers
            explanations.append(base_expl)

        surprise_df['match_score'] = scores
        surprise_df['match_pct'] = pcts
        surprise_df['match_explanation'] = explanations
        return surprise_df

    # -------------------------------------------------------------------------
    # MODE B: Primary Vibe Matching (Phase 8B Continuous Affinity + Optional Prefs)
    # -------------------------------------------------------------------------
    if primary_vibe and primary_vibe in PRIMARY_VIBES:
        vibe_cfg = PRIMARY_VIBES[primary_vibe]
        target_vibes = vibe_cfg["target_vibes"]
        active_opts = [o for o in (optional_prefs or []) if o in SUPPORTED_OPTIONAL_PREFERENCES]
        verified_opts = [o for o in active_opts if o in ("house_music", "live_dj", "open_late", "lgbtq", "cheap_drinks", "no_cover", "young_crowd")]

        if 'primary_venue_identity' not in filtered.columns or f'vibe_affinity_{primary_vibe}' not in filtered.columns:
            filtered = vi.enrich_venue_intelligence(filtered)

        w_cfg = vi.DEFAULT_SCORING_WEIGHTS
        w_primary = float(w_cfg["primary_experience"])
        w_atmo = float(w_cfg["atmosphere_activities"])
        w_opt = float(w_cfg["optional_preferences"])
        base_weight_sum = (w_primary + w_atmo) or 1.0

        def score_primary_vibe_venue(row):
            venue_vibes = row['vibe_list'] if isinstance(row.get('vibe_list'), list) else [
                t.strip().lower() for t in str(row.get('vibe_tags', '')).split(',') if t.strip() and t.strip().lower() not in ('nan', 'none')
            ]
            cat = str(row.get('primary_category', ''))
            identity_label = str(row.get('primary_venue_identity_label', cat) or cat)
            identity_key = str(row.get('primary_venue_identity', 'unclassified_venue') or 'unclassified_venue')
            cadence = str(row.get('programming_cadence', 'unknown') or 'unknown')
            ev_conf = float(row.get('evidence_confidence', 0.0) or 0.0)
            sec_exps = row.get('secondary_experiences', [])
            if not isinstance(sec_exps, list):
                sec_exps = []

            affinity_100 = float(row.get(f'vibe_affinity_{primary_vibe}', 20.0) or 0.0)
            primary_affinity = min(1.0, max(0.0, affinity_100 / 100.0))
            atmo_score = min(1.0, max(0.0, float(row.get(f'atmo_score_{primary_vibe}', 0.25) or 0.0)))

            # Optional preferences evaluation
            opt_labels = []
            matched_opts = []
            verified_match_count = 0
            verified_freq_score = 0.0

            if active_opts:
                total_opt_weight = 0.0
                for o in active_opts:
                    m, w, lbl = _evaluate_optional_preference(row, o)
                    if m:
                        matched_opts.append(o)
                        total_opt_weight += w
                        opt_labels.append(lbl)
                        if o in verified_opts:
                            verified_match_count += 1
                            verified_freq_score += w
                opt_compat = total_opt_weight / len(active_opts)
                raw_continuous = w_primary * primary_affinity + w_atmo * atmo_score + w_opt * opt_compat
            else:
                opt_compat = 0.0
                raw_continuous = (w_primary / base_weight_sum) * primary_affinity + (w_atmo / base_weight_sum) * atmo_score

            # Determine match status without circular category-tag inflation
            has_vibe_metadata = len(venue_vibes) > 0
            non_circ_tags = row.get('non_circular_vibe_tags', [])
            if not isinstance(non_circ_tags, list):
                non_circ_tags = []
            matched_non_circ = [v for v in target_vibes if v in non_circ_tags]

            if has_vibe_metadata:
                if affinity_100 >= 44.0 or len(matched_non_circ) > 0 or (len(matched_opts) > 0 and affinity_100 >= 28.0):
                    match_status = "match"
                    total_score = round(min(1.0, max(0.0, raw_continuous)), 4)
                else:
                    match_status = "mismatch"
                    # Confirmed mismatches sit strictly below uncataloged baselines (0.22-0.38)
                    total_score = round(min(0.20, 0.04 + 0.16 * raw_continuous), 4)
            else:
                match_status = "unrecorded"
                if matched_opts:
                    total_score = round(min(0.68, 0.25 + 0.34 * opt_compat + 0.09 * raw_continuous), 4)
                else:
                    total_score = round(min(0.38, max(0.22, 0.22 + 0.15 * raw_continuous)), 4)

            # Build grounded explanation distinguishing primary identity vs secondary/event features
            opt_suffix = f" Also matches: {', '.join(opt_labels)}." if opt_labels else ""
            fallback_disclaimer = ""
            if verified_opts:
                unmatched_verified = [SUPPORTED_OPTIONAL_PREFERENCES[o]['label'] for o in verified_opts if o not in matched_opts]
                if unmatched_verified:
                    fallback_disclaimer = f" (Note: Not verified for {' / '.join(unmatched_verified)})"

            cadence_note = ""
            if cadence in ("weekend_only", "occasional") and primary_vibe == "dance_party":
                cadence_note = f" ({cadence.replace('_', ' ')} programming)"

            if match_status == "match":
                pct = int(round(min(1.0, total_score) * 100))
                if ev_conf >= 0.55:
                    explanation = (
                        f"Matches your {vibe_cfg['title']} vibe as a verified {identity_label}"
                        f"{cadence_note} in {row['neighborhood']}.{opt_suffix}{fallback_disclaimer}"
                    )
                else:
                    explanation = (
                        f"Aligns with your {vibe_cfg['title']} vibe ({identity_label}"
                        f"{cadence_note}) in {row['neighborhood']}.{opt_suffix}{fallback_disclaimer}"
                    )
            elif match_status == "unrecorded":
                pct = None
                explanation = f"{identity_label} in {row['neighborhood']}. Vibe profile not yet cataloged.{opt_suffix}{fallback_disclaimer}"
            else:
                pct = int(round(min(1.0, total_score) * 100)) if matched_opts else 0
                v_str = ", ".join(venue_vibes[:3])
                sec_hint = f" (secondary: {', '.join(s.replace('_', ' ') for s in sec_exps[:2])})" if sec_exps else ""
                explanation = (
                    f"Cataloged with {identity_label} vibes: [{v_str}]{sec_hint} "
                    f"in {row['neighborhood']}.{opt_suffix}{fallback_disclaimer}"
                )

            return total_score, pct, explanation, verified_match_count, verified_freq_score, len(matched_opts)

        eval_results = filtered.apply(score_primary_vibe_venue, axis=1)
        filtered['match_score'] = [r[0] for r in eval_results]
        filtered['match_pct'] = [r[1] for r in eval_results]
        filtered['match_explanation'] = [r[2] for r in eval_results]
        filtered['verified_match_count'] = [r[3] for r in eval_results]
        filtered['verified_freq_score'] = [r[4] for r in eval_results]
        filtered['opt_match_count'] = [r[5] for r in eval_results]
        filtered['music_match_count'] = filtered['verified_match_count']
        filtered['music_freq_score'] = filtered['verified_freq_score']

        # Rank primarily by experience suitability & optional preference compatibility;
        # evidence_confidence, completeness, curated_rank, and name only break comparable ties.
        if verified_opts:
            sorted_recs = filtered.sort_values(
                by=[
                    'verified_match_count',
                    'match_score',
                    'verified_freq_score',
                    'opt_match_count',
                    'evidence_confidence',
                    'completeness',
                    'curated_rank',
                    'name'
                ],
                ascending=[
                    False, False, False, False,
                    False, False, False, True
                ]
            )
        else:
            sorted_recs = filtered.sort_values(
                by=[
                    'match_score',
                    'evidence_confidence',
                    'completeness',
                    'curated_rank',
                    'name'
                ],
                ascending=[
                    False, False, False, False, True
                ]
            )
        return sorted_recs

    # -------------------------------------------------------------------------
    # MODE C: Backwards-Compatible Tag Checklist Matching (selected_vibes)
    # -------------------------------------------------------------------------
    target_vibes = [v.lower().strip() for v in (selected_vibes or []) if v]
    
    def score_venue(row):
        venue_vibes = row['vibe_list'] if isinstance(row.get('vibe_list'), list) else [
            t.strip().lower() for t in str(row.get('vibe_tags', '')).split(',') if t.strip() and t.strip().lower() not in ('nan', 'none')
        ]
        is_curated = bool(row.get('is_curated', False))
        
        if not target_vibes:
            # If no vibes selected: all venues match filter
            if is_curated:
                return 1.0, 100, f"Curated NYC nightlife destination with verified pricing in {row['neighborhood']}."
            else:
                return 1.0, 100, f"{row['primary_category']} in {row['neighborhood']}, {row['borough']}."

        has_vibe_metadata = len(venue_vibes) > 0
        if has_vibe_metadata:
            matched = [v for v in target_vibes if v in venue_vibes]
            match_count = len(matched)
            match_ratio = match_count / len(target_vibes)
            
            if match_count > 0:
                # Confirmed Match (relevance proportional to ratio of requested vibes satisfied)
                score = 0.50 + 0.50 * match_ratio
                pct = int(round(match_ratio * 100))
                matched_str = ", ".join(matched)
                explanation = f"Matches {match_count} of your vibe preferences: [{matched_str}] in {row['neighborhood']}."
                return score, pct, explanation
            else:
                # Confirmed Mismatch (venue has tags, but 0 match target)
                score = 0.10
                pct = 0
                v_str = ", ".join(venue_vibes[:3])
                explanation = f"Cataloged with {row['primary_category']} vibes: [{v_str}] in {row['neighborhood']}."
                return score, pct, explanation
        else:
            # Missing Information / Uncataloged Vibe (neutral baseline above confirmed mismatches)
            score = 0.40
            pct = 0
            explanation = f"{row['primary_category']} in {row['neighborhood']}. Vibe profile not yet cataloged."
            return score, pct, explanation

    scores_pcts_explanations = filtered.apply(score_venue, axis=1)
    filtered['match_score'] = [se[0] for se in scores_pcts_explanations]
    filtered['match_pct'] = [se[1] for se in scores_pcts_explanations]
    filtered['match_explanation'] = [se[2] for se in scores_pcts_explanations]

    # Sort by match score descending (primary), then curated status (secondary), then completeness, then name
    sorted_recs = filtered.sort_values(
        by=['match_score', 'curated_rank', 'completeness', 'name'],
        ascending=[False, False, False, True]
    )
    return sorted_recs

def get_neighborhood_summary(df, borough='All'):
    """Computes neighborhood statistics and cross-borough comparisons."""
    data = df.copy()
    if borough and borough != 'All':
        data = data[data['borough'] == borough]
        
    counts = data['neighborhood'].value_counts().reset_index()
    counts.columns = ['neighborhood', 'venue_count']
    
    # Top 15 neighborhoods
    top_neighborhoods = counts.head(15)
    
    # Category mix by top neighborhoods
    top_names = top_neighborhoods['neighborhood'].tolist()
    sub_df = data[data['neighborhood'].isin(top_names)]
    cat_mix = sub_df.groupby(['neighborhood', 'primary_category']).size().reset_index(name='count')
    
    # Borough comparison
    boro_summary = df.groupby(['borough', 'primary_category']).size().reset_index(name='count')
    
    return {
        'top_neighborhoods': top_neighborhoods,
        'cat_mix': cat_mix,
        'boro_summary': boro_summary
    }

def compute_map_framing(df, width=900, height=560, padding=0.18):
    """
    Viewport-aware Web Mercator camera calculation for MapLibre/Plotly maps.
    Calculates exact geographic center and zoom to fit all markers
    within the rendered map container dimensions with visual padding (18-20%).

    Guarantees:
    - 100% of visible markers fall strictly within the viewport.
    - Preserves neighborhood-level street context for single neighborhoods (e.g. Bushwick, East Village).
    - Preserves pinpoint centering for single venues (zoom 14.5).
    - Provides ~15-20% margin on all edges so markers never touch or clip beyond map borders.
    - Eliminates layout.map.bounds to prevent camera-state conflicts in MapLibre.
    """
    if df.empty or 'latitude' not in df.columns or 'longitude' not in df.columns:
        return {'lat': 40.728, 'lon': -73.920}, 10.0

    min_lat = float(df['latitude'].min())
    max_lat = float(df['latitude'].max())
    min_lon = float(df['longitude'].min())
    max_lon = float(df['longitude'].max())

    # Case A: Single venue or single pinpoint
    if len(df) == 1 or (abs(max_lat - min_lat) < 1e-5 and abs(max_lon - min_lon) < 1e-5):
        center = {'lat': float(round(min_lat, 5)), 'lon': float(round(min_lon, 5))}
        return center, 14.5

    # Effective pixel dimensions accounting for visual margin padding
    w_eff = width * (1.0 - 2.0 * padding)
    h_eff = height * (1.0 - 2.0 * padding)

    # Longitude to normalized X [0, 1]
    x_min = (min_lon + 180.0) / 360.0
    x_max = (max_lon + 180.0) / 360.0
    dx = max(x_max - x_min, 1e-6)

    # Latitude to normalized Y [0, 1] in Web Mercator
    def lat_to_y(lat):
        lat_rad = np.radians(np.clip(lat, -85.0511, 85.0511))
        return 0.5 - np.log(np.tan(np.pi / 4.0 + lat_rad / 2.0)) / (2.0 * np.pi)

    def y_to_lat(y):
        return np.degrees(2.0 * np.arctan(np.exp(np.pi * (1.0 - 2.0 * y))) - np.pi / 2.0)

    y_min = lat_to_y(max_lat)  # North (top of map) has smaller Y
    y_max = lat_to_y(min_lat)  # South (bottom of map) has larger Y
    dy = max(y_max - y_min, 1e-6)

    # Exact Mercator centroid (ensuring equal pixel padding on top and bottom)
    center_lon = (min_lon + max_lon) / 2.0
    y_center = (y_min + y_max) / 2.0
    center_lat = y_to_lat(y_center)

    # MapLibre tile size is 512px; at zoom z, world size is 512 * 2^z
    z_x = np.log2(w_eff / (512.0 * dx))
    z_y = np.log2(h_eff / (512.0 * dy))
    fit_zoom = min(z_x, z_y)

    num_neighs = df['neighborhood'].nunique() if 'neighborhood' in df.columns else 1

    # Single neighborhood or compact cluster: cap zoom at 14.2 to preserve neighborhood context
    if num_neighs == 1 or (max_lat - min_lat < 0.035 and max_lon - min_lon < 0.045):
        zoom = float(min(fit_zoom, 14.2))
    else:
        # Multi-neighborhood, borough-wide, or all-borough: use exact viewport fit
        zoom = float(fit_zoom)

    center = {'lat': float(round(center_lat, 5)), 'lon': float(round(center_lon, 5))}
    return center, round(zoom, 2)

