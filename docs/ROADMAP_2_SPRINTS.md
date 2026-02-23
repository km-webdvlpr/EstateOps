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
