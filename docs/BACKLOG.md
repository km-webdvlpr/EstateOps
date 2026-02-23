# Outcome-Based Backlog

## P0 (Must ship in hardening cycle)
1. Ticket: Enforce internal API auth and RBAC consistency
- Priority: P0
- Owner Role: Backend Lead
- Estimate: 1.5 days
- Outcome: zero unprotected internal data endpoints.

2. Ticket: Wire frontend authentication and role route guards
- Priority: P0
- Owner Role: Frontend Lead
- Estimate: 1 day
- Outcome: unauthorized users cannot access internal routes.

3. Ticket: Add backend auth/RBAC and analytics contract tests
- Priority: P0
- Owner Role: QA/Backend
- Estimate: 1 day
- Outcome: critical auth regressions blocked pre-merge.

4. Ticket: Expand Playwright for permission boundaries
- Priority: P0
- Owner Role: QA/Frontend
- Estimate: 1 day
- Outcome: e2e coverage for unauthorized and wrong-role scenarios.

5. Ticket: CI pipeline (lint + test + build, backend + frontend)
- Priority: P0
- Owner Role: DevOps
- Estimate: 0.5 day
- Outcome: release quality gates automated.

6. Ticket: Structured logging with request IDs and unified error envelope
- Priority: P0
- Owner Role: Backend Lead
- Estimate: 1 day
- Outcome: traceable failures and audit-ready logs.

## P1 (Sprint 2 after hardening gate)
1. Ticket: Case queue triage enhancements for stuck-case reduction
- Priority: P1
- Owner Role: Product + Frontend
- Estimate: 2 days
- Outcome: faster prioritization by ops managers.

2. Ticket: Reviewer workflow acceleration for document verification
- Priority: P1
- Owner Role: Product + Backend + Frontend
- Estimate: 2 days
- Outcome: reduced verification turnaround.
