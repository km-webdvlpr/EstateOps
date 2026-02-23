# Release Conventions

## Artifact Tagging
- Tag format: `estateops-v<major>.<minor>.<patch>`.
- Pre-release for pilot rehearsals: `estateops-v<major>.<minor>.<patch>-rc.<n>`.

## Release Notes Template
1. Scope
- What changed in auth, RBAC, testing, and operations.
2. Risk
- Known limitations and mitigations.
3. Verification
- Exact commands and pass/fail results.
4. Rollback
- Previous version/tag and rollback steps.

## Minimum Release Gate
- CI green for backend/frontend lint, tests, and frontend build.
- Go/No-Go checklist completed (`docs/GO_NO_GO.md`).
- No unresolved critical auth/privacy defects.
