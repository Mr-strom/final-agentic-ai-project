"""Optional Streamlit UI for Campus Helpdesk Assistant: Ask, Pending Approvals, and Ticket Log."""
from __future__ import annotations

import os
import requests
import streamlit as st

API_BASE = os.getenv("FASTAPI_URL", "http://127.0.0.1:8000")

st.set_page_config(page_title="Campus Helpdesk Assistant", page_icon="🎓", layout="wide")
st.title("🎓 Campus Helpdesk Assistant (Multi-Agent RAG + A2A + HITL)")

tab_ask, tab_pending, tab_log = st.tabs(["Ask", "Pending Approvals (Staff)", "Ticket Log"])

with tab_ask:
    st.subheader("Submit a Student Enquiry")
    with st.form("enquiry_form"):
        question = st.text_area(
            "Your question about attendance, examinations, fees, or library rules:",
            placeholder="e.g., What is the minimum attendance required to sit for End-Semester Exams?",
            height=100,
        )
        student_email = st.text_input("Student Email (for approved reply)", value="student@campus.local")
        submitted = st.form_submit_button("Submit Enquiry")

    if submitted and question.strip():
        with st.spinner("Running LangGraph -> RAG -> A2A Specialist -> CrewAI Review..."):
            try:
                resp = requests.post(
                    f"{API_BASE}/enquiry",
                    json={"question": question.strip(), "student_email": student_email.strip()},
                    timeout=420,
                )
                resp.raise_for_status()
                data = resp.json()
                st.success(f"Ticket Created: `{data['ticket_id']}` | Status: `{data['approval_status']}`")
                col1, col2 = st.columns(2)
                col1.metric("Category", data.get("category", ""))
                col2.metric("Review Verdict", data.get("review_verdict", ""))

                if data.get("conflicts"):
                    st.warning("Conflicting Circulars Detected:")
                    for c in data["conflicts"]:
                        st.write(f"- {c}")

                if data.get("escalate_reason"):
                    st.info(f"Escalation Reason: {data['escalate_reason']}")

                st.markdown("### Answer / Draft")
                if data.get("approval_status") == "pending":
                    st.caption("Draft only — not yet approved or emailed.")
                st.write(data.get("final_answer") or data.get("specialist_answer") or "Awaiting staff review.")
            except Exception as exc:
                st.error(f"Request failed: {exc}")

with tab_pending:
    st.subheader("Staff Approval Queue (LangGraph Interrupts)")
    if st.button("Refresh Pending Queue"):
        st.rerun()

    try:
        pending = requests.get(f"{API_BASE}/pending", timeout=15).json()
    except Exception as exc:
        pending = []
        st.error(f"Could not fetch pending tickets: {exc}")

    if not pending:
        st.info("No pending tickets awaiting staff approval.")
    else:
        for item in pending:
            tid = item["ticket_id"]
            with st.expander(f"[{tid}] {item['category']} — {item['question'][:80]}", expanded=True):
                st.write(f"**Student Email:** {item['student_email']}")
                st.write(f"**Question:** {item['question']}")
                st.write(f"**Escalation Reason:** {item.get('escalate_reason', '')}")
                if item.get("conflicts_raw"):
                    st.warning("Conflicts:\n" + "\n".join(f"- {c}" for c in item["conflicts_raw"]))

                edited_text = st.text_area(
                    "Draft / Edit Approved Answer",
                    value=item.get("specialist_answer") or item.get("final_answer") or "",
                    key=f"edit_{tid}",
                    height=140,
                )
                rej_reason = st.text_input(
                    "Rejection Reason (required if rejecting)",
                    key=f"rej_{tid}",
                    placeholder="e.g., Missing medical certificate from registered hospital",
                )
                c1, c2 = st.columns(2)
                if c1.button("Approve & Trigger Email", key=f"app_{tid}", type="primary"):
                    r = requests.post(
                        f"{API_BASE}/approve/{tid}",
                        json={"edited_answer": edited_text, "staff_note": "Approved via Streamlit"},
                        timeout=120,
                    )
                    if r.ok:
                        st.success(f"Ticket {tid} approved!")
                        st.rerun()
                    else:
                        st.error(r.text)

                if c2.button("Reject Ticket", key=f"btn_rej_{tid}"):
                    r = requests.post(
                        f"{API_BASE}/reject/{tid}",
                        json={"reason": rej_reason},
                        timeout=120,
                    )
                    if r.ok:
                        st.warning(f"Ticket {tid} rejected.")
                        st.rerun()
                    else:
                        st.error(r.text)

with tab_log:
    st.subheader("All Helpdesk Tickets & Email Receipt Status")
    if st.button("Refresh Ticket Log"):
        st.rerun()
    try:
        tickets = requests.get(f"{API_BASE}/tickets", timeout=15).json()
        if tickets:
            display_rows = [
                {
                    "ticket_id": t["ticket_id"],
                    "category": t["category"],
                    "approval_status": t["approval_status"],
                    "review_verdict": t["review_verdict"],
                    "email_status": t["email_status"],
                    "receipt_verified": t["receipt_verified"],
                    "question": t["question"][:70],
                    "updated_at": t["updated_at"],
                }
                for t in tickets
            ]
            st.dataframe(display_rows, use_container_width=True)
        else:
            st.info("No tickets recorded yet.")
    except Exception as exc:
        st.error(f"Could not load tickets: {exc}")

