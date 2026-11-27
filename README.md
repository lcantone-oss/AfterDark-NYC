# AFTERDARK NYC 🌙
### Nightlife Intelligence & Verifiable Recommendation Dashboard

A comprehensive, interactive **Plotly Dash** analytics dashboard exploring the nightlife landscape of Manhattan, Brooklyn, and Queens. Built for a university Python data analytics presentation on November 30, 2026.

> **Technical Architecture Note**: Built strictly with **Plotly Dash** (not Streamlit) with a decoupled data access layer (`data_loader.py`) and a production WSGI entrypoint (`server = app.server`) ready for deployment on **Render**.

---

## 🎨 Design Theme & Visual Aesthetic

Inspired by contemporary cybersecurity and nightlife analytics command centers:
- **Near-Black Canvas**: `#0B0710`
- **Deep Purple Accents**: `#130E1D` & `#1A102A`
- **Vibrant Primary Violet**: `#A855F7`
- **Neon Highlights**: Electric Lime (`#A8FF60`), Cyber Magenta (`#EC4899`), Electric Cyan (`#06B6D4`), Sky Blue (`#38BDF8`)
- **Centerpiece**: High-contrast, dark-mode geospatial mapping powered by Carto Darkmatter
- **Navigation Dock**: Compact vertical icon sidebar with instantaneous view switching

---

## 🚀 Key Dashboard Views

### Page 1: Nightlife Overview
*Powered by the master cleaned dataset of **2,366 venues** across Manhattan, Brooklyn, and Queens.*
- **KPI Metrics (5 Cards)**: Total Filtered Venues, Manhattan Venues, Brooklyn Venues, Queens Venues, and Verified Metadata Percentage.
- **Geospatial Centerpiece**: High-density interactive dark tile map with custom hover tooltips showing venue names, categories, addresses, and neighborhoods across all three boroughs.
- **Cross-Filtering Analytics**:
  - Category breakdown horizontal bar chart.
  - Top nightlife neighborhoods bar chart.
  - **Bidirectional cross-filtering**: Clicking any bar automatically filters the map and metrics; a one-click reset restores the full view.
  - Granular dropdowns for Borough (Manhattan, Brooklyn, Queens), Category, Neighborhood, and free-text search.

### Page 2: Find Your Night (Recommendation Engine)
*Powered strictly by **175 evidence-supported venues** with authentic, crawled web metadata.*
- **Vibe Preference Matrix**: Multi-select pills for `dancing`, `high-energy`, `casual`, `intimate`, `upscale`, `live music`, `creative`, and `performances`.
- **One-Click Vibe Presets**:
  - 🔥 Dancing & Energy
  - 🍸 Intimate & Upscale
  - 🎸 Live Music & Arts
  - 🍺 Casual Night
- **Deterministic Match Engine**: Calculates match percentages based on authentic venue characteristics and generates natural-language explanations (e.g., *"Matches 2 of your vibe preferences: [dancing, live music] in Bushwick"*).
- **Responsive Venue Cards**: Display category badges, neighborhood tags, authentic website descriptions, vibe pills, and direct outbound links to official websites.
- **Interactive Recommended Map**: Visually plots matching venues across NYC nightlife corridors.
- **Methodological Integrity**: Budget tiers are transparently designated as `Unknown`—no fabricated prices, ratings, or artificial music genres.

### Page 3: Neighborhood Insights & Analytics
- **Spatial Clustering Analysis**: Ranked horizontal density chart of the top 15 nightlife corridors (East Village, Williamsburg, Bushwick, Greenwich Village, Lower East Side, Astoria, Sunnyside, Ridgewood, etc.).
- **Category Composition by Hub**: Stacked distribution highlighting the character of different hubs (e.g., East Village's pub density, Bushwick's dance/live music cluster, and Astoria's beer garden and traditional pub variety).
- **Three-Borough Comparison**: Grouped comparative bar chart analyzing venue type distributions across Manhattan, Brooklyn, and Queens.
- **Methodological Transparency Callout**: Clear academic breakdown of what the OpenStreetMap dataset can establish (physical geographic density, venue diversity) versus what it cannot establish without paid commercial APIs (real-time foot traffic, live wait times, cover charges).

---

## 📁 Project Structure

```text
AfterDark_NYC/
├── assets/
│   └── custom.css               # Dark theme, neon accents, card styles, responsive grid
├── data/
│   ├── raw/
│   │   ├── borough_boundaries.geojson      # Official NYC DCP administrative boundaries
│   │   ├── nyc_nightlife_raw.geojson       # Initial OSM download (Manhattan & Brooklyn)
│   │   ├── nyc_nightlife_expanded.geojson  # Expanded OSM download (2,395 features)
│   │   └── queens_nightlife_raw.geojson    # Queens OSM nightlife download (1,071 features)
│   └── processed/
│       ├── backup_pre_queens/              # Pre-Queens dataset backups
│       ├── nyc_nightlife_clean.csv         # 2,366 deduplicated clean venues (Manhattan, Brooklyn, Queens)
│       ├── nyc_nightlife_recommendations.csv # 175 evidence-supported recommendation venues
│       ├── classification_audit.csv        # 50 stratified audit records
│       └── crawled_web_meta.json           # Crawled official website metadata cache
├── scripts/
│   ├── clean_data.py            # Deduplication, spatial boundaries, and rule fixes
│   ├── merge_queens_to_clean.py # Spatial boundary filtering and Queens ingestion
│   ├── test_app_callbacks.py    # Unit test suite verifying all Dash callbacks
│   └── probe_server.py          # HTTP server test script
├── app.py                       # Main Plotly Dash application & WSGI server entrypoint
├── data_loader.py               # Data loading, scoring algorithms, and summary engine
├── requirements.txt             # Pinned project dependencies
├── .gitignore                   # Git ignore specifications
└── README.md                    # Project documentation
```

---

## 🛠️ Local Installation & Running

### 1. Environment Setup
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Run Locally
```bash
python app.py
```
Open **[http://127.0.0.1:8050](http://127.0.0.1:8050)** in your browser.

### 4. Fast-Testing Workflow

To ensure rapid iteration without running the 33-script historical test suite, use the targeted quick-test runner (`scripts/run_quick_tests.py`):

```bash
# 🎨 1. UI, CSS & Layout Changes (~8s)
# Use after modifying CSS rules, layout containers, tag chips, dropdowns, or card templates:
python scripts/run_quick_tests.py --ui

# 🪩 2. Recommendation & Scoring Changes (~14s)
# Use after modifying vibe affinities, category boosts, curated tie-breaking, or surprise logic:
python scripts/run_quick_tests.py --matching

# 🚀 3. Core Integration Regression Suite (~35s)
# Use before commits, PRs, milestones, or release checkpoints:
python scripts/run_quick_tests.py --core
```

Each suite starts with an instantaneous syntax and import validation check and halts immediately if any step fails.

---

## 🌐 Production Deployment (Render)

This application exposes `server = app.server` in `app.py`, making it compatible with Gunicorn on Render:

- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `gunicorn app:server`
- **Environment**: Python 3.10+

---

## 📜 Attribution & Data Sources

- **OpenStreetMap Contributors**: Geospatial venue features licensed under the Open Database License (ODbL).
- **NYC Department of City Planning (NYC DCP)**: Official New York City Borough Boundaries via NYC Open Data.
- **Venue Web Metadata**: Extracted from official venue websites and public meta descriptions.
