"""Local demo API. Staff actions resume the existing persisted graph, never rerun it."""
from contextlib import asynccontextmanager, closing
import sqlite3
from pathlib import Path
from threading import RLock
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from app.config import get_settings
from app.graph import build_graph
from app.storage import get_ticket, init_db, list_tickets, upsert_ticket, update_email_verification
from scripts.verify_imap import verify_ticket_receipt

s = get_settings()
lock = RLock()


@asynccontextmanager
async def lifespan(app):
    init_db()
    path = Path(s.sqlite_db_path).with_name("graph_checkpoints.sqlite")
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, check_same_thread=False)) as conn:
        app.state.graph = build_graph(SqliteSaver(conn))
        yield



app = FastAPI(title="Campus Helpdesk Assistant", lifespan=lifespan)


class Enquiry(BaseModel):
    question: str = Field(min_length=3, max_length=3000)
    student_email: str = Field(default=s.default_test_recipient, max_length=254)


class Approval(BaseModel):
    edited_answer: str = Field(default="", max_length=12000)
    staff_note: str = Field(default="", max_length=1000)


class Rejection(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)


class TicketRef(BaseModel):
    ticket_id: str


def config(tid):
    return {"configurable": {"thread_id": tid}}


def ticket(tid):
    row = get_ticket(tid)
    if row is None:
        raise HTTPException(404, "Ticket not found")
    return {**row, "conflicts": row["conflicts_raw"], "retrieved_passages": row["retrieved_passages_raw"]}


def save_graph(tid):
    snapshot = app.state.graph.get_state(config(tid))
    values = dict(snapshot.values)
    if snapshot.next:
        values["approval_status"] = "pending"
    upsert_ticket(values)
    return ticket(tid)


def deliver(tid):
    row = ticket(tid)
    if row["approval_status"] not in {"approved", "auto_approved"}:
        return row
    if row["email_status"] == "received":
        return row
    try:
        response = httpx.post(s.n8n_approval_webhook, json={"ticket_id": tid}, timeout=90)
        response.raise_for_status()
        if ticket(tid)["email_status"] != "received":
            raise RuntimeError("n8n finished without verified receipt")
    except Exception:
        # Preserve the approved decision. Delivery failure is a separate state.
        if ticket(tid)["email_status"] == "not_sent":
            update_email_verification(tid, "delivery_failed", "no")
    return ticket(tid)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/enquiry")
def enquiry(body: Enquiry):
    # This demo uses one controlled test inbox. Do not send to arbitrary recipients.
    if body.student_email.strip().lower() != s.default_test_recipient.lower():
        raise HTTPException(400, "Use the configured test inbox for this local demo")
    tid = uuid4().hex
    initial = {"ticket_id": tid, "question": body.question.strip(), "student_email": body.student_email,
               "approval_status": "pending", "conflicts": [], "retrieved_passages": []}
    with lock:
        upsert_ticket({**initial, "approval_status": "processing"})
        try:
            app.state.graph.invoke(initial, config(tid))
            save_graph(tid)
        except Exception as exc:
            upsert_ticket({"ticket_id": tid, "approval_status": "error", "escalate_reason": str(exc)})
            raise HTTPException(503, f"Workflow failed for ticket {tid}: {exc}") from exc
    return deliver(tid)


@app.get("/pending")
def pending():
    return [ticket(row["ticket_id"]) for row in list_tickets("pending")]


@app.get("/tickets")
def tickets():
    return [ticket(row["ticket_id"]) for row in list_tickets()]


@app.get("/ticket/{ticket_id}")
def get_one(ticket_id: str):
    return ticket(ticket_id)


def resume(tid, decision):
    with lock:
        row = ticket(tid)
        if row["approval_status"] != "pending" or not app.state.graph.get_state(config(tid)).next:
            raise HTTPException(409, "Ticket is not waiting for staff")
        app.state.graph.invoke(Command(resume=decision), config(tid))
        return save_graph(tid)


@app.post("/approve/{ticket_id}")
def approve(ticket_id: str, body: Approval):
    row = ticket(ticket_id)
    if row["review_verdict"] == "missing_evidence" and body.edited_answer.strip() in {"", row["specialist_answer"].strip()}:
        raise HTTPException(400, "Staff must supply an answer for missing evidence")
    resume(ticket_id, {"action": "approve", "edited_answer": body.edited_answer.strip(),
                       "staff_note": body.staff_note})
    return deliver(ticket_id)


@app.post("/reject/{ticket_id}")
def reject(ticket_id: str, body: Rejection):
    if not body.reason.strip():
        raise HTTPException(400, "A reason is required")
    return resume(ticket_id, {"action": "reject", "reason": body.reason.strip()})


@app.post("/delivery/prepare")
def prepare_delivery(body: TicketRef):
    row = ticket(body.ticket_id)
    if row["approval_status"] not in {"approved", "auto_approved"}:
        raise HTTPException(409, "Only approved tickets may be emailed")
    if row["email_status"] == "received":
        return {"ticket_id": body.ticket_id, "already_received": True}
    return {"ticket_id": body.ticket_id, "already_received": False,
            "to": row["student_email"], "from": s.smtp_from,
            "subject": f"[Ticket {body.ticket_id}] Campus Helpdesk response",
            "answer": row["final_answer"]}


@app.post("/delivery/verify")
def verify_delivery(body: TicketRef):
    row = ticket(body.ticket_id)
    if row["approval_status"] not in {"approved", "auto_approved"}:
        raise HTTPException(409, "Ticket not approved")
    result = verify_ticket_receipt(body.ticket_id)
    found = result["status"] == "received"
    update_email_verification(body.ticket_id, "received" if found else "sent_unverified", "yes" if found else "no")
    return {"ticket_id": body.ticket_id, "status": result["status"], "receipt": result}


