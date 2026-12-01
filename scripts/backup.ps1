# Sticker Manager — Offline Backup
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Push-Location backend
$out = & .venv\Scripts\python.exe -c "from app.services.backup_service import create_full_backup; print(create_full_backup())"
Pop-Location
Write-Host "Backup created: $out" -ForegroundColor Green
