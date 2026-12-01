# Sticker Manager — Update
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "Updating dependencies and database migrations..." -ForegroundColor Green
& backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
Push-Location backend
& .venv\Scripts\alembic.exe upgrade head
Pop-Location

Push-Location frontend
npm install
npm run build
Pop-Location

Write-Host "Update complete." -ForegroundColor Green
