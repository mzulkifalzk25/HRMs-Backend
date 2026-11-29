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
| G3 | Errors: `{"error": {"code", "message", "fields"}}`, `{"detail", "code"}` or a DRF field dict; `code` drives some UI (`already_decided`, `token_expired`, …) | Always `{"message": "<one string>"}`; no `code`, no field map. Validation errors read `"<field>: <message>"` (non-field errors have no prefix) | `ApiError` builds from `message` only; branch on HTTP status instead of `code`; show form errors as one form-level message |
| G4 | `204 No Content` for logout and password reset/confirm | `200` with `{"message", "data": null}` | Accept 200 (the client already treats 2xx as success) |
| G5 | Instants with millisecond precision | ISO 8601 with offset `+05:00`; microsecond precision on model timestamps | None if the instant schema accepts any ISO string with offset; otherwise allow 6 fractional digits |

## accounts (branch `feat/accounts`)

| # | Endpoint | Contract | Backend | Frontend change |
|---|---|---|---|---|
| A1 | `POST auth/login/`, `auth/token/refresh/` | `{access, user}` read **without** camelization | Same keys inside `data` | Read `data.access`, `data.user` |
| A2 | `POST auth/login/` failure | 401 `code: invalid_credentials` | 401 `{"message": "Email or password is incorrect."}` | Use status 401 |
| A3 | `POST auth/logout/` | Bearer + cookie | Cookie only (Bearer ignored), so an expired access token never blocks sign-out | None |
| A4 | `POST auth/password-reset/confirm/`, `auth/invitations/accept/` failures | 400 `code: token_invalid / token_expired / token_used` | 400 with message "This link is not valid / has expired / has already been used. Request a new one." | Show the message; to show the "expired" screen, call the validate endpoint (its `status` field is unchanged) |
| A5 | `GET auth/me/`, login user | `employee_code`, `designation`, `department` filled | `null` until the employees module adds the employee record | None (fields are nullable) |
| A6 | — | not in contract | **Added** `POST auth/password/change/` `{current_password, new_password}` → `{access, user}` + new cookie | Optional: no screen yet (contract S.6) |
| A7 | `POST auth/login/` for an account without a role (technical superuser) | not covered | 401 like a wrong password (D-041) | None |
