## Summary
- What changed:
- Why:

## Scope Check
- [ ] Scope aligns to internal-only MVP mode.
- [ ] No new feature surface added before hardening gates.

## Auth and RBAC Evidence
- [ ] Protected endpoints return 401 when unauthenticated.
- [ ] Role-restricted endpoints return 403 for wrong role.
- Evidence:

## Test Evidence
- [ ] Backend tests passed.
- [ ] Frontend e2e tests passed.
- [ ] Frontend lint and build passed.
- Commands + outputs:

## Privacy and Secrets
- [ ] No real secrets committed.
- [ ] `.env.example` updated if env behavior changed.

## Rollback Plan
- Previous commit/tag:
- Rollback command path:

## Risks
- Known issues:
- Mitigation:
