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

7. Ticket: Enforce case state machine integrity
- Priority: P0
- Owner Role: Backend Lead
- Estimate: 1 day
- Outcome: no illegal stage jumps; all stage transitions validated server-side.

8. Ticket: SLA clock correctness and breach math contract tests
- Priority: P0
- Owner Role: Backend + QA
- Estimate: 1 day
- Outcome: p50/p90, expected-day and RAG breach signals are correct and test-proven.

9. Ticket: Master's Office dependency ledger (manual provider)
- Priority: P0
- Owner Role: Backend + Product
- Estimate: 1.5 days
- Outcome: each external dependency has owner, follow-up date, reference and status.

10. Ticket: Blocker ownership contract (owner + next action + due date required)
- Priority: P0
- Owner Role: Backend + Frontend
- Estimate: 1 day
- Outcome: no orphan blockers; every blocker is actionable.

11. Ticket: Immutable audit coverage for sensitive case updates
- Priority: P0
- Owner Role: Backend Lead
- Estimate: 1 day
- Outcome: all sensitive updates capture actor, request_id and before/after payload.

12. Ticket: Notification reliability monitoring
- Priority: P0
- Owner Role: Backend + QA
- Estimate: 0.5 day
- Outcome: delivery status visibility (sent/failed) with no silent failures.

13. Ticket: Mandatory readiness gates before case closure
- Priority: P0
- Owner Role: Backend + Product
- Estimate: 1 day
- Outcome: closure blocked until mandatory docs, approvals and reconciliations are complete.

14. Ticket: One-command pilot readiness smoke
- Priority: P0
- Owner Role: DevOps + QA
- Estimate: 0.5 day
- Outcome: repeatable local/staging verification (`up + health + auth + core smoke`).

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
