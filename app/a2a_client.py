"""Real HTTP JSON-RPC A2A client; record the exact request and response."""
import json
from uuid import uuid4
import httpx
from app.config import get_settings
from specialist_server.logger import log_a2a_exchange


def consult(question, category, ticket_id):
    url = get_settings().specialist_a2a_url.rstrip("/")
    with httpx.Client(timeout=300) as client:
        card_response = client.get(url + "/.well-known/agent-card.json")
        card_response.raise_for_status()
        card = card_response.json()
        endpoint = card["url"]
        if endpoint.rstrip("/") != url:
            raise RuntimeError("Unexpected specialist endpoint in agent card")
        payload = {"jsonrpc": "2.0", "id": str(uuid4()), "method": "message/send",
                   "params": {"message": {"kind": "message", "role": "user",
                                          "messageId": str(uuid4()),
                                          "parts": [{"kind": "text", "text": json.dumps({
                                              "question": question, "category": category,
                                              "ticket_id": ticket_id})}]}}}
        log_a2a_exchange("request", endpoint, payload, ticket_id)
        response = client.post(endpoint, json=payload)
        response.raise_for_status()
        body = response.json()
        log_a2a_exchange("response", endpoint, body, ticket_id)
        if "error" in body:
            raise RuntimeError(f"A2A error: {body['error']}")
        result = body["result"]
        if result.get("kind") != "message":
            raise RuntimeError("Expected an A2A message response")
        return json.loads("".join(p["text"] for p in result["parts"] if p.get("kind") == "text"))
