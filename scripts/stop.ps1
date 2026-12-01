# Sticker Manager — Stop Application
$Root = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $Root "storage\server.pid"

if (Test-Path $PidFile) {
    $PidVal = [int](Get-Content $PidFile)
    Stop-Process -Id $PidVal -Force -ErrorAction SilentlyContinue
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    Write-Host "Sticker Manager (PID $PidVal) stopped." -ForegroundColor Yellow
} else {
    Write-Host "No running server PID file found."
}
