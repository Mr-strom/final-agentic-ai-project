# Run from the repository root after Docker Desktop is running.
$ErrorActionPreference = "Stop"
docker compose up -d n8n greenmail
if ($LASTEXITCODE -ne 0) { throw "Docker compose failed" }
# Local test-only credentials; never put real provider passwords into this file.
$credential = '[{"id":"campusGreenMail01","name":"Campus GreenMail SMTP","type":"smtp","data":{"user":"helpdesk@campus.local","password":"helpdesk123","host":"greenmail","port":3025,"ssl":false,"disableStartTls":true}}]'
$path = Join-Path $PWD "n8n_data\local-smtp-import.json"
Set-Content -LiteralPath $path -Value $credential -Encoding utf8
try {
    docker exec campus-helpdesk-n8n n8n import:credentials --input=/home/node/.n8n/local-smtp-import.json
    if ($LASTEXITCODE -ne 0) { throw "SMTP credential import failed" }
    docker exec campus-helpdesk-n8n n8n import:workflow --input=/workflows/helpdesk_workflow.json
    if ($LASTEXITCODE -ne 0) { throw "Workflow import failed" }
    docker exec campus-helpdesk-n8n n8n publish:workflow --id=campusHelpdesk01
    if ($LASTEXITCODE -ne 0) {
        docker exec campus-helpdesk-n8n n8n update:workflow --id=campusHelpdesk01 --active=true
        if ($LASTEXITCODE -ne 0) { throw "Activate the imported workflow in n8n UI" }
    }
    docker compose restart n8n
    if ($LASTEXITCODE -ne 0) { throw "n8n restart failed" }
} finally {
    Remove-Item -LiteralPath $path -ErrorAction SilentlyContinue
}
