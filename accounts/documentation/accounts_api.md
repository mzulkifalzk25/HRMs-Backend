# Accounts API

Base paths: `/api/v1/auth/` (sessions, passwords, invitations) and `/api/v1/users/` (HR user
management). Every response follows the project convention:

- Success: `{"message": "...", "data": ...}`
- Error: `{"message": "...", "code": "..."}` (one string plus a stable snake_case code)

Every account except the platform superuser belongs to one organization (tenant). All user
management is limited to the caller's organization; other organizations' users answer 404.

The refresh token is never in a response body. It is set as an httpOnly cookie named `refresh`,
path `/api/v1/auth/`, `SameSite=Lax`, `Secure` when `AUTH_COOKIE_SECURE=true` (always in production).
Clients must send credentials (`credentials: 'include'`) on login, refresh and logout.

## Session user object

```json
{
  "id": "00000000-0000-4000-8000-000000000006",
  "email": "ali.demo@formbaxhr.test",
  "first_name": "Ali",
  "last_name": "Demo",
  "role": "employee",
  "employee_code": null,
  "designation": null,
  "department": null,
  "must_change_password": false
}
```

`must_change_password` (added) is `true` while the person still uses the emailed temporary
password; the frontend must then show a "choose your password" screen.

`role` ∈ `hr_admin`, `manager`, `senior_pm`, `associate_pm`, `team_lead`, `employee`.
`department` is the name of the user's department (null if none). `employee_code` and `designation` come from the employee record (employees module); null until it exists.

## Endpoints

| Method | Path | Auth | Roles | Body | Success | Errors |
|---|---|---|---|---|---|---|
| POST | `login/` | none (throttled 5/min) | active accounts with a role in an active organization | `{email, password}` | 200 `{access, user}` + refresh cookie | 400 validation, 401 `invalid_credentials` (also invited, deactivated and role-less accounts), 403 `organization_suspended` (only after a correct password), 429 |
| POST | `token/refresh/` | refresh cookie | any signed-in role | — | 200 `{access, user}` + new cookie; old refresh token blacklisted | 401 `session_expired`: missing/expired/blacklisted cookie, deactivated account or suspended organization (cookie cleared) |
| POST | `logout/` | refresh cookie (no Bearer needed) | anyone | — | 200 `data: null`, refresh token blacklisted, cookie cleared | none |
| GET | `me/` | Bearer | all six roles | — | 200 user object | 401 `not_authenticated` (no token, deactivated account, suspended organization, platform superuser) |
| POST | `password/change/` | Bearer | all six roles | `{current_password, new_password}` | 200 `{access, user}` + new cookie; all other sessions ended | 400 wrong current password, same password, weak password |
| POST | `password-reset/` | none (throttled 5/min) | anyone | `{email}` | 200 same message whether or not the account exists | 400 invalid email, 429 |
| POST | `password-reset/validate/` | none | anyone | `{token}` | 200 `{status, email}`; status ∈ valid, invalid, expired, used; email only when valid | 400 missing token |
| POST | `password-reset/confirm/` | none | link holder | `{token, password}` | 200; link used up; all sessions ended | 400 invalid/expired/used link, weak password |
| POST | `invitations/validate/` | none | anyone | `{token}` | 200 `{status, email}` | 400 missing token |
| POST | `invitations/accept/` | none | invited person | `{token, password}` | 200; account activated; link used up | 400 invalid/expired/used link, weak password |

## Rules

- Email is the username, stored lowercase. Lookups go through `User.api_objects` (soft-deleted accounts excluded).
- **Credentials by email** (decided 2026-12-01, replaces the set-password link for new accounts): creating an account sets a random temporary password (`xxxx-xxxx-xxxx`, about 70 bits) and emails the login email and that password after commit. The account can sign in at once but has `must_change_password = true`: every API call except `auth/me/`, `auth/password/change/`, `auth/logout/` and `auth/token/refresh/` answers **403 `password_change_required`** until the person sets their own password (change, reset or invitation accept all clear the flag). Only hashes are stored; HR never sees the password. Invitation links issued earlier keep working until they expire.
- Email delivery: SMTP settings from `.env` (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`/`EMAIL_USE_SSL`, `DEFAULT_FROM_EMAIL`); without `EMAIL_HOST` emails are printed to the console.
- The platform superuser has no role and no organization; it uses Django admin only and every tenant API refuses its tokens (D-041).
- Suspending an organization (Django admin) refuses login and makes existing access and refresh tokens fail.
- Passwords: Django validators (min 8, not common, not only digits, not similar to the user), max 128 characters.
- Reset links live 1 hour; invitation links 72 hours (provisional, Q-AUTH-02). Issuing a new link retires older unused ones. Only SHA-256 hashes of link tokens are stored.
- Access tokens live 10 minutes; refresh tokens 7 days, rotated on every refresh, old ones blacklisted.
- Other modules create people through `accounts.domain.services.users.create_org_user(...)` and give them a login through `accounts.domain.services.credentials.send_credentials(user)`.

## User management (HR only, own organization)

| Method | Path | Body / query | Success | Errors |
|---|---|---|---|---|
| GET | `users/` | `?page`, `?page_size` (max 100), `?role`, `?status` (`invited`, `active`, `inactive`), `?department` (id), `?search` (name or email) | 200 page of users | 400 `validation_error` (bad filter) |
| POST | `users/` | `{email, first_name, last_name, role, department_id}` | 201 user (`status: invited`); credentials emailed on commit | 400 `email_taken`, `department_invalid`, `validation_error` |
| GET | `users/{id}/` | — | 200 user | 404 `user_not_found` |
| PATCH | `users/{id}/` | any of `{first_name, last_name, role, department_id}` | 200 user | 400 `cannot_change_own_role`, `department_invalid`, `validation_error`; 404 |
| POST | `users/{id}/deactivate/` | — | 200 user (`status: inactive`); sessions ended, pending link retired | 400 `cannot_deactivate_self`; 409 `already_inactive`; 404 |
| POST | `users/{id}/resend-invitation/` | — | 200 user; a new temporary password is emailed, the old one and older links stop working | 409 `not_invited`; 404 |

User object: `{id, email, first_name, last_name, role, department_id, status, last_login, created_at}`. Each person belongs to one active department of the organization (the first HR user created at onboarding has none until HR sets it).
Other roles get 403 `permission_denied`; anonymous 401. Users are never deleted (`DELETE` → 405).

## Error codes

| Code | Status | When |
|---|---|---|
| `validation_error` | 400 | Body or query failed validation (message: `"<field>: <reason>"`) |
| `not_authenticated` | 401 | Missing/invalid access token, or the account/organization can no longer sign in |
| `invalid_credentials` | 401 | Login failed (same for every reason) |
| `session_expired` | 401 | Refresh cookie missing, expired, rotated away or blacklisted |
| `organization_suspended` | 403 | Correct password, organization suspended |
| `permission_denied` | 403 | Role not allowed |
| `throttled` | 429 | Too many login / reset attempts |
| `wrong_current_password`, `password_unchanged`, `password_invalid` | 400 | Password change / reset / invitation |
| `token_invalid`, `token_expired`, `token_used` | 400 | Reset or invitation link |
| `email_taken` | 400 | Email already belongs to an account (emails are global) |
| `user_not_found` | 404 | Unknown id or another organization's user |
| `cannot_change_own_role`, `cannot_deactivate_self` | 400 | HR acting on their own account |
| `already_inactive`, `not_invited` | 409 | State conflicts |
| `password_change_required` | 403 | Signed in with the emailed temporary password; choose your own first |
