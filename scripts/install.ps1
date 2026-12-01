# Sticker Manager — Windows 11 Installer
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "=== Sticker Manager Installer ===" -ForegroundColor Green

# Check Python & Node
python --version | Out-Null
node --version | Out-Null
npm --version | Out-Null

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example"
}

if (-not (Test-Path "backend\.venv")) {
    Write-Host "Creating Python virtual environment..."
    python -m venv backend\.venv
}

Write-Host "Installing backend dependencies..."
& backend\.venv\Scripts\python.exe -m pip install --upgrade pip
& backend\.venv\Scripts\pip.exe install -r backend\requirements.txt

if ($args -contains "--with-ai") {
    Write-Host "Installing optional local AI dependencies (RapidOCR + OpenCLIP)..."
    & backend\.venv\Scripts\pip.exe install -r backend\requirements-ai.txt
}

Write-Host "Running database migrations..."
Push-Location backend
& .venv\Scripts\alembic.exe upgrade head
Pop-Location

Write-Host "Installing frontend dependencies and building..."
Push-Location frontend
npm install
npm run build
Pop-Location

Write-Host "Installation complete! Run .\scripts\start.ps1 to launch Sticker Manager." -ForegroundColor Green
