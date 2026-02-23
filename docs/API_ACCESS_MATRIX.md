# API Access Matrix (Internal Ops MVP)

## Public Endpoints
| Endpoint | Method | Purpose | Reason Public |
|---|---|---|---|
| `/health` | GET | Liveness check | Operational health checks |
| `/auth/login` | POST | JWT token issuance | Required for authentication bootstrap |

## Protected Endpoints (Auth Required)
| Endpoint Pattern | Method(s) | Access Role |
|---|---|---|
| `/auth/me` | GET | Internal roles |
| `/cases` | GET | Internal roles |
| `/cases/{case_ref}` | GET | Internal roles |
| `/cases/{case_ref}/stages` | GET | Internal roles |
| `/cases/{case_ref}/documents` | GET | Internal roles |
| `/stages/case/{case_ref}` | GET | Internal roles |
| `/documents/case/{case_ref}` | GET | Internal roles |
| `/analytics/*` | GET | Internal roles |

## Protected Endpoints (Role-Restricted)
| Endpoint | Method | Allowed Roles |
|---|---|---|
| `/documents/case/{case_ref}/verify` | POST | `ADMIN`, `OPS_MANAGER`, `REVIEWER` |

## Disabled in This MVP Mode
| Endpoint Pattern | Status | Reason |
|---|---|---|
| `/public/*` | Unmounted | Mode freeze is internal-only MVP |
