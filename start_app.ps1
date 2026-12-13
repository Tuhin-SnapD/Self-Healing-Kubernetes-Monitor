# Start the Self-Healing Kubernetes Monitor in local development mode.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$localPython = Join-Path $PSScriptRoot 'venv\Scripts\python.exe'
if (Test-Path $localPython) {
    $pythonCommand = $localPython
} else {
    $pythonCommand = (Get-Command python -ErrorAction Stop).Source
}

Write-Host "Starting Self-Healing Kubernetes Monitor..." -ForegroundColor Cyan
Write-Host "Dashboard: http://127.0.0.1:5000" -ForegroundColor Green
Write-Host "Local mode works without Kubernetes; healing turns on when a cluster is configured." -ForegroundColor Yellow
Write-Host "Press Ctrl+C to stop" -ForegroundColor Yellow

& $pythonCommand -m src.main

