"""
One-time CSV importer.
Run from the backend/ directory:

    python importer.py

Imports both spreadsheets into the SQLite database.
Safe to run multiple times — duplicate URLs are skipped.
"""

import csv
import re
import sys
from pathlib import Path

# Make sure we can import database from this directory
sys.path.insert(0, str(Path(__file__).parent))

import database

CSV_DIR = Path(__file__).parent.parent
WATCHLIST_CSV = CSV_DIR / "Apartment Research - Condo_Townhomes.csv"
VIEWED_CSV = CSV_DIR / "Apartment Research - Viewed Homes.csv"


def _parse_price(text: str):
    if not text or text.strip() in ("-", "", "N/A"):
        return None
    cleaned = re.sub(r"[^\d.]", "", text.replace(",", ""))
    try:
        v = float(cleaned)
        return v if v > 0 else None
    except ValueError:
        return None


def _parse_sqft(text: str):
    if not text or text.strip() in ("-", "", "N/A"):
        return None
    cleaned = re.sub(r"[^\d]", "", text.replace(",", ""))
    try:
        v = int(cleaned)
        return v if v > 0 else None
    except ValueError:
        return None


def _parse_bed_bath(text: str):
    """Parse '2/1' → (2, 1). Returns (None, None) for missing/invalid."""
    if not text or text.strip() in ("-", "", "N/A"):
        return None, None
    nums = re.findall(r"\d+", text)
    beds = int(nums[0]) if len(nums) >= 1 else None
    baths = int(nums[1]) if len(nums) >= 2 else None
    return beds, baths


def _parse_hoa(text: str):
    if not text or text.strip() in ("-", "", "N/A"):
        return None
    cleaned = re.sub(r"[^\d.]", "", text.replace(",", ""))
    try:
        v = float(cleaned)
        return v if v > 0 else None
    except ValueError:
        return None


def import_watchlist():
    if not WATCHLIST_CSV.exists():
        print(f"  Watchlist CSV not found at {WATCHLIST_CSV}, skipping.")
        return 0

    inserted = 0
    skipped = 0

    with open(WATCHLIST_CSV, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            url = (row.get("Listing") or "").strip()
            if not url or url.startswith("http") is False:
                skipped += 1
                continue

            if database.get_property_by_url(url):
                print(f"  SKIP (already exists): {url[:60]}")
                skipped += 1
                continue

            beds, baths = _parse_bed_bath(row.get("Bed/Bath", ""))
            data = {
                "listing_url": url,
                "status": (row.get("Status") or "").strip() or None,
                "address": (row.get("Address") or "").strip() or None,
                "location": (row.get("Location") or "").strip() or None,
                "bedrooms": beds,
                "bathrooms": baths,
                "sqft": _parse_sqft(row.get("Sqft", "")),
                "price": _parse_price(row.get("Price", "")),
                "draws": (row.get("Draws") or "").strip() or None,
                "detractors": (row.get("Detractors") or "").strip() or None,
                "hoa_amount": _parse_hoa(row.get("HOA", "")),
                "viewed": 0,
            }
            database.insert_property(data)
            inserted += 1
            print(f"  ADDED: {data['address'] or url[:60]}")

    return inserted


def import_viewed():
    if not VIEWED_CSV.exists():
        print(f"  Viewed CSV not found at {VIEWED_CSV}, skipping.")
        return 0

    inserted = 0
    skipped = 0

    with open(VIEWED_CSV, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            url = (row.get("Listing") or "").strip()
            if not url or not url.startswith("http"):
                skipped += 1
                continue

            existing = database.get_property_by_url(url)
            beds, baths = _parse_bed_bath(row.get("Bed/Bath", ""))

            visit_raw = (row.get("Visited") or "").strip()
            # Normalize visit date — CSV uses formats like "3/21", "4/10"
            # Assume current year (2026) if no year given
            visit_date = None
            if visit_raw and visit_raw not in ("-", ""):
                parts = visit_raw.split("/")
                if len(parts) == 2:
                    try:
                        visit_date = f"2026-{int(parts[0]):02d}-{int(parts[1]):02d}"
                    except ValueError:
                        visit_date = visit_raw

            data = {
                "listing_url": url,
                "status": (row.get("Status") or "").strip() or None,
                "address": (row.get("Address") or "").strip() or None,
                "location": (row.get("Location") or "").strip() or None,
                "bedrooms": beds,
                "bathrooms": baths,
                "sqft": _parse_sqft(row.get("Sqft", "")),
                "price": _parse_price(row.get("Price", "")),
                "draws": (row.get("Draws") or "").strip() or None,
                "detractors": (row.get("Detractors") or "").strip() or None,
                "hoa_amount": _parse_hoa(row.get("HOA Amount", "")),
                "viewed": 1,
                "visit_date": visit_date,
                "overall_impressions": (row.get("Overall Impressions") or "").strip() or None,
            }

            if existing:
                # Update the existing record with viewed info
                database.update_property(
                    existing["id"],
                    {
                        "viewed": 1,
                        "visit_date": visit_date,
                        "overall_impressions": data["overall_impressions"],
                        "draws": data["draws"] or existing["draws"],
                        "detractors": data["detractors"] or existing["detractors"],
                        "hoa_amount": data["hoa_amount"] or existing["hoa_amount"],
                    },
                )
                print(f"  UPDATED (marked viewed): {data['address'] or url[:60]}")
            else:
                database.insert_property(data)
                inserted += 1
                print(f"  ADDED (viewed): {data['address'] or url[:60]}")

    return inserted


def main():
    database.init_db()
    print("Importing watchlist...")
    n1 = import_watchlist()
    print(f"  -> {n1} properties added from watchlist\n")

    print("Importing viewed homes...")
    n2 = import_viewed()
    print(f"  -> {n2} new properties added from viewed list\n")

    print(f"Import complete. Total new records: {n1 + n2}")


if __name__ == "__main__":
    main()
