# Sticker Manager — Start Application
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$BindHost = "127.0.0.1"
$Port = 8000
if (Test-Path ".env") {
    Get-Content ".env" | ForEach-Object {
        if ($_ -match "^HOST=(.+)$") { $BindHost = $Matches[1].Trim() }
        if ($_ -match "^PORT=(\d+)$") { $Port = [int]$Matches[1].Trim() }
    }
}

Write-Host "Starting Sticker Manager on http://${BindHost}:${Port} ..." -ForegroundColor Green
Push-Location backend
$proc = Start-Process -FilePath ".venv\Scripts\uvicorn.exe" `
    -ArgumentList "app.main:app", "--host", $BindHost, "--port", "$Port" `
    -PassThru -NoNewWindow:$false
Pop-Location

$proc.Id | Out-File -FilePath "storage\server.pid" -Encoding ascii
Start-Sleep -Seconds 2
Start-Process "http://${BindHost}:${Port}"
Write-Host "Sticker Manager started (PID $($proc.Id)). Use .\scripts\stop.ps1 to stop." -ForegroundColor Cyan
