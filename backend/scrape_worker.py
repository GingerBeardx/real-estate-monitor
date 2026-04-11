"""
Standalone scrape worker — launched as a subprocess by scraper.py.

Usage:
    python scrape_worker.py <url>

Prints a single JSON object to stdout on completion.
Status/instructions are printed to stderr (visible in the backend terminal).

Flow:
  1. Open a visible Chrome window and navigate to the listing URL.
  2. Wait up to 10 seconds for the page to render meaningful content.
  3. If content loads (body text > 100 chars) → scrape immediately. No login needed.
  4. If content stays empty (expired/invalid key) → copy URL to clipboard, print
     instructions in the backend terminal, and wait for the user to paste a fresh
     URL and navigate to the listing. Scraping resumes automatically once the
     page shows real content.
"""

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

SESSION_FILE = Path(__file__).parent / "session.json"

# How long to wait for the user to provide a fresh URL (10 minutes)
MANUAL_TIMEOUT_MS = 10 * 60 * 1000

# Minimum body text length to consider a page successfully loaded
MIN_CONTENT_LENGTH = 100


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_price(text: str):
    if not text:
        return None
    cleaned = re.sub(r"[^\d.]", "", text.replace(",", ""))
    try:
        v = float(cleaned)
        return v if v > 0 else None
    except ValueError:
        return None


def _parse_sqft(text: str):
    if not text:
        return None
    cleaned = re.sub(r"[^\d]", "", text.replace(",", ""))
    try:
        v = int(cleaned)
        return v if v > 0 else None
    except ValueError:
        return None


def _copy_to_clipboard(text: str):
    try:
        subprocess.run("clip", input=text, text=True, shell=True, check=True)
    except Exception:
        pass


def _load_cookies(context):
    if SESSION_FILE.exists():
        try:
            cookies = json.loads(SESSION_FILE.read_text())
            context.add_cookies(cookies)
        except Exception:
            pass


def _save_cookies(context):
    try:
        cookies = context.cookies()
        SESSION_FILE.write_text(json.dumps(cookies, indent=2))
    except Exception:
        pass


def _page_has_content(page) -> bool:
    """Return True if the page has rendered meaningful listing content."""
    try:
        text = page.inner_text("body")
        return len(text.strip()) >= MIN_CONTENT_LENGTH
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Extractors
# ---------------------------------------------------------------------------

def _extract_remax_portal(page) -> dict:
    data = {}
    body = page.inner_text("body")

    # Price
    price_match = re.search(r"\$([\d,]+)", body)
    if price_match:
        data["price"] = _parse_price(price_match.group(1))

    # Status
    for s in ("Active", "Pending", "Sold", "Contingent", "Inactive", "Off Market", "Closed"):
        if re.search(rf"\b{s}\b", body, re.I):
            data["status"] = s
            break

    # Address + location: anchor on the 'City, ST 84123' line — the street
    # address is always the non-empty line immediately before it.
    # This is robust to extra lines (e.g. '99% Match') inserted between
    # the status badge and the address on AI-search URLs.
    loc_match = re.search(r"([A-Za-z][A-Za-z\s]+),\s*([A-Z]{2})\s+\d{5}", body)
    if loc_match:
        city = loc_match.group(1).strip()
        state = loc_match.group(2).strip()
        data["location"] = f"{city}, {state}"
        # Walk back through the lines before the city/state to find the street
        preceding_lines = [l.strip() for l in body[: loc_match.start()].splitlines() if l.strip()]
        if preceding_lines:
            street = preceding_lines[-1].rstrip(",").strip()
            # Portal formats unit numbers as '# #6' — normalize to '#6'
            street = re.sub(r"#\s+#", "#", street)
            data["address"] = street

    # Sqft
    sqft_match = re.search(r"([\d,]+)\s*(?:sq\.?\s*ft|sqft|square\s*feet)", body, re.I)
    if sqft_match:
        data["sqft"] = _parse_sqft(sqft_match.group(1))

    # Beds / baths
    bb_match = re.search(r"(\d+)\s*(?:bed|bd).*?(\d+)\s*(?:bath|ba)", body, re.I)
    if bb_match:
        data["bedrooms"] = int(bb_match.group(1))
        data["bathrooms"] = int(bb_match.group(2))

    return data


def _extract_generic(page) -> dict:
    data = {}
    try:
        body = page.inner_text("body")

        price_match = re.search(r"\$([\d,]+)", body)
        if price_match:
            data["price"] = _parse_price(price_match.group(1))

        sqft_match = re.search(r"([\d,]+)\s*(?:sq\.?\s*ft|sqft|square\s*feet)", body, re.I)
        if sqft_match:
            data["sqft"] = _parse_sqft(sqft_match.group(1))

        for s in ("Active", "Pending", "Sold", "Contingent", "Off Market", "Closed"):
            if re.search(rf"\b{s}\b", body, re.I):
                data["status"] = s
                break

        bb_match = re.search(r"(\d+)\s*(?:bed|bd).*?(\d+)\s*(?:bath|ba)", body, re.I)
        if bb_match:
            data["bedrooms"] = int(bb_match.group(1))
            data["bathrooms"] = int(bb_match.group(2))

        for selector in ("h1", "[class*='address']"):
            el = page.query_selector(selector)
            if el:
                text = el.inner_text().strip()
                if text and len(text) < 120:
                    data["address"] = text
                    break
    except Exception:
        pass
    return data


_EXTRACTORS = {
    "remaxofutah.com": _extract_remax_portal,
    "remax.com": _extract_remax_portal,
}


def _pick_extractor(url: str):
    host = urlparse(url).netloc.lower().lstrip("www.")
    for domain, fn in _EXTRACTORS.items():
        if domain in host:
            return fn
    return _extract_generic


# ---------------------------------------------------------------------------
# Main scrape logic
# ---------------------------------------------------------------------------

def run(url: str) -> dict:
    result = {
        "last_checked": datetime.now(timezone.utc).isoformat(),
        "scrape_error": None,
    }

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                headless=False,
                args=["--start-maximized"],
            )
            context = browser.new_context(
                viewport=None,
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
            )

            _load_cookies(context)
            page = context.new_page()

            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30_000)

                # Wait up to 10 seconds for the React app to render content
                try:
                    page.wait_for_function(
                        f"document.body.innerText.trim().length >= {MIN_CONTENT_LENGTH}",
                        timeout=10_000,
                    )
                except PWTimeout:
                    pass  # Will check below and prompt if needed

                if not _page_has_content(page):
                    # Link is expired or invalid — prompt for fresh URL
                    _copy_to_clipboard(url)
                    print("", file=sys.stderr)
                    print("=" * 60, file=sys.stderr)
                    print("  LINK EXPIRED — ACTION REQUIRED", file=sys.stderr)
                    print("  The listing URL has been copied to your clipboard.", file=sys.stderr)
                    print("  Open a browser, log in to REMAX, find this listing,", file=sys.stderr)
                    print("  and paste the fresh URL into the browser address bar.", file=sys.stderr)
                    print("  The scraper will continue once the page loads.", file=sys.stderr)
                    print("=" * 60, file=sys.stderr)
                    print("", file=sys.stderr)

                    # Wait until the page renders real content (user navigated to fresh URL)
                    try:
                        page.wait_for_function(
                            f"document.body.innerText.trim().length >= {MIN_CONTENT_LENGTH}",
                            timeout=MANUAL_TIMEOUT_MS,
                        )
                    except PWTimeout:
                        result["scrape_error"] = "Timed out waiting for valid listing page (10 minutes)"
                        browser.close()
                        return result

                    # Save the new working URL so future updates can use it
                    result["listing_url"] = page.url
                    print(f"  Page loaded. New URL: {page.url}", file=sys.stderr)

                # Small extra wait for any deferred content to settle
                page.wait_for_timeout(1000)

                extractor = _pick_extractor(url)
                scraped = extractor(page)
                result.update(scraped)

                _save_cookies(context)

            except PWTimeout:
                result["scrape_error"] = "Timeout loading page"
            except Exception as e:
                result["scrape_error"] = str(e)[:200]
            finally:
                browser.close()

    except Exception as e:
        result["scrape_error"] = f"Browser launch failed: {str(e)[:200]}"

    return result


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"scrape_error": "No URL provided"}))
        sys.exit(1)

    result = run(sys.argv[1])
    print(json.dumps(result))
