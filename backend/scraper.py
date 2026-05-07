"""
Scraper coordinator — launches scrape_worker.py as a subprocess for each URL.

Running the browser in a separate process (rather than a thread) guarantees
a visible Chrome window on Windows regardless of the parent server's event
loop or thread context.
"""

import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

WORKER = Path(__file__).parent / "scrape_worker.py"
PYTHON = Path(__file__).parent / ".venv" / "Scripts" / "python.exe"


def scrape_listing(url: str) -> dict:
    """
    Launch scrape_worker.py as a subprocess, passing the URL as an argument.
    The worker opens a visible Chrome window, scrapes the page, and returns
    results as JSON on stdout. Blocks until the browser closes.
    """
    try:
        result = subprocess.run(
            [str(PYTHON), str(WORKER), url],
            stdout=subprocess.PIPE,  # Capture JSON result
            stderr=None,             # Let instructions print to the backend terminal
            text=True,
            timeout=360,  # 6-minute hard timeout (covers the 5-min login wait)
        )

        if result.returncode != 0 and not result.stdout.strip():
            return {
                "last_checked": datetime.now(timezone.utc).isoformat(),
                "scrape_error": "Worker process failed (check backend terminal for details)",
            }

        return json.loads(result.stdout.strip())

    except subprocess.TimeoutExpired:
        return {
            "last_checked": datetime.now(timezone.utc).isoformat(),
            "scrape_error": "Scrape timed out after 6 minutes",
        }
    except json.JSONDecodeError as e:
        return {
            "last_checked": datetime.now(timezone.utc).isoformat(),
            "scrape_error": f"Worker returned invalid JSON: {e}",
        }
    except Exception as e:
        return {
            "last_checked": datetime.now(timezone.utc).isoformat(),
            "scrape_error": str(e)[:200],
        }


def scrape_all_properties():
    """Scrape every property in the DB and persist changes. Blocking."""
    from database import get_all_properties, update_scraped_data

    properties = get_all_properties()
    for prop in properties:
        if (prop.get("status") or "").lower() == "sold":
            continue
        label = prop["address"] or prop["listing_url"][:60]
        print(f"  Scraping: {label}")
        try:
            scraped = scrape_listing(prop["listing_url"])
            update_scraped_data(prop["id"], scraped)
            if scraped.get("scrape_error"):
                print(f"    Error: {scraped['scrape_error']}")
            else:
                print(f"    OK — status={scraped.get('status')}, price={scraped.get('price')}")
        except Exception as e:
            update_scraped_data(
                prop["id"],
                {
                    "last_checked": datetime.now(timezone.utc).isoformat(),
                    "scrape_error": str(e)[:200],
                },
            )
        time.sleep(2)
