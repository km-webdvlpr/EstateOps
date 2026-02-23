# Environment Strategy

## Profiles
1. `local`
- Purpose: developer workstation and synthetic demo.
- Required: `ENV=local`.
- Recommended: `ALLOW_DEMO_USERS=true`, `AUTO_SEED_ON_STARTUP=true`.
- JWT: may use local default (`local-dev-only-change-me`) from `.env.example`.

2. `staging`
- Purpose: pre-pilot hardening validation.
- Required: `ENV=staging`.
- Required: set unique `JWT_SECRET` via environment/secret manager.
- Required: `ALLOW_DEMO_USERS=false`.
- Required: `AUTO_SEED_ON_STARTUP=false` unless a controlled synthetic staging exercise is approved.

3. `prod` (out of scope for current MVP cycle)
- Required: `ENV=prod`.
- Required: managed secrets only, no demo users, no auto-seeding, no reset-on-startup.

## Seed and Migration Controls
- `AUTO_SEED_ON_STARTUP`: default-safe false in code, local can opt-in via `.env`.
- `RESET_DB_ON_STARTUP`: never enable outside disposable local environments.
- `ALLOW_DEMO_USERS`: local-only; disable in staging/prod.

## Secrets Rules
- Do not commit real secrets.
- Keep `.env.example` values non-sensitive.
- Inject real secrets with environment variables in CI/CD and runtime.
