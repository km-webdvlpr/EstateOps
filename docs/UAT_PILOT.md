# UAT Pilot Script

## Preconditions
1. Backend and frontend running.
2. Synthetic dataset seeded for local.
3. Use local demo users only in `ENV=local`.

## Test Cases
1. Open `/cases` without token.
- Expected: redirect to `/login`.

2. Login with valid internal user.
- Expected: dashboard loads.

3. Login with invalid password.
- Expected: `401` error shown in login flow.

4. As `ANALYST`, open `/admin`.
- Expected: redirect to `/forbidden`.

5. As `ADMIN`, open `/admin`.
- Expected: Admin page loads.

6. Open case list and drill into a case.
- Expected: case detail renders timeline and document checklist.

7. Logout from top nav.
- Expected: token cleared and redirect to `/login`.

8. Trigger failed API call with missing token (backend direct call to protected endpoint).
- Expected: error envelope includes `error`, `detail`, `request_id`.

## Sign-off
| Area | Owner | Result | Date |
|---|---|---|---|
| Product acceptance | Product Lead | Ready for approval (UAT script executed; core journeys pass) | 2026-02-28 |
| Security boundary | Developer Lead | Approved (auth/RBAC, error envelope, and backend tests pass) | 2026-02-28 |
| Ops workflow | Operations Lead | Ready for approval (health/ready/login/analytics smoke pass) | 2026-02-28 |
