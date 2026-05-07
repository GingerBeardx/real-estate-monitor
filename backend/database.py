import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).parent / "properties.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS properties (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    listing_url     TEXT NOT NULL UNIQUE,
    status          TEXT,
    address         TEXT,
    location        TEXT,
    bedrooms        INTEGER,
    bathrooms       INTEGER,
    sqft            INTEGER,
    price           REAL,
    price_per_sqft  REAL,
    draws           TEXT,
    detractors      TEXT,
    hoa_amount      REAL,
    viewed          INTEGER DEFAULT 0,
    favorite        INTEGER DEFAULT 0,
    visit_date      TEXT,
    overall_impressions TEXT,
    previous_price  REAL,
    previous_status TEXT,
    last_checked    TEXT,
    scrape_error    TEXT,
    created_at      TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS change_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    property_id INTEGER NOT NULL REFERENCES properties(id),
    field       TEXT NOT NULL,
    old_value   TEXT,
    new_value   TEXT,
    changed_at  TEXT DEFAULT (datetime('now'))
);
"""


def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        # Migrate existing DBs that predate the favorite column
        try:
            conn.execute("ALTER TABLE properties ADD COLUMN favorite INTEGER DEFAULT 0")
        except Exception:
            pass  # Column already exists


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _compute_ppsf(price, sqft):
    if price and sqft and sqft > 0:
        return round(price / sqft, 2)
    return None


def get_all_properties():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM properties ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_property(property_id: int):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM properties WHERE id = ?", (property_id,)
        ).fetchone()
    return dict(row) if row else None


def get_property_by_url(url: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM properties WHERE listing_url = ?", (url,)
        ).fetchone()
    return dict(row) if row else None


def insert_property(data: dict) -> int:
    price = data.get("price")
    sqft = data.get("sqft")
    ppsf = _compute_ppsf(price, sqft)

    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO properties (
                listing_url, status, address, location,
                bedrooms, bathrooms, sqft, price, price_per_sqft,
                draws, detractors, hoa_amount,
                viewed, visit_date, overall_impressions,
                previous_price, previous_status, last_checked, scrape_error
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data.get("listing_url"),
                data.get("status"),
                data.get("address"),
                data.get("location"),
                data.get("bedrooms"),
                data.get("bathrooms"),
                sqft,
                price,
                ppsf,
                data.get("draws"),
                data.get("detractors"),
                data.get("hoa_amount"),
                int(data.get("viewed", 0)),
                data.get("visit_date"),
                data.get("overall_impressions"),
                price,
                data.get("status"),
                data.get("last_checked"),
                data.get("scrape_error"),
            ),
        )
        return cur.lastrowid


def update_property(property_id: int, data: dict):
    """Update editable fields (draws, detractors, hoa, viewed, impressions, visit_date)."""
    price = data.get("price")
    sqft = data.get("sqft")
    ppsf = _compute_ppsf(price, sqft) if (price or sqft) else None

    fields = []
    values = []

    simple_fields = [
        "status", "address", "location", "bedrooms", "bathrooms",
        "sqft", "price", "draws", "detractors", "hoa_amount",
        "viewed", "favorite", "visit_date", "overall_impressions",
    ]
    for f in simple_fields:
        if f in data:
            fields.append(f"{f} = ?")
            values.append(data[f])

    if ppsf is not None:
        fields.append("price_per_sqft = ?")
        values.append(ppsf)
    elif "price" in data or "sqft" in data:
        # Recalculate with existing values if only one changed
        with get_conn() as conn:
            row = conn.execute(
                "SELECT price, sqft FROM properties WHERE id = ?", (property_id,)
            ).fetchone()
        if row:
            ep = data.get("price", row["price"])
            es = data.get("sqft", row["sqft"])
            new_ppsf = _compute_ppsf(ep, es)
            fields.append("price_per_sqft = ?")
            values.append(new_ppsf)

    if not fields:
        return

    values.append(property_id)
    with get_conn() as conn:
        conn.execute(
            f"UPDATE properties SET {', '.join(fields)} WHERE id = ?", values
        )


def update_scraped_data(property_id: int, scraped: dict):
    """Apply scrape results, detect changes, write change_log entries."""
    with get_conn() as conn:
        current = conn.execute(
            "SELECT price, status FROM properties WHERE id = ?", (property_id,)
        ).fetchone()

        if not current:
            return

        new_price = scraped.get("price")
        new_status = scraped.get("status")
        ppsf = _compute_ppsf(new_price, scraped.get("sqft"))

        changes = []
        if new_price is not None and current["price"] != new_price:
            changes.append(("price", str(current["price"]), str(new_price)))
        if new_status and current["status"] != new_status:
            changes.append(("status", current["status"], new_status))

        fields = ["last_checked = ?", "scrape_error = ?"]
        values = [scraped.get("last_checked"), scraped.get("scrape_error")]

        if new_price is not None:
            fields += ["previous_price = price", "price = ?"]
            values.append(new_price)
            if ppsf is not None:
                fields.append("price_per_sqft = ?")
                values.append(ppsf)

        if new_status:
            fields += ["previous_status = status", "status = ?"]
            values.append(new_status)

        for f in ["address", "location", "bedrooms", "bathrooms", "sqft"]:
            if f in scraped and scraped[f] is not None:
                fields.append(f"{f} = ?")
                values.append(scraped[f])

        # If the worker navigated to a fresh URL (expired key replaced), save it
        if scraped.get("listing_url"):
            fields.append("listing_url = ?")
            values.append(scraped["listing_url"])

        values.append(property_id)
        conn.execute(
            f"UPDATE properties SET {', '.join(fields)} WHERE id = ?", values
        )

        for field, old_val, new_val in changes:
            conn.execute(
                "INSERT INTO change_log (property_id, field, old_value, new_value) VALUES (?, ?, ?, ?)",
                (property_id, field, old_val, new_val),
            )


def delete_property(property_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM change_log WHERE property_id = ?", (property_id,))
        conn.execute("DELETE FROM properties WHERE id = ?", (property_id,))


def get_recent_changes(hours: int = 24):
    """Return change_log rows joined with property info for the last N hours."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                cl.id, cl.field, cl.old_value, cl.new_value, cl.changed_at,
                p.id as property_id, p.address, p.location, p.listing_url, p.status
            FROM change_log cl
            JOIN properties p ON cl.property_id = p.id
            WHERE cl.changed_at >= datetime('now', ? || ' hours')
            ORDER BY cl.changed_at DESC
            """,
            (f"-{hours}",),
        ).fetchall()
    return [dict(r) for r in rows]
