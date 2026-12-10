# Meridian CRM Local Development Launcher (Windows PowerShell)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating Python virtual environment..." -ForegroundColor Cyan
    python -m venv .venv
    .\.venv\Scripts\pip.exe install -r backend\requirements.txt
}

.\.venv\Scripts\python.exe backend\manage.py migrate
.\.venv\Scripts\python.exe backend\manage.py seed_crm_data
Write-Host "Starting Meridian CRM at http://127.0.0.1:8000 ..." -ForegroundColor Green
.\.venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8000
