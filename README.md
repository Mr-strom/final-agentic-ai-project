# Campus Helpdesk Assistant

A local multi-agent RAG system for synthetic campus policies, using Ollama, local sentence-transformer embeddings, ChromaDB, CrewAI, A2A, LangGraph, FastAPI, n8n, GreenMail and Streamlit.

**Status: source implementation present; live integration not verified.** The restricted session could not install CrewAI, access Docker, or start Ollama. See [verification status](docs/validation_status.md).

![Workflow](docs/workflow_diagram.png)

## Setup (Windows PowerShell)

Use a normal terminal in the repository with Docker Desktop running. Reuse the existing `.venv` and `.env`. If creating a fresh environment, Python 3.11 is recommended if dependency resolution on 3.13 fails.

```powershell
cd C:\Users\pkuma\projects\Ai_Assignment2
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama list
# If llama3.1:8b is missing: ollama pull llama3.1:8b
.\.venv\Scripts\python.exe scripts/generate_sample_docs.py
.\.venv\Scripts\python.exe -m app.rag.ingest
.\.venv\Scripts\python.exe -m app.rag.retriever "How many library books may I borrow?"
```

For a fresh checkout, create the virtual environment with `python -m venv .venv` and copy `.env.example` to `.env`. The first embedding-model download requires internet. Ollama must be running. No external API or Gmail credentials are required for the local GreenMail demo.

### Launch in separate terminals

```powershell
# Terminal 1: independent policy specialist
.\.venv\Scripts\python.exe -m uvicorn specialist_server.server:app --host 127.0.0.1 --port 8001
```

```powershell
# Terminal 2: FastAPI (n8n reaches this using host.docker.internal)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

```powershell
# Terminal 3: n8n and GreenMail, import workflow/SMTP credentials
powershell -ExecutionPolicy Bypass -File scripts\setup_n8n.ps1
```

Open http://localhost:5678 and ensure the imported workflow is published/active. If required, create your local n8n owner account and publish the imported workflow manually. The native SMTP node uses the test credential Campus GreenMail SMTP (host `greenmail`, port 3025, SSL off).

```powershell
# Terminal 4: Streamlit
.\.venv\Scripts\python.exe -m streamlit run ui/streamlit_app.py
```

UI: http://localhost:8501. API docs: http://localhost:8000/docs.

## Live acceptance checks

```powershell
Invoke-RestMethod http://127.0.0.1:8001/.well-known/agent-card.json
.\.venv\Scripts\python.exe -c "from app.a2a_client import consult; print(consult('How many books may a B.Tech student borrow?', 'library', 'a2a-smoke'))"
.\.venv\Scripts\python.exe scripts/run_demo.py
```

The demo submits actual HTTP enquiries through n8n, checks persisted results, approves/edits or rejects pending tickets, and requires real IMAP confirmation for approved tickets. It exits nonzero if any scenario fails.

| Scenario | Expected |
|---|---|
| Library borrowing | Cited answer, auto-approved, SMTP/IMAP receipt |
| Conflicting attendance circulars | Staff interrupt, edit/approve, SMTP/IMAP receipt |
| Hostel parking refund | Missing-evidence referral, reject, no email |
| Tuition late-fee waiver | Staff interrupt, reject with reason, no email |
| Examination re-evaluation | PDF-cited answer, auto-approved, SMTP/IMAP receipt |

In Streamlit, open Pending Approvals to approve/edit or reject. Missing evidence requires a staff-provided answer rather than the placeholder. Staff edits are human decisions, not machine-verified policy claims.

## Requirements-to-file checklist

| Requirement | Implementation |
|---|---|
| Multi-format ingestion and local embeddings | `data/sample_docs/`, `app/rag/` |
| Three distinct CrewAI agents | `app/crew.py` |
| Official A2A SDK agent card and HTTP exchanges | `specialist_server/server.py`, `app/a2a_client.py` |
| Persistent workflow, conditional routing, HITL | `app/graph.py`, `app/main.py` |
| SQLite and CSV ticket log | `app/storage.py` |
| n8n native SMTP and real IMAP | `n8n/helpdesk_workflow.json`, `scripts/setup_n8n.ps1`, `scripts/verify_imap.py` |
| Five-scenario demo | `scripts/run_demo.py`, `scripts/run_demo.sh` |
| GUI | `ui/streamlit_app.py` |
| Diagram | `docs/workflow_diagram.mmd`, `docs/workflow_diagram.png` |

Real execution creates `docs/evidence/a2a_exchange.jsonl`, `docs/evidence/imap_verification.jsonl` and `docs/evidence/demo_results.json`. These are not prefilled. The diagram PNG is a separate Pillow render of the workflow.

## Limitations

This is a trusted-network, single-user demonstration, not production-ready campus software. Staff endpoints are not authenticated; do not expose them publicly or handle real student data. The API accepts only the configured test inbox. Production deployment needs authentication, authorization, privacy, delivery retry/idempotency and monitoring. Citation existence alone does not prove semantic support; the LLM reviewer is an additional check, and the deterministic conflict detector is specific to the supplied attendance circulars. Do not claim end-to-end success before the live demo passes.
