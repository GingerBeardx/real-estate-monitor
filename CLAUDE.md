# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Project Is

A personal real estate listing tracker for a REMAX agent. It monitors property listings on `luke.remaxofutah.com` (a private REMAX agent portal that requires authentication), tracks price/status changes, and sends daily email digests via Gmail.

## Running the Application

**One-click start (both servers):**
```
start.bat
```

**Backend only:**
```bash
cd backend
.venv/Scripts/activate
uvicorn main:app --reload --port 8000
```

**Frontend only:**
```bash
cd frontend
npm run dev       # http://localhost:5173
```

**Import CSVs into DB (one-time):**
```bash
cd backend && .venv/Scripts/python importer.py
```

**API docs:** http://localhost:8000/docs

## Architecture

Two-process app: a Python FastAPI backend and a Vite/React frontend. The frontend proxies all `/api/*` requests to the backend via `frontend/vite.config.ts`.

```
backend/             Python FastAPI (port 8000)
  main.py            App entry point; starts APScheduler in lifespan
  database.py        All SQLite access — single source of truth for queries
  scraper.py         Playwright scraper (headed/visible browser, session cookies)
  scheduler.py       Cron jobs: scrape every 12h, email digest at configurable hour
  email_service.py   Gmail SMTP digest sender
  importer.py        One-time CSV → SQLite migration script
  routes/
    properties.py    CRUD REST endpoints (/api/properties/...)
    scrape.py        Scrape trigger + email endpoints (/api/scrape/..., /api/test-email)
  .env               Gmail credentials + TZ + DIGEST_HOUR (must be filled in)
  session.json       Playwright browser cookies (auto-generated, gitignored)
  properties.db      SQLite database (gitignored)

frontend/src/
  services/api.ts    All fetch calls — single typed client for the backend
  components/
    PropertyList.tsx  Main view: filterable/sortable table, tabs (All/Viewed/Not Viewed)
    PropertyCard.tsx  Detail modal: view/edit all fields, mark as viewed, trigger scrape
    AddProperty.tsx   URL-input form → preview scrape → confirm save
    StatusBadge.tsx   Color-coded status pill (Active/Pending/Sold/Contingent)
```

## Database

SQLite at `backend/properties.db`. All queries in `database.py` use `?` parameterized statements — never string interpolation.

Two tables:
- `properties` — one row per listing; includes `viewed` flag, `visit_date`, `previous_price`/`previous_status` for change detection, and `price_per_sqft` (computed in Python as `price/sqft`)
- `change_log` — appended whenever a scrape detects a price or status change; drives the email digest

`bed/bath` is stored as separate `bedrooms` and `bathrooms` integer columns (parsed from the `2/1` format in the CSVs).

## Scraper Behavior (Important)

The target site (`luke.remaxofutah.com`) requires authentication. The scraper:
- Runs in **headed (visible) mode** — a real Chrome window opens
- Loads saved session cookies from `backend/session.json` on each run
- If it detects a login redirect, it pauses up to 5 minutes for the user to log in manually, then continues
- Saves updated cookies after a successful scrape

When modifying the scraper, keep it headed. Do not switch to `headless=True` — the site blocks headless requests. The `_extract_remax_portal` extractor uses regex against `page.inner_text("body")` rather than CSS selectors because the portal's class names are unstable.

## Scheduling

`scheduler.py` uses APScheduler's `BackgroundScheduler` started in FastAPI's `lifespan`. Two jobs:
- **`scrape_all`** — cron, fires at `DIGEST_HOUR` and `DIGEST_HOUR+12` (default 6 AM / 6 PM Mountain)
- **`daily_digest`** — cron, fires at `DIGEST_HOUR + 5 minutes`

Both hours are controlled by `.env` vars `TZ` and `DIGEST_HOUR`.

## Environment Variables (backend/.env)

```
GMAIL_USER=...            # Gmail address
GMAIL_APP_PASSWORD=...    # 16-char App Password (not the regular password)
RECIPIENT_EMAIL=...       # Where the digest goes
TZ=America/Denver         # Scheduler timezone
DIGEST_HOUR=6             # Hour for email + first scrape run (24h)
```

Gmail requires 2-Step Verification enabled, then an App Password generated at myaccount.google.com/apppasswords.

## Python Environment

Always use the virtual environment at `backend/.venv`:
```bash
backend/.venv/Scripts/activate     # Windows
backend/.venv/Scripts/pip install  # to add packages
```

Do not install packages into the global Python.
