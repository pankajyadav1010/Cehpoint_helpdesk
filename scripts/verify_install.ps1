$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtual environment (.venv) not found. Run .\scripts\install.ps1 first."
    exit 1
}

& $VenvPython -c "
import sys
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.database import SessionLocal, init_db
from app.main import app
from app.models.ticket import Ticket
from app.models.user import User

init_db()
with SessionLocal() as db:
    ticket_count = db.scalar(select(func.count(Ticket.id))) or 0
    users = {u.username: u.role for u in db.scalars(select(User)).all()}

if ticket_count < 1000:
    print(f'ERROR: Expected at least 1000 tickets, found {ticket_count}.', file=sys.stderr)
    sys.exit(1)
if 'admin' not in users or 'agent' not in users:
    print(f'ERROR: Sample users missing. Found: {list(users.keys())}', file=sys.stderr)
    sys.exit(1)

with TestClient(app) as client:
    resp = client.get('/health')
    if resp.status_code != 200 or resp.json().get('status') != 'ok':
        print(f'ERROR: Health check failed: {resp.status_code} {resp.text}', file=sys.stderr)
        sys.exit(1)

print(f'Verified OK: Python {sys.version.split()[0]}, tickets={ticket_count}, users={users}, health=ok')
"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Installation verification failed."
    exit 1
}
