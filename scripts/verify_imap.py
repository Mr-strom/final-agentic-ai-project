"""Real IMAP inbox verification script (supports both SSL Gmail and non-SSL local IMAP)."""
from __future__ import annotations

import email
import imaplib
import json
import sys
import time
from datetime import datetime, timezone
from email.header import decode_header
from pathlib import Path
from typing import Any

# Ensure repo root on sys.path when executed directly
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.config import get_settings


def _decode_mime(value: str | None) -> str:
    if not value:
        return ""
    parts = decode_header(value)
    decoded: list[str] = []
    for chunk, charset in parts:
        if isinstance(chunk, bytes):
            decoded.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(chunk)
    return "".join(decoded)


def verify_ticket_receipt(
    ticket_id: str,
    retries: int = 5,
    delay_seconds: float = 2.0,
) -> dict[str, Any]:
    """Connect to configured IMAP server and confirm an email with ticket_id in Subject arrived."""
    s = get_settings()
    last_error = ""

    for attempt in range(1, retries + 1):
        mail = None
        try:
            if s.imap_use_ssl:
                mail = imaplib.IMAP4_SSL(s.imap_host, s.imap_port, timeout=10)
            else:
                mail = imaplib.IMAP4(s.imap_host, s.imap_port, timeout=10)

            mail.login(s.imap_user, s.imap_password)
            status, _ = mail.select(s.imap_folder, readonly=True)
            if status != "OK":
                raise RuntimeError(f"Failed to select folder {s.imap_folder}")

            typ, data = mail.search(None, "SUBJECT", f'"{ticket_id}"')
            if typ == "OK" and data and data[0]:
                msg_ids = data[0].split()
                latest_id = msg_ids[-1]
                _, msg_data = mail.fetch(latest_id, "(RFC822)")
                raw_bytes = msg_data[0][1]
                msg = email.message_from_bytes(raw_bytes)
                subject = _decode_mime(msg.get("Subject"))
                if f"[Ticket {ticket_id}]" not in subject:
                    raise RuntimeError("IMAP subject did not contain the exact ticket marker")
                sender = _decode_mime(msg.get("From"))
                recipient = _decode_mime(msg.get("To"))
                message_id = msg.get("Message-ID", "")
                date_hdr = msg.get("Date", "")

                record = {
                    "verified_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "ticket_id": ticket_id,
                    "status": "received",
                    "imap_host": f"{s.imap_host}:{s.imap_port}",
                    "folder": s.imap_folder,
                    "mailbox": s.imap_user,
                    "matched_imap_seq": latest_id.decode("utf-8", errors="ignore"),
                    "subject": subject,
                    "from": sender,
                    "to": recipient,
                    "message_id": message_id,
                    "date": date_hdr,
                    "attempt": attempt,
                }
                log_path = Path(s.imap_log_path)
                log_path.parent.mkdir(parents=True, exist_ok=True)
                with log_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
                return record
        except Exception as exc:
            last_error = str(exc)
        finally:
            if mail is not None:
                try:
                    mail.logout()
                except Exception:
                    pass

        if attempt < retries:
            time.sleep(delay_seconds)

    record = {
        "verified_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ticket_id": ticket_id,
        "status": "not_found",
        "imap_host": f"{s.imap_host}:{s.imap_port}",
        "mailbox": s.imap_user,
        "error": last_error or f"No message with subject containing {ticket_id}",
    }
    return record


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scripts/verify_imap.py <TICKET_ID>")
        sys.exit(2)
    res = verify_ticket_receipt(sys.argv[1])
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["status"] == "received" else 1)

