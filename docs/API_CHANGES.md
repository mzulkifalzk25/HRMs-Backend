# API changes the frontend must adopt

The frontend was built against the contract in `HRMs-Frontend/docs/API_INTEGRATION.md` (mock services).
The backend follows its own response convention, so the frontend service layer (`src/services/api/`,
`src/features/*/api/*.http.ts`) needs the changes listed here before switching
`VITE_USE_MOCK_API=false`. Newest module last.

## Global (all modules)

| # | Contract (frontend today) | Backend | Frontend change |
|---|---|---|---|
| G1 | Success bodies are the resource itself (object, array or page) | Wrapped: `{"message": "...", "data": <resource>}` | Unwrap `data` in the HTTP client before Zod parsing |
| G2 | Paginated lists `{count, next, previous, results}` | `{"message", "data": {count, next, previous, results}}` | Covered by G1 |
| G3 | Errors: `{"error": {"code", "message", "fields"}}`, `{"detail", "code"}` or a DRF field dict | `{"message": "<one string>", "code": "<snake_case>"}`; no field map. Validation errors read `"<field>: <message>"` with code `validation_error`. Codes are documented per app (`<app>/documentation/<app>_api.md`) | `ApiError` reads `message` and `code` from the top level; show form errors as one form-level message |
| G4 | `204 No Content` for logout and password reset/confirm | `200` with `{"message", "data": null}` | Accept 200 (the client already treats 2xx as success) |
| G5 | Instants with millisecond precision | ISO 8601 with offset `+05:00`; microsecond precision on model timestamps | None if the instant schema accepts any ISO string with offset; otherwise allow 6 fractional digits |

## accounts (branch `feat/accounts`)

| # | Endpoint | Contract | Backend | Frontend change |
|---|---|---|---|---|
| A1 | `POST auth/login/`, `auth/token/refresh/` | `{access, user}` read **without** camelization | Same keys inside `data` | Read `data.access`, `data.user` |
| A2 | `POST auth/login/` failure | 401 `code: invalid_credentials` | 401 `{"message": "Email or password is incorrect.", "code": "invalid_credentials"}` | None beyond G3 |
| A3 | `POST auth/logout/` | Bearer + cookie | Cookie only (Bearer ignored), so an expired access token never blocks sign-out | None |
| A4 | `POST auth/password-reset/confirm/`, `auth/invitations/accept/` failures | 400 `code: token_invalid / token_expired / token_used` | 400 with codes `token_invalid`, `token_expired`, `token_used` (same as the contract) | None beyond G3 |
| A5 | `GET auth/me/`, login user | `employee_code`, `designation`, `department` filled | `null` until the employees module adds the employee record | None (fields are nullable) |
| A6 | — | not in contract | **Added** `POST auth/password/change/` `{current_password, new_password}` → `{access, user}` + new cookie | Optional: no screen yet (contract S.6) |
| A7 | `POST auth/login/` for an account without a role (platform superuser) | not covered | 401 like a wrong password (D-041) | None |

## organizations (branch `feat/organizations`)

| # | Endpoint | Contract | Backend | Frontend change |
|---|---|---|---|---|
| O1 | all | single company (D-084, Q-ORG-02) | **Multi-tenant**: every account belongs to an organization; data is scoped to the caller's organization; other organizations' ids answer 404 | None (the organization is never sent by the client) |
| O2 | `POST auth/login/` | not covered | 403 `organization_suspended` after a correct password when the organization is suspended; existing tokens then answer 401 | Show the message on the login page |
| O3 | — | not in contract | **Added** HR user management: `GET/POST users/`, `GET/PATCH users/{id}/`, `POST users/{id}/deactivate/`, `POST users/{id}/resend-invitation/` (see `accounts/documentation/accounts_api.md`) | Optional until the employees module (D. `employees/`) wraps people; the employee id will equal the user id |
| O4 | — | not in contract | Organizations are created only in Django admin by the platform superuser; there is no organization API | None |
| O5 | invitation email | not covered | Contains the organization name, the login email and the 72 h link | None |
