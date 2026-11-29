# Accounts API

Base path: `/api/v1/auth/`. Every response follows the project convention:

- Success: `{"message": "...", "data": ...}`
- Error: `{"message": "..."}` (one string)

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
  "department": null
}
```

`role` ∈ `hr_admin`, `manager`, `senior_pm`, `associate_pm`, `team_lead`, `employee`.
`employee_code`, `designation` and `department` come from the employee record (employees module); null until it exists.

## Endpoints

| Method | Path | Auth | Roles | Body | Success | Errors |
|---|---|---|---|---|---|---|
| POST | `login/` | none (throttled 5/min) | active accounts with a role | `{email, password}` | 200 `{access, user}` + refresh cookie | 400 validation, 401 "Email or password is incorrect." (also for invited, deactivated and role-less accounts), 429 |
| POST | `token/refresh/` | refresh cookie | any signed-in role | — | 200 `{access, user}` + new cookie; old refresh token blacklisted | 401 missing/expired/blacklisted cookie or deactivated account (cookie cleared) |
| POST | `logout/` | refresh cookie (no Bearer needed) | anyone | — | 200 `data: null`, refresh token blacklisted, cookie cleared | none |
| GET | `me/` | Bearer | all six roles | — | 200 user object | 401 not signed in, 403 account without a role |
| POST | `password/change/` | Bearer | all six roles | `{current_password, new_password}` | 200 `{access, user}` + new cookie; all other sessions ended | 400 wrong current password, same password, weak password |
| POST | `password-reset/` | none (throttled 5/min) | anyone | `{email}` | 200 same message whether or not the account exists | 400 invalid email, 429 |
| POST | `password-reset/validate/` | none | anyone | `{token}` | 200 `{status, email}`; status ∈ valid, invalid, expired, used; email only when valid | 400 missing token |
| POST | `password-reset/confirm/` | none | link holder | `{token, password}` | 200; link used up; all sessions ended | 400 invalid/expired/used link, weak password |
| POST | `invitations/validate/` | none | anyone | `{token}` | 200 `{status, email}` | 400 missing token |
| POST | `invitations/accept/` | none | invited person | `{token, password}` | 200; account activated; link used up | 400 invalid/expired/used link, weak password |

## Rules

- Email is the username, stored lowercase. Lookups go through `User.api_objects` (soft-deleted accounts excluded).
- New accounts are inactive with an unusable password; the invitation link sets the password and activates the account.
- The technical superuser has no role and uses Django admin only; the API refuses it (D-041).
- Passwords: Django validators (min 8, not common, not only digits, not similar to the user), max 128 characters.
- Reset links live 1 hour; invitation links 72 hours (provisional, Q-AUTH-02). Issuing a new link retires older unused ones. Only SHA-256 hashes of link tokens are stored.
- Access tokens live 10 minutes; refresh tokens 7 days, rotated on every refresh, old ones blacklisted.
- Other modules invite people through `apps.accounts.domain.services.invitations.invite_user(user)`.
