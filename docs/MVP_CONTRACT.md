# EstateOps MVP Contract (Pilot Cycle)

## Mode Selection
Chosen mode: **A) Internal ops tool (authenticated, role-based)**.

Reason: current backend and frontend are primarily operations-focused (portfolio analytics, case worklists, internal drill-down). Public tracking endpoints create a mixed security surface and conflict with pilot hardening goals.

## Primary Persona
- Operations Manager (internal) accountable for queue health, stuck-case reduction, and document verification throughput.

## Top 3 Workflows
1. Login and view portfolio health (backlog, risk, stuck cases, stage pressure).
2. Search/open a case and review timeline + document completeness.
3. Verify document status with role-gated actions and auditable API behavior.

## Success KPIs (Pilot Acceptance)
- 100% of internal endpoints require valid auth tokens.
- 100% of privileged actions enforce server-side RBAC.
- Zero critical auth regressions in automated tests (unauthenticated and wrong-role checks).
- Dashboard/core case flows load without 5xx errors in smoke/e2e tests.

## Privacy Boundary
- This cycle is synthetic-data-only for demo and pilot rehearsal.
- No production PII ingestion in this MVP cycle.
- POPIA controls and audit expectations are defined in `docs/PRIVACY_BOUNDARY.md`.

## Release Gate
- Auth + RBAC consistent end-to-end (backend + frontend guards).
- Secret/env policy enforced (no default production secrets; local demo creds only in local env).
- Critical test suite and CI pipeline green (lint, test, build for frontend and backend).
- Go/No-Go checklist satisfied (`docs/GO_NO_GO.md`).
