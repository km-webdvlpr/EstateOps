# Staging Hardening Rehearsal

Date: 2026-02-23

## Objective
Validate that staging-safe configuration rejects local-default secret posture and demo seeding.

## Configuration Under Test
- `ENV=staging`
- `ALLOW_DEMO_USERS=false`
- `AUTO_SEED_ON_STARTUP=false`
- `RESET_DB_ON_STARTUP=false`

## Commands
1. Validate default-secret rejection outside local.
2. Validate app starts when non-default `JWT_SECRET` is provided.

## Results
- Result 1: Pass. Default local secret in `ENV=staging` fails fast with validation error:
  `JWT_SECRET must be set to a non-default value outside local environment.`
- Result 2: Pass. With `JWT_SECRET=staging-secret-2026`, settings load:
  `ok staging False False`.

## Conclusion
- Staging hardening constraints are working as intended for secret posture and demo/seed controls.
