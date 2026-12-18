"""Generate an importable n8n workflow using built-in webhook, HTTP and SMTP nodes."""
import json
from pathlib import Path
from uuid import uuid5, NAMESPACE_URL

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://host.docker.internal:8000"


def node(name, kind, pos, parameters, version, **extra):
    return {"id": str(uuid5(NAMESPACE_URL, name)), "name": name, "type": "n8n-nodes-base." + kind,
            "typeVersion": version, "position": pos, "parameters": parameters, **extra}


def http(name, path, pos, body):
    return node(name, "httpRequest", pos, {"method": "POST", "url": BASE + path,
        "sendBody": True, "specifyBody": "json", "jsonBody": body,
        "options": {"timeout": 360000}}, 4.2)


nodes = [
    node("Enquiry webhook", "webhook", [0, 0],
         {"httpMethod": "POST", "path": "helpdesk-enquiry", "responseMode": "lastNode",
          "options": {}}, 2, webhookId="campus-helpdesk-enquiry"),
    http("Run LangGraph and log ticket", "/enquiry", [250, 0], "={{ JSON.stringify($json.body) }}"),
    node("Approved ticket webhook", "webhook", [0, 300],
         {"httpMethod": "POST", "path": "helpdesk-approved", "responseMode": "lastNode",
          "options": {}}, 2, webhookId="campus-helpdesk-approved"),
    http("Load approved ticket", "/delivery/prepare", [250, 300], "={{ JSON.stringify($json.body) }}"),
    node("Already delivered?", "if", [500, 300], {"conditions": {"options": {"caseSensitive": True,
        "leftValue": "", "typeValidation": "strict", "version": 2}, "conditions": [
        {"id": "already-delivered", "leftValue": "={{ $json.already_received }}", "rightValue": "",
         "operator": {"type": "boolean", "operation": "true", "singleValue": True}}], "combinator": "and"},
        "options": {}}, 2.2),
    node("Send SMTP email", "emailSend", [750, 400],
         {"fromEmail": "={{ $json.from }}", "toEmail": "={{ $json.to }}",
          "subject": "={{ $json.subject }}", "emailFormat": "text",
          "text": "={{ $json.answer }}", "options": {"appendAttribution": False}},
         2.1, credentials={"smtp": {"id": "campusGreenMail01", "name": "Campus GreenMail SMTP"}}),
    http("Verify IMAP and update CSV", "/delivery/verify", [1000, 400],
         "={{ JSON.stringify({ticket_id: $('Load approved ticket').first().json.ticket_id}) }}"),
    node("Previously delivered", "noOp", [750, 200], {}, 1),
]


def target(name):
    return {"node": name, "type": "main", "index": 0}


connections = {
    "Enquiry webhook": {"main": [[target("Run LangGraph and log ticket")]]},
    "Approved ticket webhook": {"main": [[target("Load approved ticket")]]},
    "Load approved ticket": {"main": [[target("Already delivered?")]]},
    "Already delivered?": {"main": [[target("Previously delivered")], [target("Send SMTP email")]]},
    "Send SMTP email": {"main": [[target("Verify IMAP and update CSV")]]},
}
workflow = {"id": "campusHelpdesk01", "name": "Campus Helpdesk - Enquiries and Approved Delivery",
            "active": False, "nodes": nodes, "connections": connections,
            "settings": {"executionOrder": "v1"}, "pinData": {}}
(ROOT / "n8n" / "helpdesk_workflow.json").write_text(json.dumps(workflow, indent=2), encoding="utf-8")
