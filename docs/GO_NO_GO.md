# Pilot Go/No-Go Checklist

## Security and Access
- [ ] All non-auth API endpoints are explicitly classified as protected or public.
- [ ] Protected endpoints reject unauthenticated requests (401).
- [ ] Privileged operations reject wrong roles (403).
- [ ] Frontend route guards block unauthenticated users from internal pages.

## Secrets and Environments
- [ ] `JWT_SECRET` is required outside local development.
- [ ] No real secrets committed to repository.
- [ ] `.env.example` files are accurate for local bootstrapping.

## Quality Gate
- [ ] Backend auth/RBAC/API tests passing.
- [ ] Frontend e2e auth boundary tests passing.
- [ ] Frontend build passes.
- [ ] CI pipeline passes lint, test, and build.

## Operability
- [ ] Structured request logging with request ID enabled.
- [ ] Consistent error response schema across handled errors.
- [ ] Seed/migration controls are safe for staging/prod.

## Decision
- Go if every checkbox is complete and no Sev-1/Sev-2 defects remain.
- No-Go if any auth, privacy, or CI quality gate fails.
