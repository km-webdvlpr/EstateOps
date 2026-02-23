# Privacy Boundary (MVP Pilot)

## Data Scope by Environment
- `local`: synthetic data only. Demo users and seeded synthetic estate records allowed.
- `staging`: synthetic data only unless formal pilot approval is issued with controls below.
- `prod`: out of scope for this MVP cycle.

## POPIA Control Baseline
1. Purpose limitation: process only data needed for estate workflow operations.
2. Data minimization: avoid unnecessary personal fields.
3. Access control: authenticated access with role-based authorization for sensitive operations.
4. Storage limitation: no long-term retention policy changes in MVP; pilot policy must be approved before real data.
5. Integrity/confidentiality: secret-managed JWT key, protected endpoints, and auditable errors.

## Audit Expectations
- Each API request emits request ID and structured log fields (path, method, status, duration, actor when available).
- Auth failures and RBAC denials are logged with request IDs.
- Document verification events are attributable to authenticated users.

## Synthetic-to-Real Pilot Transition Gate
- Security review complete.
- POPIA/legal sign-off complete.
- Data processing agreement and retention policy approved.
- Incident response runbook available.
