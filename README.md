# BonkYank 🔨❤️

A fun local web game where you upload someone's photo and shower it with love or frustration — every click recorded for trend analysis.

---

## What It Does

- **Upload** any photo (PNG, JPG, GIF, WEBP)
- **Love it** — click to scatter floating hearts with hilarious speech-bubble compliments
- **Bonk it** — hammer the photo with bruises, impact stars, screen shake, and snarky quips
- **Track it** — all events recorded in SQLite; live analytics with 7-day trend chart

---

## Technology Stack

| Layer | Technology | Version | Role |
|---|---|---|---|
| **UI Framework** | [Streamlit](https://streamlit.io) | 1.54.0 | Page layout, file upload, analytics widgets |
| **Game Engine** | HTML5 Canvas + Vanilla JS | — | Brush splats, bruises, animations, events |
| **Chart** | [Plotly](https://plotly.com/python/) | 6.5.2 | 7-day grouped bar chart |
| **Data table** | Pandas + Streamlit dataframe | — | Recent event activity log |
| **Mini API** | [Flask](https://flask.palletsprojects.com) | ≥ 2.3.0 | File serving + event recording (background thread) |
| **Database** | SQLite 3 | built-in | Persistent event storage |
| **Image handling** | [Pillow](https://pillow.readthedocs.io) | ≥ 10.0.0 | Upload validation |
| **Language** | Python | 3.12 | Backend + Streamlit app |
| **CSS animations** | Pure CSS keyframes | — | Hammer slam, screen shake, heart float, star burst |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        User's Browser                           │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                  Streamlit Page  :8502                   │   │
│  │                                                          │   │
│  │   ┌────────────┐   ┌──────────────────────────────────┐  │   │
│  │   │  File      │   │   components.html() iframe       │  │   │
│  │   │  Uploader  │   │                                  │  │   │
│  │   │  st.metric │   │   HTML + CSS + Vanilla JS        │  │   │
│  │   │  Plotly    │   │   ┌──────────┐  ┌─────────────┐  │  │   │
│  │   │  chart     │   │   │  Canvas  │  │  Animations │  │  │   │
│  │   │  Dataframe │   │   │  overlay │  │  Expressions│  │  │   │
│  │   └────────────┘   │   └──────────┘  └─────────────┘  │  │   │
│  │                    └──────────────┬───────────────────┘  │   │
│  └───────────────────────────────────│──────────────────────┘   │
│                                      │ fetch() / XHR             │
└──────────────────────────────────────│─────────────────────────-─┘
                                       │
              ┌────────────────────────▼────────────────────────┐
              │           Background Flask API  :5001            │
              │                                                  │
              │   GET  /uploads/<file>   →  serve image file     │
              │   POST /api/event        →  write to SQLite      │
              │   POST /api/upload-hammer→  save hammer image    │
              │                                                  │
              │   Started via @st.cache_resource (daemon thread) │
              └────────────────────────┬────────────────────────┘
                                       │
                          ┌────────────▼─────────────┐
                          │      SQLite (events.db)   │
                          │                           │
                          │  events table             │
                          │  ├─ event_type            │
                          │  ├─ image_name            │
                          │  ├─ x_pos / y_pos         │
                          │  └─ timestamp             │
                          └───────────────────────────┘
```

---

## User Flow

```
                           ┌─────────────┐
                           │    Start    │
                           └──────┬──────┘
                                  │
                                  ▼
                     ┌────────────────────────┐
                     │  Upload Screen         │
                     │  Drag & drop or        │
                     │  browse for a photo    │
                     └────────────┬───────────┘
                                  │  File selected
                                  ▼
                     ┌────────────────────────┐
                     │  Photo saved to disk   │
                     │  URL stored in session │
                     │  Page reruns           │
                     └────────────┬───────────┘
                                  │
                                  ▼
                     ┌────────────────────────┐
                     │  Game Screen (iframe)  │
                     │  Photo displayed in    │
                     │  arena                 │
                     └────────┬───────┬───────┘
                              │       │
               ───────────────┘       └───────────────
              │                                       │
              ▼                                       ▼
   ┌──────────────────────┐             ┌──────────────────────┐
   │   Click  ❤️  Love    │             │   Click  🔨  Bonk    │
   └──────────┬───────────┘             └──────────┬───────────┘
              │                                    │
              ▼                                    ▼
   ┌──────────────────────┐             ┌──────────────────────┐
   │ • Floating hearts    │             │ • Giant hammer slams │
   │ • Paint heart on     │             │ • Bruise on canvas   │
   │   canvas             │             │ • Brush splat        │
   │ • Random love quip   │             │ • Screen shake       │
   │   speech bubble      │             │ • Impact stars       │
   └──────────┬───────────┘             │ • Snarky quip bubble │
              │                         └──────────┬───────────┘
              └──────────────┬──────────────────────┘
                             │
                             ▼
                ┌────────────────────────┐
                │  POST /api/event       │
                │  { type, image, x, y } │
                │  → saved to SQLite     │
                └────────────┬───────────┘
                             │
                             ▼
                ┌────────────────────────┐
                │  Analytics (below game)│
                │  • Total love count    │
                │  • Total bonk count    │
                │  • Today's counts      │
                │  • 7-day trend chart   │
                │  • Recent event log    │
                └────────────────────────┘
```

---

## Project Structure

```
bonkyank/
├── streamlit_app.py        # Primary app — Streamlit UI + embedded Flask API
├── app.py                  # Legacy Flask-only version (reference)
├── events.db               # SQLite database (auto-created on first run)
├── requirements.txt        # Python dependencies
├── CLAUDE.md               # Developer reference (architecture, gotchas, conventions)
├── README.md               # This file
├── .streamlit/
│   └── config.toml         # Dark theme configuration
├── static/
│   ├── css/style.css       # Flask version styles
│   ├── js/app.js           # Flask version JavaScript
│   └── uploads/            # Uploaded images (served by background Flask API)
└── templates/
    └── index.html          # Flask version HTML template
```

---

## Quick Start

### 1. Install dependencies

```bash
pip install streamlit plotly flask pillow
```

### 2. Run the app

```bash
streamlit run streamlit_app.py
```

Open **http://localhost:8501** in your browser.

> If port 8501 is already in use:
> ```bash
> streamlit run streamlit_app.py --server.port 8502
> ```

### 3. Play

1. Upload any photo on the upload screen
2. Click **Love** then click on the photo to shower it with hearts
3. Click **Bonk** then click on the photo to hammer it
4. Scroll down to see live analytics and trend charts
5. Click **Change Photo** to start over with a new image

---

## Features

### Game
- **Two modes** — Love mode (pink) and Bonk mode (red/purple), toggled by buttons
- **Custom hammer** — upload your own hammer image via the side drawer
- **Bruises** — 3-layer radial gradient painted on canvas for every bonk
- **Hilarious expressions** — 17 love lines and 17 hammer lines chosen at random
- **Impact stars** — 5–9 scattered CSS stars on each bonk
- **Screen shake** — arena shakes on every hammer hit
- **Clear canvas** — reset all brush marks without changing the photo

### Analytics
- **4 live metrics** — total loves, total bonks, today's loves, today's bonks
- **7-day trend chart** — grouped bar chart (love vs bonk per day)
- **Recent event log** — last 25 events with type, image name, and timestamp

---

## Configuration

**`.streamlit/config.toml`**

```toml
[theme]
base                     = "dark"
backgroundColor          = "#1a1a2e"
secondaryBackgroundColor = "#16213e"
primaryColor             = "#ff6b9d"
textColor                = "#eaeaea"
font                     = "sans serif"
```

---

## API Reference

The background Flask API runs on **port 5001** and is started automatically.

| Endpoint | Method | Description |
|---|---|---|
| `/uploads/<filename>` | GET | Serve an uploaded image |
| `/api/event` | POST | Record a love or bonk event |
| `/api/upload-hammer` | POST | Upload a custom hammer image |

**Event payload:**
```json
{
  "type":  "love",
  "image": "abc123.jpg",
  "x":     0.42,
  "y":     0.61
}
```

---

## Changelog

| Version | Changes |
|---|---|
| **v3 — Streamlit** | Converted UI from Flask to Streamlit. Background Flask mini-API on port 5001. Plotly chart, `st.metric`, `st.dataframe`. Fixed `UnicodeEncodeError` with `_fix_surrogates()`. |
| **v2 — Analytics drawer** | Moved analytics into right-side slide-in panel with breadcrumb nav. Removed duplicate upload section after photo loads. Single-column layout. |
| **v1.1 — Enhancements** | Added bruises, hilarious speech-bubble expressions, right-side upload drawer, cartoony oversized hammer, custom hammer upload, impact stars, screen shake. |
| **v1.0 — Initial** | Flask app with photo upload, love/bonk events, brush splats on canvas, SQLite event recording, trend analytics page. |
