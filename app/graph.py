"""Persistent LangGraph orchestration with explicit staff interrupt and resume."""
from typing import TypedDict
import re

from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from app import crew
from app.a2a_client import consult
from app.rag.retriever import retrieve_for_category


class HelpdeskState(TypedDict, total=False):
    ticket_id: str
    question: str
    student_email: str
    category: str
    constraints: str
    exception_requested: bool
    retrieved_passages: list[dict]
    specialist_answer: str
    conflicts: list[str]
    supported: bool
    review_verdict: str
    approval_status: str
    final_answer: str
    rejection_reason: str
    escalate_reason: str
    staff_note: str


def classify(state):
    result = crew.classify(state["question"])
    return result.model_dump()


def retrieve(state):
    result = retrieve_for_category(state["question"], state["category"])
    return {"retrieved_passages": result["passages"], "supported": result["sufficient_evidence"]}


def consult_specialist(state):
    result = consult(state["question"], state["category"], state["ticket_id"])
    return {"specialist_answer": result["answer"], "supported": result["supported"],
            "retrieved_passages": result["passages"]}


def detect_conflict(state):
    # Compare actual indexed circular rules, not a fabricated conflict message.
    rules = {}
    for passage in state["retrieved_passages"]:
        text = passage["text"]
        if passage["source_file"].startswith("circular_") and "Section 1" in passage["location"]:
            match = re.search(r"(?:fixed at|minimum of)\s*\*\*(\d+)%", text, re.I)
            if match:
                rules[passage["source_file"]] = (match.group(1), passage)
    conflicts = []
    if len({value[0] for value in rules.values()}) > 1:
        conflicts.append("Inconsistent attendance eligibility thresholds: " + "; ".join(
            f"{percent}% on {p['doc_date']} {p['citation']}" for percent, p in rules.values()
        ) + ". Scope and applicability require staff review.")
    return {"conflicts": conflicts}


def review(state):
    answer = state["specialist_answer"]
    passages = state["retrieved_passages"]
    result = crew.review(state["question"], answer, passages, state["conflicts"], state["exception_requested"])
    allowed = {p["citation"] for p in passages}
    cited = set(re.findall(r"\[[^\[\]\n]+\]", answer))
    if not state["supported"] or result.verdict == "missing_evidence":
        return {"supported": False, "review_verdict": "missing_evidence",
                "escalate_reason": result.reason or "The retrieved documents do not answer the enquiry."}
    reasons = []
    if state["conflicts"]:
        reasons.extend(state["conflicts"])
    if state["exception_requested"]:
        reasons.append("Discretionary exception requires staff approval.")
    if not cited or not cited <= allowed:
        reasons.append("Missing or invalid source citations.")
    if result.verdict != "pass":
        reasons.append(result.reason)
    return {"review_verdict": "needs_staff" if reasons else "pass", "escalate_reason": " ".join(reasons)}


def missing(state):
    return {"review_verdict": "missing_evidence", "approval_status": "pending",
            "escalate_reason": state.get("escalate_reason") or "No sufficiently relevant documented policy; referred to staff.",
            "specialist_answer": "The available documents do not establish an answer. Staff review is required.",
            "supported": False}


def approval(state):
    decision = interrupt({"ticket_id": state["ticket_id"], "reason": state.get("escalate_reason", ""),
                          "draft": state.get("specialist_answer", ""), "conflicts": state.get("conflicts", [])})
    if decision["action"] == "reject":
        return {"approval_status": "rejected", "rejection_reason": decision["reason"]}
    return {"approval_status": "approved", "final_answer": decision.get("edited_answer") or state["specialist_answer"],
            "staff_note": decision.get("staff_note", "")}


def finalize(state):
    return {"approval_status": state.get("approval_status") if state.get("approval_status") == "approved" else "auto_approved",
            "final_answer": state.get("final_answer") or state["specialist_answer"]}


def escalate(state):
    return {"approval_status": "rejected", "final_answer": ""}


def build_graph(checkpointer):
    graph = StateGraph(HelpdeskState)
    for name, node in [("classify", classify), ("retrieve", retrieve), ("consult_specialist", consult_specialist),
                       ("detect_conflict", detect_conflict), ("review", review), ("missing_evidence", missing),
                       ("human_approval", approval), ("finalize", finalize), ("escalate", escalate)]:
        graph.add_node(name, node)
    graph.add_edge(START, "classify")
    graph.add_edge("classify", "retrieve")
    graph.add_conditional_edges("retrieve", lambda s: "consult_specialist" if s["supported"] else "missing_evidence",
                                ["consult_specialist", "missing_evidence"])
    graph.add_edge("consult_specialist", "detect_conflict")
    graph.add_edge("detect_conflict", "review")
    graph.add_conditional_edges("review", lambda s: "missing_evidence" if not s["supported"] else
                                ("finalize" if s["review_verdict"] == "pass" else "human_approval"),
                                ["missing_evidence", "finalize", "human_approval"])
    graph.add_edge("missing_evidence", "human_approval")
    graph.add_conditional_edges("human_approval", lambda s: "escalate" if s["approval_status"] == "rejected" else "finalize",
                                ["escalate", "finalize"])
    graph.add_edge("finalize", END)
    graph.add_edge("escalate", END)
    return graph.compile(checkpointer=checkpointer)
