$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

Write-Host "[1/6] Checking Python 3.11+..."
$pyCheck = python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}'); sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Python 3.11 or newer is required on PATH. Found: $pyCheck"
    exit 1
}
Write-Host "Found Python $pyCheck"

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "[2/6] Creating virtual environment (.venv)..."
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to create virtual environment."
        exit 1
    }
} else {
    Write-Host "[2/6] Using existing virtual environment (.venv)."
}

Write-Host "[3/6] Installing Python dependencies..."
& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to upgrade pip."
    exit 1
}
& $VenvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to install dependencies from requirements.txt."
    exit 1
}

if (-not (Test-Path (Join-Path $ProjectRoot ".env"))) {
    Write-Host "[4/6] Creating .env from .env.example (no secrets included)..."
    Copy-Item (Join-Path $ProjectRoot ".env.example") (Join-Path $ProjectRoot ".env")
} else {
    Write-Host "[4/6] Keeping existing local .env file."
}

Write-Host "[5/6] Initializing database, loading 1000 sample tickets, and creating sample users..."
& $VenvPython -m scripts.seed
if ($LASTEXITCODE -ne 0) {
    Write-Error "Database initialization / seeding failed."
    exit 1
}

Write-Host "[6/6] Verifying installation..."
& (Join-Path $PSScriptRoot "verify_install.ps1")
if ($LASTEXITCODE -ne 0) {
    Write-Error "Installation verification failed."
    exit 1
}

Write-Host ""
Write-Host "Installation complete."
Write-Host ""
Write-Host "DEVELOPMENT/DEMO CREDENTIALS ONLY (change before real deployment):"
Write-Host ""
Write-Host "Demo Admin:"
Write-Host "Username: admin"
Write-Host "Password: AdminDemo!2026"
Write-Host ""
Write-Host "Demo Agent:"
Write-Host "Username: agent"
Write-Host "Password: AgentDemo!2026"
Write-Host ""
Write-Host "Application:"
Write-Host "http://127.0.0.1:8000"
Write-Host ""
Write-Host "Start the application with:"
Write-Host "  .\scripts\start.ps1"
