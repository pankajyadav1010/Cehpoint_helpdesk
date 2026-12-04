$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtual environment not found. Run .\scripts\install.ps1 first."
    exit 1
}

Write-Host "Starting Cehpoint Helpdesk at http://127.0.0.1:8000 ..."
& $VenvPython -m uvicorn app.main:app --reload
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
