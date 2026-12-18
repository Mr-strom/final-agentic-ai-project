"""Live five-scenario acceptance demo. Never mocks services or writes invented receipts."""
import json
from pathlib import Path
import sys

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.config import get_settings

s = get_settings()
api = f"http://127.0.0.1:{s.app_port}"
results = []


def request(client, method, url, **kwargs):
    r = client.request(method, url, **kwargs)
    r.raise_for_status()
    return r.json()


def enquiry(client, question):
    result = request(client, "POST", s.n8n_enquiry_webhook,
                     json={"question": question, "student_email": s.default_test_recipient})
    if isinstance(result, list):
        result = result[0]
    return request(client, "GET", f"{api}/ticket/{result['ticket_id']}")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def run_case(client, label, question, check):
    record = {"scenario": label, "question": question}
    try:
        ticket = enquiry(client, question)
        record["initial"] = ticket
        record["final"] = check(client, ticket)
        record["passed"] = True
    except Exception as exc:
        record.update(passed=False, error=str(exc))
    results.append(record)
    print(label, "PASS" if record["passed"] else f"FAIL: {record['error']}", flush=True)


def clean(client, ticket):
    require(ticket["approval_status"] == "auto_approved", "Expected clean auto-approval")
    require("[" in ticket["final_answer"], "Expected citation")
    require(ticket["receipt_verified"] == "yes", "Expected real IMAP receipt")
    return ticket


def pending(ticket):
    require(ticket["approval_status"] == "pending", "Expected persistent staff interrupt")
    require(ticket["email_status"] == "not_sent", "Email must not precede approval")


def conflict(client, ticket):
    pending(ticket)
    require(ticket["conflicts"], "Expected conflict from both circulars")
    answer = ("Staff review: the March circular specifies 75%, while the September circular specifies "
              "80% for B.Tech in academic year 2025-26. Confirm which rule applies to your programme "
              "with Academic Affairs before relying on either. " + " ".join(
                  p["citation"] for p in ticket["retrieved_passages"] if p["source_file"].startswith("circular_")))
    result = request(client, "POST", f"{api}/approve/{ticket['ticket_id']}",
                     json={"edited_answer": answer, "staff_note": "Demo staff checked conflicting circulars"})
    require(result["approval_status"] == "approved", "Expected resumed staff approval")
    require(result["final_answer"] == answer, "Edited answer was not preserved")
    require(result["receipt_verified"] == "yes", "Expected real IMAP receipt")
    return result


def missing(client, ticket):
    pending(ticket)
    require(ticket["review_verdict"] == "missing_evidence", "Uncovered policy must escalate")
    return reject(client, ticket, "Refer to hostel administration for a policy not in the corpus")


def reject(client, ticket, reason="Supporting documentation is required"):
    pending(ticket)
    result = request(client, "POST", f"{api}/reject/{ticket['ticket_id']}", json={"reason": reason})
    require(result["approval_status"] == "rejected", "Expected resumed rejection")
    require(result["rejection_reason"] == reason and result["email_status"] == "not_sent",
            "Rejection must preserve reason and send no email")
    return result


if __name__ == "__main__":
    with httpx.Client(timeout=420) as client:
        run_case(client, "Clean library policy", "How many physical books may a B.Tech student borrow?", clean)
        run_case(client, "Conflicting dated attendance circulars",
                 "What is the minimum attendance required for B.Tech end-semester examinations?", conflict)
        run_case(client, "Missing evidence", "Can I get a refund for my hostel parking permit?", missing)
        run_case(client, "Discretionary exception", "Please waive my tuition late fee due to family hardship.", reject)
        run_case(client, "Clean exam PDF policy", "How many days after results can I apply for formal re-evaluation?", clean)
    output = ROOT / "docs" / "evidence" / "demo_results.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{sum(r['passed'] for r in results)}/{len(results)} scenarios passed; evidence: {output}")
    sys.exit(0 if all(r["passed"] for r in results) else 1)
