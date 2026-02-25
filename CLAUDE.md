# BonkYank — CLAUDE.md

Developer reference for the BonkYank project. Keep this file up to date whenever architecture or conventions change.

---

## Project Overview

BonkYank is a local web game where users upload a photo, then click to shower it with love (hearts) or frustration (hammer bonks). Every interaction is recorded in SQLite for trend analysis.

**Active entry point:** `streamlit_app.py` (Streamlit edition)
**Legacy entry point:** `app.py` (original Flask-only edition, kept for reference)

---

## Running the App

```bash
# Primary — Streamlit UI
streamlit run streamlit_app.py

# If default port 8501 is taken
streamlit run streamlit_app.py --server.port 8502 --server.headless true

# Legacy Flask-only version
python app.py
```

The background Flask mini-API (port 5001) starts automatically on the first browser page visit via `@st.cache_resource`.

---

## Architecture

```
Browser (Streamlit iframe)
    │
    ├─ streamlit_app.py          # Streamlit page, layout, analytics widgets
    │      └─ components.html()  # Embeds self-contained game HTML/CSS/JS
    │
    └─ Background Flask thread (port 5001)
           ├─ GET  /uploads/<filename>      # Serves uploaded images
           ├─ POST /api/event               # Records love/bonk events to SQLite
           └─ POST /api/upload-hammer       # Saves custom hammer image
```

### Key design choices

| Concern | Decision |
|---|---|
| Game HTML embedding | Single `_GAME_HTML` triple-quoted string; **no f-string** (braces clash with CSS/JS). Uses `<<PLACEHOLDER>>` tokens replaced via `.replace()` at runtime. |
| Surrogate emoji fix | `_fix_surrogates(s)` merges lone surrogate pairs (U+D800–U+DFFF) into proper Unicode code points before passing HTML to `components.html()`. **Must not be removed** — Streamlit's iframe marshaller raises `UnicodeEncodeError` otherwise. |
| Background API lifecycle | `@st.cache_resource` on `_start_background_api()` ensures the Flask thread starts exactly once per Streamlit server process, surviving hot-reloads. |
| CORS | All `/api/*` and `/uploads/*` routes return `Access-Control-Allow-Origin: *` so the sandboxed iframe can reach the API. |
| Streamlit theme | Defined in `.streamlit/config.toml` — dark navy (`#1a1a2e`) with pink accent (`#ff6b9d`). |

---

## File Structure

```
bonkyank/
├── streamlit_app.py          # ← Primary app (Streamlit + embedded Flask API)
├── app.py                    # Legacy Flask-only version
├── events.db                 # SQLite database (auto-created on first run)
├── requirements.txt          # Python deps: flask, pillow
├── CLAUDE.md                 # This file
├── .streamlit/
│   └── config.toml           # Dark theme config
├── static/
│   ├── css/style.css         # Flask-version styles (not used by Streamlit)
│   ├── js/app.js             # Flask-version JS (not used by Streamlit)
│   └── uploads/              # Uploaded images served by background Flask API
└── templates/
    └── index.html            # Flask-version template (not used by Streamlit)
```

---

## Database

**File:** `events.db` (SQLite, auto-created)

```sql
CREATE TABLE IF NOT EXISTS events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT,          -- 'love' or 'hammer'
    image_name TEXT,          -- uploaded filename
    x_pos      REAL DEFAULT 0,
    y_pos      REAL DEFAULT 0,
    timestamp  DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

DB helpers in `streamlit_app.py`:
- `db_totals()` — all-time counts by event type
- `db_today()` — today's counts by event type
- `db_daily(n=7)` — per-day counts for the last N days (for the chart)
- `db_recent(n=25)` — latest N events for the activity log

---

## Background Flask Mini-API (port 5001)

| Route | Method | Purpose |
|---|---|---|
| `/uploads/<filename>` | GET | Serve images from `static/uploads/` |
| `/api/event` | POST / OPTIONS | Record a love or bonk event |
| `/api/upload-hammer` | POST / OPTIONS | Upload a custom hammer image |

Event payload (JSON):
```json
{ "type": "love", "image": "abc123.jpg", "x": 0.42, "y": 0.61 }
```

---

## Streamlit UI Structure

1. **Header** — title + subtitle markdown
2. **Upload screen** — `st.file_uploader` (shown only when no image is loaded)
3. **Game screen** — `components.html(game_html, height=640)` iframe + "Change Photo" button (shown only when image is loaded)
4. **Analytics** — `st.metric()` ×4 cols → Plotly grouped bar (7-day trend) → `st.dataframe` (recent events)

State keys in `st.session_state`:
- `image_url` — full URL for the loaded image (e.g. `http://localhost:5001/uploads/…`)
- `image_filename` — bare filename used in event records

---

## Game HTML / JS (inside `_GAME_HTML`)

All game logic lives inside the `_GAME_HTML` string in `streamlit_app.py`. It is fully self-contained (no external scripts).

### Placeholders injected by `build_game_html()`

| Token | Replaced with |
|---|---|
| `<<IMAGE_URL>>` | URL of the uploaded image |
| `<<IMAGE_FILE>>` | Bare filename for event payloads |
| `<<API_PORT>>` | Flask API port (default 5001) |

### JS features

| Function | Purpose |
|---|---|
| `paintBruise(x, y)` | 3-layer radial gradient bruise on canvas |
| `paintSplat(x, y)` | Brush splat on canvas |
| `showExpression(type, x, y)` | Random speech-bubble quip (17 love lines / 17 hammer lines) |
| `spawnBigHammer(x, y)` | 8rem 🔨 emoji or custom uploaded hammer image slams down |
| `spawnImpactStars(x, y)` | 5–9 scattered impact stars |
| `shakeArena()` | CSS `screenShake` animation via class toggle + reflow trick |
| `_fix_surrogates(s)` | **Python-side only** — merges surrogate pairs before HTML is passed to Streamlit |

### CSS animations

| Keyframe | Effect |
|---|---|
| `cartoonHammer` | Hammer enters upper-right at 2.8× scale, slams down with squash |
| `screenShake` | Arena shake on bonk |
| `bubblePop` | Expression bubble scale-in pop |
| `floatHeart` | Hearts float upward and fade |
| `crackFlash` | Brief white flash on hit |
| `starBurst` | Impact star scatter using `--dx`/`--dy` CSS custom properties |

---

## Dependencies

| Package | Version | Role |
|---|---|---|
| streamlit | 1.54.0 | UI framework |
| plotly | 6.5.2 | 7-day trend bar chart |
| flask | ≥2.3.0 | Background mini-API |
| pillow | ≥10.0.0 | Image handling |
| pandas | (bundled with streamlit) | Analytics dataframe |

Install:
```bash
pip install streamlit plotly flask pillow
```

---

## Known Issues / Gotchas

- **Surrogate emoji crash** — Python's `\uXXXX` string literal parser creates surrogate chars (U+D800–U+DFFF) for emoji sequences. `_fix_surrogates()` must be called in `build_game_html()` before passing to `components.html()`. Do not remove it.
- **Port conflicts** — If port 8501 is occupied by another Streamlit process, use `--server.port 8502`. The mini-API checks if port 5001 is already bound before starting a new thread.
- **Hot-reload** — Streamlit hot-reloads the script on save but `@st.cache_resource` prevents duplicate Flask threads.
- **SQLite concurrency** — Each API request opens its own connection. Fine for local single-user use; would need connection pooling for production.
