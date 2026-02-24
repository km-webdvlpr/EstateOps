# EstateOps Intelligence Platform (MVP)

EstateOps is a light operational dashboard for synthetic deceased-estate workflow data.
This setup runs locally through Docker Compose only.

## Ports
- Frontend: `http://localhost:5178`
- Backend: `http://localhost:8012`
- Health: `http://localhost:8012/health`
- Postgres: `localhost:55433`
- Adminer: `http://localhost:18081`
- Mailpit UI (email inbox): `http://localhost:8025`

## Quick Start (PowerShell)
```powershell
cd "C:\Users\Lenovo\OneDrive\Documents\PROJECTS 2026\SuccessorX 2026\estateops-v1"
Copy-Item .env.example .env -ErrorAction SilentlyContinue
Copy-Item backend\.env.example backend\.env -ErrorAction SilentlyContinue
Copy-Item frontend\.env.example frontend\.env -ErrorAction SilentlyContinue

docker compose up --build -d
```

## One-Command Local Init
```powershell
.\scripts\local_init.ps1
```

## Verify
```powershell
Invoke-RestMethod http://localhost:8012/health
Invoke-RestMethod http://localhost:8012/ready
Invoke-RestMethod "http://localhost:8012/cases?limit=5&offset=0"
Invoke-RestMethod http://localhost:8012/analytics/portfolio
```

## Open
- Frontend: `http://localhost:5178`
- Adminer: `http://localhost:18081`
- Public family tracking page: `http://localhost:5178/track`
- Mailpit inbox: `http://localhost:8025`

## Email Notifications (Local)
- Local SMTP is provided by Mailpit.
- Backend sends case update notifications when:
  - case status changes (`POST /ops/cases/{case_ref}/status`)
  - blocker create/update
  - document verification changes
- Manage subscriptions:
  - `POST /ops/notifications/subscriptions`
  - `GET /ops/notifications/subscriptions/{case_ref}`
  - `PATCH /ops/notifications/subscriptions/{subscription_id}`

## Login (Internal MVP)
- UI redirects unauthenticated users to `/login`.
- Local demo users (when `ALLOW_DEMO_USERS=true`): `analyst` and `admin`
- Local demo password: `Password123!`

## Seed Behavior
- Default startup is fast (`AUTO_SEED_ON_STARTUP=false`).
- Seed runs on backend startup when `AUTO_SEED_ON_STARTUP=true`.
- Seed input is synthetic only: `data/estateops_synthetic_dataset.zip`.
- If you reset volumes, seed once after startup:
```powershell
docker compose exec backend python -c "from sqlmodel import Session; from app.db import engine; from app.services.seed import seed_from_zip; s=Session(engine); print(seed_from_zip(s, '/data/estateops_synthetic_dataset.zip', create_demo_users=True)); s.close()"
```
- To hard reset local DB + reseed:
```powershell
docker compose down -v
docker compose up --build -d
```

## POPIA Safety
- Synthetic dataset only.
- No real SA ID numbers, real addresses, real phone numbers, or real personal documents.
