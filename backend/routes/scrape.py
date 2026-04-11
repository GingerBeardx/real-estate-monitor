import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel

logger = logging.getLogger(__name__)

import database
from scraper import scrape_listing, scrape_all_properties
from email_service import send_test_email, send_digest

router = APIRouter(prefix="/api", tags=["scrape"])

# Single-worker executor: scrapes run one at a time (browser windows stay sane)
_executor = ThreadPoolExecutor(max_workers=1)


class ScrapeUrlBody(BaseModel):
    url: str


@router.post("/scrape/preview")
async def preview_scrape(body: ScrapeUrlBody):
    """
    Scrape a URL and return extracted data WITHOUT saving to the database.
    Used by the 'Add property' flow to show a preview before saving.
    """
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(_executor, scrape_listing, body.url)
    return result


@router.post("/scrape/{property_id}")
async def scrape_one(property_id: int, background_tasks: BackgroundTasks):
    """Trigger a scrape for a single property (runs in background)."""
    prop = database.get_property(property_id)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    def _run():
        scraped = scrape_listing(prop["listing_url"])
        database.update_scraped_data(property_id, scraped)

    background_tasks.add_task(lambda: _executor.submit(_run).result())
    return {"message": "Scrape started", "property_id": property_id}


@router.post("/scrape/all/run")
async def scrape_all(background_tasks: BackgroundTasks):
    """Trigger a scrape of all properties in the background."""
    background_tasks.add_task(lambda: _executor.submit(scrape_all_properties).result())
    return {"message": "Scrape of all properties started"}


@router.post("/test-email")
def test_email():
    """Send a test email to verify Gmail SMTP configuration."""
    try:
        send_test_email()
        return {"message": "Test email sent successfully"}
    except Exception as e:
        logger.exception("test-email failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/send-digest")
def trigger_digest():
    """Manually trigger the daily digest email."""
    try:
        changes = database.get_recent_changes(hours=24)
        send_digest(changes)
        return {"message": f"Digest sent with {len(changes)} change(s)"}
    except Exception as e:
        logger.exception("send-digest failed")
        raise HTTPException(status_code=500, detail=str(e))
