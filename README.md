# SpotKworb: Live Spotify & Kworb Stream Scraper

An advanced, real-time **Spotify and Kworb Scraper** and analytics engine built with Python, FastAPI, SQLite, and a modern dark-mode Glassmorphism Web Dashboard.

---

## ✨ Features

- **Kworb Daily & Weekly Charts**:
  - Live Spotify Top 200 tracks for **Global** and **40+ countries** (US, UK, Germany, Brazil, France, Canada, Japan, etc.).
  - Daily Streams, 7-Day streams, Total cumulative streams, peak ranks, days on chart, and rank movements (`▲ +3`, `▼ -2`, `★ NEW`, `=`).
- **Most Streamed Artists Leaderboard**:
  - All-time Spotify stream leaderboard (Drake, Taylor Swift, Bad Bunny, The Weeknd, etc.) with Total, Daily, Lead, Solo, and Feature streams.
- **Top Monthly Listeners**:
  - Live top artists ranked by Spotify monthly listeners with daily gains/losses and peak listeners.
- **Artist Discography Deep-Dive**:
  - Song-by-song breakdown of any artist's entire catalog with exact stream counts and daily streams.
- **Official Spotify Charts Integration**:
  - Direct scraping of official `charts.spotify.com` weekly charts (Top 50 Songs, Albums, Artists) without requiring user login.
- **Continuous Live Monitoring & Diff Engine**:
  - Background daemon that polls charts, calculates velocity, detects climbers & debuts, and broadcasts updates over **WebSockets**.
- **Historical Tracking with SQLite**:
  - Automatically records chart snapshots into a local SQLite database for historical velocity and trend analysis.
- **One-Click Exporting**:
  - Download full datasets to **CSV** or **JSON** instantly from the UI or CLI.
- **African Superstars & The 100M Streams Club**:
  - Dedicated African music intelligence module tracking exact live streams, daily streams, and 100M milestone tracks for Afrobeats & African artists (Wizkid, Burna Boy, Rema, Tems, Tyla, Asake, Ayra Starr, Davido, Omah Lay, CKay, Fireboy DML).
  - Historical Milestones Tracker:
    - **First African Artist to 100M & 1B Streams**: Wizkid (*"One Dance"*, 2016 - also the first song in Spotify history to hit 1 Billion).
    - **First Solo African Lead Track to 100M Streams**: Burna Boy (*"On The Low"*, 2020).
    - **First African Artist with 3 Albums over 100M each**: Burna Boy (*African Giant*, *Outside*, *Twice As Tall*).
    - **First Solo African Lead Song to 1 Billion Streams**: CKay (*"love nwantiti"*).
    - **Highest Streamed African Track in History**: Rema (*"Calm Down"* feat. Selena Gomez, ~2 Billion streams).
    - **First South African Solo 1B Track**: Tyla (*"Water"*, 1.5 Billion streams).
- **Playable Spotify Previews**:
  - In-app interactive player and cover art via Spotify oEmbed integration.

---

## 🚀 Quick Start

### 1. Requirements

- Python 3.10+
- Installed packages: `fastapi`, `uvicorn`, `rich`, `typer`, `pydantic`, `httpx`

```bash
pip install -r requirements.txt
```

### 2. Launch the Live Web Dashboard

Run the web server:

```bash
python main.py web
# or specify port:
python main.py web 8000
```

Open your browser at:
- **Web UI**: [http://localhost:8000](http://localhost:8000)
- **Interactive Swagger API Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 💻 CLI Commands

The CLI provides formatted tables, spinners, and live color badges:

### Daily Charts
```bash
# Global Daily Top 25
python cli.py daily --limit 25

# US Daily Chart
python cli.py daily --country us --limit 20

# UK Daily Chart (fresh scrape without cache)
python cli.py daily --country uk --fresh
```

### Weekly Charts
```bash
python cli.py weekly --country global --limit 20
```

### Most Streamed Artists
```bash
python cli.py artists --limit 20
```

### Monthly Listeners
```bash
python cli.py listeners --limit 20
```

### Artist Discography Deep-Dive
```bash
# Drake's full streaming discography (Spotify ID: 3TVXtAsR1Inumwj472S9r4)
python cli.py artist 3TVXtAsR1Inumwj472S9r4

# Taylor Swift (Spotify ID: 06HL4z0CvFAxyc27GXpf02)
python cli.py artist 06HL4z0CvFAxyc27GXpf02
```

### Track Country Breakdown
```bash
python cli.py track 2sFepQNyl1WjpROruP8bJ0
```

### Official Spotify Public Charts
```bash
python cli.py spotify-charts
```

### Live Background Monitor Ticker
```bash
# Continuous live chart watcher (checks every 60 seconds)
python cli.py monitor --country global --interval 60
```

### Data Export (CSV & JSON)
```bash
# Export global daily chart to CSV
python cli.py export --type daily --country global --format csv --output global_daily.csv

# Export top artists to JSON
python cli.py export --type artists --format json --output top_artists.json
```

---

## 📡 REST API Reference

| Endpoint | Method | Description |
|---|---|---|
| `/api/charts/daily` | `GET` | Spotify Daily Chart (params: `country`, `fresh`) |
| `/api/charts/weekly` | `GET` | Spotify Weekly Chart (params: `country`, `fresh`) |
| `/api/charts/spotify-official` | `GET` | Official Spotify Weekly Charts (Songs, Albums, Artists) |
| `/api/artists/top-streamed` | `GET` | Most streamed artists leaderboard (param: `limit`) |
| `/api/artists/monthly-listeners` | `GET` | Monthly listeners ranking (param: `limit`) |
| `/api/artist/{artist_id}` | `GET` | Artist discography song-by-song stream counts |
| `/api/track/{track_id}` | `GET` | Track country breakdown + Spotify oEmbed preview |
| `/api/history/track/{track_id}`| `GET` | SQLite historical stream trajectory for a track |
| `/api/countries` | `GET` | List of supported countries and flag icons |
| `/api/live/status` | `GET` | Status of live background monitor & recent events |
| `/api/live/poll` | `POST` | Trigger an on-demand live poll for chart diffs |
| `/api/export/{csv\|json}` | `GET` | Download dataset (params: `type`, `country`) |
| `/ws/live` | `WebSocket` | Real-time WebSocket event stream for live updates |

---

## 📂 Project Structure

```
c:\all my startup\mama/
├── .env.example              # Configuration template
├── README.md                 # Documentation
├── requirements.txt          # Python dependencies
├── cli.py                    # Rich interactive terminal interface
├── main.py                   # Master entrypoint (web / cli / monitor)
├── scraper/
│   ├── __init__.py           # Package exports
│   ├── config.py             # Base URLs, country mappings, cache settings
│   ├── models.py             # Pydantic data schemas
│   ├── utils.py              # Parsing, number formatting, HTML parser
│   ├── kworb_scraper.py      # Kworb daily, weekly, artist & track scrapers
│   ├── spotify_scraper.py    # Official Spotify charts & oEmbed metadata
│   ├── storage.py            # SQLite historical persistence & CSV/JSON export
│   └── live_monitor.py       # Live polling & diff detection daemon
├── api/
│   ├── __init__.py
│   └── app.py                # FastAPI REST API + WebSockets + Static file serving
├── static/
│   ├── index.html            # Dark-mode Glassmorphism Web Dashboard
│   ├── app.js                # Frontend client logic & live polling
│   └── style.css             # Polished CSS styles, badges, and animations
└── tests/
    └── test_scraper.py       # Unit and integration test suite
```

---

## 🛡️ License

MIT License. Educational and analytical use. Data aggregated from public Kworb.net and Spotify public endpoints.

