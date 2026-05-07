"""
APScheduler configuration.
  - Scrapes all properties every 12 hours (at 06:00 and 18:00 local time).
  - Sends the daily email digest at 06:00 local time.

Both jobs run in the same process as the FastAPI app.
"""

import logging
import os

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

TZ = os.getenv("TZ", "America/Denver")
DIGEST_HOUR = int(os.getenv("DIGEST_HOUR", "8"))

# Scrape runs at DIGEST_HOUR and DIGEST_HOUR+12 (wraps around midnight)
SCRAPE_HOUR_2 = (DIGEST_HOUR + 12) % 24


def _run_scrape():
    logger.info("Scheduler: starting property scrape run")
    try:
        from scraper import scrape_all_properties

        scrape_all_properties()
        logger.info("Scheduler: scrape run completed")
    except Exception:
        logger.exception("Scheduler: scrape run failed")


def _run_digest():
    logger.info("Scheduler: sending daily digest")
    try:
        from database import get_recent_changes
        from email_service import send_digest

        changes = get_recent_changes(hours=24)
        send_digest(changes)
        logger.info("Scheduler: digest sent (%d changes)", len(changes))
    except Exception:
        logger.exception("Scheduler: digest send failed")


def create_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone=TZ)

    # Scrape every 12 hours
    scheduler.add_job(
        _run_scrape,
        trigger=CronTrigger(hour=f"{DIGEST_HOUR},{SCRAPE_HOUR_2}", minute=0, timezone=TZ),
        id="scrape_all",
        name="Scrape all properties",
        replace_existing=True,
    )

    # Daily email digest
    scheduler.add_job(
        _run_digest,
        trigger=CronTrigger(hour=DIGEST_HOUR, minute=10, timezone=TZ),
        id="daily_digest",
        name="Daily email digest",
        replace_existing=True,
    )

    return scheduler
