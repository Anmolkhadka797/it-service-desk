# API and data model

All authenticated requests use `Authorization: Bearer <token>`. Tokens are issued by the login endpoint and expire after eight hours. Login accepts a JSON email/password pair, returning a token and a user object; never include credentials in URLs or tickets.

| HTTP | Route | Access / purpose |
| --- | --- | --- |
| GET | /api/health | Public liveness |
| POST | /api/auth/login | Obtain a session token |
| GET | /api/auth/me | Current account |
| POST | /api/auth/logout | Revoke current session |
| GET | /api/tickets | All tickets for staff; own tickets for employees. Optional status, priority, q |
| POST | /api/tickets | Open request |
| GET | /api/tickets/{id} | Staff or ticket owner; includes comments |
| PATCH | /api/tickets/{id} | Staff status, priority and assignment |
| POST | /api/tickets/{id}/comments | Staff or owner, except closed tickets |
| GET/POST | /api/assets | Staff inventory and new equipment |
| PATCH | /api/assets/{id} | Staff location/status update |
| GET | /api/articles | Knowledge base for signed-in users |
| POST | /api/articles | Staff publish article |
| GET | /api/users | Staff account/assignee directory |
| POST | /api/users | Admin create account |
| GET | /api/audit | Staff, latest 200 recorded changes |

Errors return meaningful HTTP statuses: 401 unauthenticated, 403 insufficient role, 404 missing or unauthorized ticket, 409 conflicting record or invalid lifecycle transition, and 422 invalid request. API list responses are bounded at 500 records. All timestamps are Unix seconds.

## Relationships

```mermaid
erDiagram
  USERS ||--o{ SESSION_TOKENS : owns
  USERS ||--o{ TICKETS : requests
  USERS ||--o{ TICKETS : assigned
  ASSETS o|--o{ TICKETS : linked
  TICKETS ||--o{ COMMENTS : contains
  USERS ||--o{ COMMENTS : writes
  USERS ||--o{ ARTICLES : publishes
  USERS ||--o{ AUDIT_EVENTS : performs
```

The database stores unique emails and asset tags, foreign keys for ticket ownership and assignment, and indexed ticket status/priority fields. Authentication decisions are evaluated on the backend for each request. Audit events and domain writes commit in the same database transaction. Roles are deliberately fixed to three local-lab roles.
