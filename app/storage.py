"""SQLite ticket persistence and CSV audit log synchronization."""
from __future__ import annotations

import csv
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import get_settings


CSV_COLUMNS = [
    "ticket_id",
    "created_at",
    "updated_at",
    "student_email",
    "question",
    "category",
    "approval_status",
    "review_verdict",
    "constraints",
    "staff_note",
    "conflicts",
    "escalate_reason",
    "rejection_reason",
    "final_answer",
    "email_status",
    "receipt_verified",
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _connect() -> sqlite3.Connection:
    settings = get_settings()
    db_path = Path(settings.sqlite_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                student_email TEXT NOT NULL,
                question TEXT NOT NULL,
                category TEXT DEFAULT '',
                retrieved_passages TEXT DEFAULT '[]',
                specialist_answer TEXT DEFAULT '',
                conflicts TEXT DEFAULT '[]',
                review_verdict TEXT DEFAULT '',
                approval_status TEXT DEFAULT 'pending',
                escalate_reason TEXT DEFAULT '',
                rejection_reason TEXT DEFAULT '',
                final_answer TEXT DEFAULT '',
                email_status TEXT DEFAULT 'not_sent',
                receipt_verified TEXT DEFAULT 'no'
            )
            """
        )
        for column in ("constraints", "staff_note"):
            if column not in {r[1] for r in conn.execute("PRAGMA table_info(tickets)")}: 
                conn.execute(f"ALTER TABLE tickets ADD COLUMN {column} TEXT DEFAULT ''")
        conn.commit()


def _sync_csv() -> None:
    settings = get_settings()
    csv_path = Path(settings.ticket_csv_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    rows = list_tickets()
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r.get(k, "") for k in CSV_COLUMNS})


def upsert_ticket(data: dict[str, Any]) -> None:
    init_db()
    now = _utc_now()
    existing = get_ticket(data["ticket_id"])
    created_at = existing["created_at"] if existing else now

    payload = {
        "ticket_id": data["ticket_id"],
        "created_at": created_at,
        "updated_at": now,
        "student_email": data.get("student_email") or (existing["student_email"] if existing else ""),
        "question": data.get("question") or (existing["question"] if existing else ""),
        "category": data.get("category", existing["category"] if existing else ""),
        "retrieved_passages": json.dumps(
            data.get("retrieved_passages", existing.get("retrieved_passages_raw", []) if existing else [])
        ),
        "specialist_answer": data.get("specialist_answer", existing["specialist_answer"] if existing else ""),
        "conflicts": json.dumps(
            data.get("conflicts", existing.get("conflicts_raw", []) if existing else [])
        ),
        "review_verdict": data.get("review_verdict", existing["review_verdict"] if existing else ""),
        "approval_status": data.get("approval_status", existing["approval_status"] if existing else "pending"),
        "escalate_reason": data.get("escalate_reason", existing["escalate_reason"] if existing else ""),
        "rejection_reason": data.get("rejection_reason", existing["rejection_reason"] if existing else ""),
        "final_answer": data.get("final_answer", existing["final_answer"] if existing else ""),
        "email_status": data.get("email_status", existing["email_status"] if existing else "not_sent"),
        "receipt_verified": data.get("receipt_verified", existing["receipt_verified"] if existing else "no"),
    }

    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO tickets (
                ticket_id, created_at, updated_at, student_email, question, category,
                retrieved_passages, specialist_answer, conflicts, review_verdict,
                approval_status, escalate_reason, rejection_reason, final_answer,
                email_status, receipt_verified
            ) VALUES (
                :ticket_id, :created_at, :updated_at, :student_email, :question, :category,
                :retrieved_passages, :specialist_answer, :conflicts, :review_verdict,
                :approval_status, :escalate_reason, :rejection_reason, :final_answer,
                :email_status, :receipt_verified
            )
            ON CONFLICT(ticket_id) DO UPDATE SET
                updated_at=excluded.updated_at,
                student_email=excluded.student_email,
                question=excluded.question,
                category=excluded.category,
                retrieved_passages=excluded.retrieved_passages,
                specialist_answer=excluded.specialist_answer,
                conflicts=excluded.conflicts,
                review_verdict=excluded.review_verdict,
                approval_status=excluded.approval_status,
                escalate_reason=excluded.escalate_reason,
                rejection_reason=excluded.rejection_reason,
                final_answer=excluded.final_answer,
                email_status=excluded.email_status,
                receipt_verified=excluded.receipt_verified
            """,
            payload,
        )
        for column in ("constraints", "staff_note"):
            if column in data:
                conn.execute(f"UPDATE tickets SET {column}=? WHERE ticket_id=?", (data[column], data["ticket_id"]))
        conn.commit()
    _sync_csv()


def update_email_verification(ticket_id: str, email_status: str, receipt_verified: str) -> None:
    init_db()
    with _connect() as conn:
        conn.execute(
            "UPDATE tickets SET email_status=?, receipt_verified=?, updated_at=? WHERE ticket_id=?",
            (email_status, receipt_verified, _utc_now(), ticket_id),
        )
        conn.commit()
    _sync_csv()


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["retrieved_passages_raw"] = json.loads(d["retrieved_passages"] or "[]")
    d["conflicts_raw"] = json.loads(d["conflicts"] or "[]")
    return d


def get_ticket(ticket_id: str) -> dict[str, Any] | None:
    init_db()
    with _connect() as conn:
        row = conn.execute("SELECT * FROM tickets WHERE ticket_id=?", (ticket_id,)).fetchone()
    return _row_to_dict(row) if row else None


def list_tickets(approval_status: str | None = None) -> list[dict[str, Any]]:
    init_db()
    with _connect() as conn:
        if approval_status:
            rows = conn.execute(
                "SELECT * FROM tickets WHERE approval_status=? ORDER BY created_at DESC",
                (approval_status,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM tickets ORDER BY created_at DESC").fetchall()
    return [_row_to_dict(r) for r in rows]

