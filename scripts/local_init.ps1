Param(
  [switch]$Reset
)

$ErrorActionPreference = "Stop"

if ($Reset) {
  Write-Host "Resetting containers and volumes..."
  docker compose down -v | Out-Null
}

Write-Host "Starting stack..."
docker compose up --build -d

Write-Host "Seeding synthetic data (idempotent)..."
@'
from sqlmodel import Session
from app.db import engine
from app.services.seed import seed_from_zip

with Session(engine) as s:
    print(seed_from_zip(s, '/data/estateops_synthetic_dataset.zip', create_demo_users=True))
'@ | docker compose exec -T -w /app backend sh -c "PYTHONPATH=/app python -"

Write-Host "Running health and auth smoke checks..."
$health = Invoke-RestMethod http://localhost:8012/health
if ($health.status -ne "ok") {
  throw "Health check failed"
}

$ready = Invoke-WebRequest http://localhost:8012/ready -UseBasicParsing
if ($ready.StatusCode -ne 200) {
  throw "Ready check failed with status $($ready.StatusCode)"
}

$body = @{ username = "analyst"; password = "Password123!" } | ConvertTo-Json
$login = Invoke-RestMethod -Method Post -Uri http://localhost:8012/auth/login -ContentType "application/json" -Body $body
if (-not $login.access_token) {
  throw "Login smoke failed"
}

$headers = @{ Authorization = "Bearer $($login.access_token)" }
$analytics = Invoke-RestMethod -Method Get -Uri http://localhost:8012/analytics/operations-control-tower -Headers $headers
if ($null -eq $analytics.total_active_cases) {
  throw "Analytics smoke failed"
}

Write-Host "Done."
Write-Host "Frontend: http://localhost:5178"
Write-Host "Backend:  http://localhost:8012"
Write-Host "Ready:    http://localhost:8012/ready"
Write-Host "Mailpit:  http://localhost:8025"
