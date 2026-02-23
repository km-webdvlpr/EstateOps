# Pilot Go/No-Go Checklist

## 14-Item Execution Matrix
| # | Gate Item | Owner | Target Date | Status | Evidence |
|---|---|---|---|---|---|
| 1 | API access classification documented | Product Lead + Backend Lead | 2026-02-24 | Done | `docs/API_ACCESS_MATRIX.md` |
| 2 | Protected API rejects unauthenticated users (401) | Backend Lead | 2026-02-24 | Done | `backend/tests/test_auth_rbac.py` |
| 3 | Privileged actions reject wrong role (403) | Backend Lead | 2026-02-24 | Done | `backend/tests/test_auth_rbac.py` |
| 4 | Frontend route guards enforce auth | Frontend Lead | 2026-02-24 | Done | `frontend/src/routes/RequireAuth.tsx` |
| 5 | `JWT_SECRET` required outside local | Backend Lead | 2026-02-24 | Done | `backend/app/core/config.py` |
| 6 | `.env.example` safe defaults and no real secrets | Dev Lead | 2026-02-24 | Done | `backend/.env.example`, `frontend/.env.example` |
| 7 | Backend auth contract tests expanded (`/auth/me`, docs auth) | QA + Backend | 2026-02-24 | Done | `backend/tests/test_auth_contracts.py` |
| 8 | Frontend e2e auth boundary tests expanded (logout redirect) | QA + Frontend | 2026-02-24 | Done | `frontend/tests/e2e/smoke.spec.ts` |
| 9 | Frontend type/lint gate passing | Frontend Lead | 2026-02-24 | Done | `npm run lint` |
| 10 | Frontend production build passing | Frontend Lead | 2026-02-24 | Done | `npm run build` |
| 11 | CI pipeline running lint/test/build | DevOps | 2026-02-25 | Done | `.github/workflows/ci.yml` |
| 12 | Request ID + structured request logs | Backend Lead | 2026-02-24 | Done | `backend/app/core/observability.py` |
| 13 | Consistent API error schema in handlers | Backend Lead | 2026-02-24 | Done | `backend/app/core/errors.py` |
| 14 | Staging-safe seed/migration controls + rehearsal | Dev Lead | 2026-02-25 | Done | `docs/STAGING_REHEARSAL.md` |

## Decision Rule
- Go only when all 14 items are `Done` and no Sev-1/Sev-2 defects remain.
- No-Go if any item is incomplete or unverified.
