# Real Estate Monitor

A personal property listing tracker built for a REMAX agent. Monitors listings on the private REMAX agent portal (`luke.remaxofutah.com`), tracks price and status changes over time, and sends a daily email digest via Gmail.

## Features

- Add listings by URL — the app scrapes address, price, status, sqft, bed/bath automatically
- Filterable table with tabs: All / Active / Not Viewed / Viewed
- Change tracking: every price or status change is logged
- Twice-daily automated scrapes (6 AM and 6 PM Mountain by default)
- Daily email digest summarizing all changes in the past 24 hours
- Detail modal per property with draws, detractors, HOA, visit notes, and impressions

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.11 + FastAPI |
| Database | SQLite |
| Frontend | React 18 + Vite + TypeScript + Tailwind CSS |
| Scraping | Playwright (headed Chrome) |
| Scheduling | APScheduler |
| Email | Gmail SMTP (port 587 + STARTTLS) |

## Setup

### Prerequisites

- Python 3.11+
- Node.js 18+
- A Gmail account with [2-Step Verification](https://myaccount.google.com/security) enabled

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

Create `backend/.env`:

```
GMAIL_USER=you@gmail.com
GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx   # 16-char App Password from myaccount.google.com/apppasswords
RECIPIENT_EMAIL=you@gmail.com
TZ=America/Denver
DIGEST_HOUR=6
```

### Frontend

```bash
cd frontend
npm install
```

## Running

**One-click (both servers):**

```
start.bat
```

**Or separately:**

```bash
# Backend (port 8000)
cd backend && .venv\Scripts\activate && uvicorn main:app --reload --port 8000

# Frontend (port 5173)
cd frontend && npm run dev
```

Open [http://localhost:5173](http://localhost:5173). API docs at [http://localhost:8000/docs](http://localhost:8000/docs).

## Scraper Notes

The target site is a JavaScript-rendered React app that requires an authenticated session. The scraper runs in **headed (visible) mode** — a real Chrome window opens for every scrape. It loads saved session cookies from `backend/session.json`.

If a listing URL has expired (the page renders no meaningful content), the scraper copies the URL to your clipboard, prints instructions in the backend terminal, and waits up to 10 minutes for you to paste a fresh URL into the browser. The new URL is automatically saved back to the database.

Do not switch the scraper to headless mode — the portal actively blocks headless requests.

## Importing Existing Data

A one-time CSV import script is included:

```bash
cd backend && .venv\Scripts\python importer.py
```

Expects `Apartment Research - Condo_Townhomes.csv` and `Apartment Research - Viewed Homes.csv` in the project root. Parses `Bed/Bath` (e.g. `2/1`) into separate integer columns and strips `$` and commas from price/HOA fields.

## Scheduling

Jobs are configured in `backend/scheduler.py` and run inside the FastAPI process:

| Job | Schedule |
|-----|----------|
| Scrape all properties | `DIGEST_HOUR` and `DIGEST_HOUR + 12` |
| Send email digest | `DIGEST_HOUR + 5 minutes` |

Change `DIGEST_HOUR` in `.env` to shift both jobs (24-hour format).

## Ignored Files

`backend/.env`, `backend/properties.db`, and `backend/session.json` should be gitignored — they contain credentials and local state.
