# Roadmap (2 Sprints)

## Sprint 1: Hardening (Current)
Goal: make MVP pilot-ready with consistent auth, RBAC, tests, and delivery controls.

1. Freeze scope to internal authenticated tool.
2. Enforce backend auth + RBAC policy on all internal endpoints.
3. Wire frontend route and role guards.
4. Add backend auth/RBAC tests and frontend e2e permission tests.
5. Add CI pipeline for lint, test, build.
6. Add structured request logging with request IDs.
7. Add environment/release documentation and seed controls.

## Sprint 2: Pilot Features (After Hardening Gate)
Goal: improve operational outcomes without expanding security scope.

1. Ops-focused KPI refinements for stuck-case triage.
2. Reviewer workflow polish for document verification.
3. Performance optimization and pagination tuning for larger pilot datasets.
4. Pilot feedback loop and UX friction reduction.
5. Deployment checklist dry-run for staging pilot.

## Immediate TODO (1-14)
1. API access matrix completed.
2. Protected endpoint 401 checks verified.
3. Wrong-role 403 checks verified.
4. Frontend auth guards verified.
5. Non-local JWT secret enforcement verified.
6. `.env.example` safety check verified.
7. Backend auth contract tests expanded.
8. Frontend e2e permission tests expanded.
9. Frontend lint gate passing.
10. Frontend build gate passing.
11. CI workflow gate enabled.
12. Request-ID structured logging enabled.
13. Unified error schema verified.
14. Staging hardening rehearsal documented.

## Immediate TODO (Accepted Hidden P0 - Execute Now)
1. Enforce case stage transition integrity server-side.
2. Add SLA clock correctness tests for p50/p90 and RAG breach logic.
3. Add Master's Office dependency ledger (owner, follow-up due, reference, status).
4. Require blocker ownership fields (`owner_user_key`, `next_action`, `due_date`).
5. Expand immutable audit events for all sensitive case/document/status mutations.
6. Add notification reliability checks (sent/failed visibility, no silent failures).
7. Add mandatory readiness gates before case closure.
8. Add one-command pilot readiness smoke (`up + health + auth + analytics`).
