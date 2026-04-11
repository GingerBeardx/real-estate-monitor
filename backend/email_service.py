"""
Gmail SMTP daily digest sender.
Reads credentials from environment variables set in .env.
"""

import logging
import os
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from dotenv import load_dotenv

# Use explicit path so .env is found regardless of working directory
load_dotenv(Path(__file__).parent / ".env")

logger = logging.getLogger(__name__)


def _credentials():
    """Read credentials fresh from env each call (picks up any runtime reload)."""
    user = os.getenv("GMAIL_USER", "").strip()
    password = os.getenv("GMAIL_APP_PASSWORD", "").strip()
    recipient = os.getenv("RECIPIENT_EMAIL", user).strip()
    return user, password, recipient


# ---------------------------------------------------------------------------
# HTML template helpers
# ---------------------------------------------------------------------------

def _status_color(status: str) -> str:
    mapping = {
        "active": "#16a34a",
        "pending": "#d97706",
        "contingent": "#ea580c",
        "sold": "#dc2626",
        "closed": "#dc2626",
        "inactive": "#6b7280",
        "off market": "#6b7280",
    }
    return mapping.get((status or "").lower(), "#374151")


def _build_html(changes: list[dict]) -> str:
    today = datetime.now().strftime("%B %d, %Y")

    if not changes:
        return f"""
        <html><body style="font-family:sans-serif;padding:24px;">
          <h2 style="color:#1d4ed8;">Real Estate Monitor — Daily Digest</h2>
          <p style="color:#6b7280;">{today}</p>
          <p>No changes detected in the last 24 hours.</p>
        </body></html>
        """

    # Group changes by property
    by_property: dict[int, dict] = {}
    for ch in changes:
        pid = ch["property_id"]
        if pid not in by_property:
            by_property[pid] = {
                "address": ch.get("address") or "Unknown address",
                "location": ch.get("location", ""),
                "listing_url": ch["listing_url"],
                "status": ch.get("status", ""),
                "changes": [],
            }
        by_property[pid]["changes"].append(ch)

    rows_html = ""
    for pid, prop in by_property.items():
        status_color = _status_color(prop["status"])
        rows_html += f"""
        <tr style="border-bottom:1px solid #e5e7eb;">
          <td style="padding:12px 8px;">
            <a href="{prop['listing_url']}" style="color:#1d4ed8;font-weight:600;text-decoration:none;">
              {prop['address']}
            </a>
            <div style="color:#6b7280;font-size:13px;">{prop['location']}</div>
          </td>
          <td style="padding:12px 8px;text-align:center;">
            <span style="background:{status_color};color:#fff;padding:3px 10px;border-radius:12px;font-size:12px;">
              {prop['status'] or 'Unknown'}
            </span>
          </td>
          <td style="padding:12px 8px;">
        """
        for ch in prop["changes"]:
            field_label = "Price" if ch["field"] == "price" else "Status"
            def _fmt_val(v, is_price):
                if v is None or str(v).strip().lower() in ("", "none"):
                    return "—"
                if is_price:
                    try:
                        return f"${float(v):,.0f}"
                    except (ValueError, TypeError):
                        return str(v)
                return str(v)
            old_fmt = _fmt_val(ch["old_value"], ch["field"] == "price")
            new_fmt = _fmt_val(ch["new_value"], ch["field"] == "price")
            rows_html += f"""
            <div style="margin-bottom:4px;">
              <strong>{field_label}:</strong>
              <span style="color:#6b7280;text-decoration:line-through;">{old_fmt}</span>
              &rarr; <span style="color:#059669;font-weight:600;">{new_fmt}</span>
            </div>
            """
        rows_html += "</td></tr>"

    return f"""
    <html>
    <body style="font-family:sans-serif;padding:24px;max-width:720px;margin:auto;">
      <h2 style="color:#1d4ed8;">Real Estate Monitor — Daily Digest</h2>
      <p style="color:#6b7280;">{today} &middot; {len(by_property)} propert{'y' if len(by_property)==1 else 'ies'} with changes</p>
      <table style="width:100%;border-collapse:collapse;margin-top:16px;">
        <thead>
          <tr style="background:#f3f4f6;text-align:left;">
            <th style="padding:10px 8px;font-size:13px;color:#374151;">Property</th>
            <th style="padding:10px 8px;font-size:13px;color:#374151;">Status</th>
            <th style="padding:10px 8px;font-size:13px;color:#374151;">Changes</th>
          </tr>
        </thead>
        <tbody>
          {rows_html}
        </tbody>
      </table>
      <p style="color:#9ca3af;font-size:12px;margin-top:32px;">
        Sent by Real Estate Monitor &mdash; checks run every 12 hours.
      </p>
    </body>
    </html>
    """


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def send_digest(changes: list[dict]):
    """Send the daily digest. Raises if SMTP fails."""
    gmail_user, gmail_password, recipient = _credentials()

    if not gmail_user or not gmail_password:
        raise RuntimeError(
            "Gmail credentials not configured. "
            "Set GMAIL_USER and GMAIL_APP_PASSWORD in backend/.env"
        )

    subject_date = datetime.now().strftime("%b %d, %Y")
    subject = (
        f"Real Estate Digest - {len(changes)} change{'s' if len(changes) != 1 else ''} ({subject_date})"
        if changes
        else f"Real Estate Digest - No changes ({subject_date})"
    )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = gmail_user
    msg["To"] = recipient
    # Explicit utf-8 so non-ASCII chars in addresses/descriptions don't crash
    msg.attach(MIMEText(_build_html(changes), "html", "utf-8"))

    logger.info("Connecting to smtp.gmail.com:587 as %s → %s", gmail_user, recipient)
    with smtplib.SMTP("smtp.gmail.com", 587) as smtp:
        smtp.ehlo()
        smtp.starttls()
        smtp.login(gmail_user, gmail_password)
        smtp.sendmail(gmail_user, recipient, msg.as_string())
    logger.info("Digest sent successfully")


def send_test_email():
    """Send a test email with a fake change to verify SMTP config."""
    gmail_user, gmail_password, recipient = _credentials()
    logger.info(
        "send_test_email: user=%r  password_set=%s  recipient=%r",
        gmail_user, bool(gmail_password), recipient,
    )
    fake_changes = [
        {
            "property_id": 0,
            "address": "123 Test St #1",
            "location": "Salt Lake City, UT",
            "listing_url": "https://example.com",
            "status": "Active",
            "field": "price",
            "old_value": "250000",
            "new_value": "245000",
        }
    ]
    send_digest(fake_changes)
