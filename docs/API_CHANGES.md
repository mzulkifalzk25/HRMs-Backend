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
| A5 | `GET auth/me/`, login user | `employee_code`, `designation`, `department` filled | `department` filled from the user's department; `employee_code`, `designation` `null` until the employees module | None (fields are nullable) |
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

## departments (branch `feat/departments`)

| # | Endpoint | Contract | Backend | Frontend change |
|---|---|---|---|---|
| DP1 | `GET departments/` | plain array | `{"message", "data": [ … ]}` (array inside `data`, still not paginated) | Covered by G1 |
| DP2 | `PATCH departments/{id}/` | uniqueness errors as field errors | 400 codes `department_name_taken`, `department_code_taken` | Covered by G3 |
| DP3 | — | nothing is deleted (R-008) | **Added** `DELETE departments/{id}/` for empty departments only (409 `department_in_use` otherwise), because HR may delete seeded defaults | Optional: no delete button yet |
| DP4 | — | departments are set up by HR | **Added** seeding: new organizations start with Frontend, Backend, Project Management, Management, Office Staff | None |
| DP5 | `POST users/` (added in O3) | — | `department_id` is now **required** on create; `PATCH` accepts it; user objects include `department_id`; list filter `?department=` | Send `department_id` when creating people |

## employees, teams, projects, audit (branch `feat/employees`)

| # | Endpoint | Contract | Backend | Frontend change |
|---|---|---|---|---|
| E1 | `GET employees/` | page `{count, next, previous, results}` | Inside `data` (G1); `page_size` up to 5000 | Covered by G1 |
| E2 | all employee errors | field map (`email`, `manager_ids`, …) | One message + code: `email_taken`, `department_invalid`, `designation_invalid`, `manager_invalid`, `manager_self`, `reporting_loop`, `team_invalid`, `project_invalid`, `cannot_change_own_role`, `cannot_deactivate_self` | Covered by G3 (form-level message) |
| E3 | `employee_code` | format open (mock `FBX-####`) | `EMP-0001`, sequential per organization (Q-ORG-01) | None |
| E4 | `POST employees/{id}/deactivate/`, `activate/` on an already inactive / not inactive person | not covered | 409 `already_inactive` / `not_inactive` | None |
| E5 | `POST employees/{id}/activate/` for someone who never accepted the invitation | `status: invited` | Same, and a **fresh invitation email** is sent (deactivation retired the old link) | None |
| E6 | `employee.id` | UUID | Equals the user id (`auth/me` `id`) | None |
| E7 | `POST users/` (O3) | — | Creates an account **without** an employee record; use `POST employees/` for people | Do not use `users/` to add people |
| E8 | `teams/`, `projects/` | plain arrays | `{"message", "data": [ … ]}`; errors `team_name_taken`, `team_lead_invalid`, `team_member_invalid`, `project_code_taken`, `senior_pm_invalid`, `associate_pm_invalid` | Covered by G1/G3 |
| E9 | `designations/` | plain array | Inside `data`; error `designation_title_taken` | Covered by G1/G3 |
| E10 | `GET audit/` | `at` with milliseconds | Microseconds (G5) | Covered by G5 |
| E11 | scope | C.1 | Ported from the mock `scopeFor`: every non-HR, non-employee role also sees direct and indirect reports | None |

## settings (branch `feat/settings`)

| # | Endpoint | Contract | Backend | Frontend change |
|---|---|---|---|---|
| K1 | all `settings/…` | settings object | Inside `data` (G1) | Covered by G1 |
| K2 | `default_allocation` | `{"medical_sick": …}` | Same keys; the frontend camelizes them to `medicalSick` (mismatch S.2) | Fix S.2 in the settings schema |
| K3 | `POST settings/holidays/` duplicate date | field error `date` | 400 `holiday_date_taken` | Covered by G3 |
| K4 | `DELETE settings/holidays/{id}/` unknown | 404 `not_found` | 404 `holiday_not_found` | None |
| K5 | `company.timezone` | fixed `Asia/Karachi` | The organization's zone (default `Asia/Karachi`) | None |

## notifications and announcements (branch `feat/notifications`)

| # | Endpoint | Contract | Backend | Frontend change |
|---|---|---|---|---|
| N1 | `GET notifications/unread-count/` | `{count}` | `{"message", "data": {"count"}}` | Covered by G1 |
| N2 | `POST notifications/read-all/` | `{updated}` | Inside `data` | Covered by G1 |
| N3 | `PUT notifications/preferences/` non-mutable type | field error `muted` | 400 `type_not_mutable` | Covered by G3 |
| N4 | `POST announcements/` | field errors `audience`, `expires_on` | 400 `audience_invalid`, `expiry_in_past` | Covered by G3 |
| N5 | `POST notifications/{id}/read/` someone else's | 404 `not_found` | 404 `notification_not_found` | None |

## attendance (branch `feat/attendance`)

| # | Endpoint | Contract | Backend | Frontend change |
|---|---|---|---|---|
| AT1 | all | — | Inside `data` (G1); `attendance/me/` and corrections history are arrays inside `data` | Covered by G1 |
| AT2 | instants | `…09:20:00.000+05:00` | `…09:20:00+05:00` (no fraction when zero) or 6 fractional digits (G5) | Accept any ISO 8601 with offset |
| AT3 | F7 errors | field errors `reason`, `check_in_at`, `check_out_at` | One message + code: `reason_required`, `check_in_required`, `time_not_on_day`, `check_out_before_check_in` | Covered by G3 |
| AT4 | F11/F13 errors | field errors `date`, `reason`, `note` | Codes `date_in_future`, `reason_required`, `note_required` (plus the F7 time codes) | Covered by G3 |
| AT5 | F10 | `scope` optional | `scope` is **required** (`mine` or `to_review`) | Always send `scope` (the frontend already does) |
| AT6 | unknown ids | `not_found` | `attendance_not_found`, `request_not_found` | None |
| AT7 | reminders | job | `manage.py send_attendance_reminders` (cron, idempotent) | None |

## leave (branch `feat/leave`)

| # | Endpoint | Contract | Backend | Frontend change |
|---|---|---|---|---|
| L1 | all | — | Inside `data` (G1); arrays inside `data` | Covered by G1 |
| L2 | G6 errors | field errors `leave_type`, `start_date`, `end_date`, `requested_days`, `reason`, `attachment`, `manager_ids` | One message + code (see `leave/documentation/leave_api.md`) | Covered by G3 |
| L3 | G9 errors | field error `comment` | 400 `comment_required` | Covered by G3 |
| L4 | G3 errors | field errors `days`, `reason` | 400 `days_invalid`, `below_used`, `reason_required` | Covered by G3 |
| L5 | unknown request | `not_found` | `leave_not_found` | None |
| L6 | attachments | content type from the client | Sniffed from the file's first bytes; the name must end in .pdf/.jpg/.jpeg/.png | None |
| L7 | `LeaveBalance` model (M) | balance rows | Not stored: balances are computed from the ledger; the employee row is locked instead | None |
| L8 | first allocation | on employee create | Created lazily on the first balance read/submission of a year (same result) | None |

## imports (branch `feat/imports`)

| # | Endpoint | Contract | Backend | Frontend change |
|---|---|---|---|---|
| I-1 | I1 errors | field error `file` | One message + code: `file_invalid`, `file_empty`, `file_too_large`, `too_many_rows` | Covered by G3 |
| I-2 | I5 errors | field errors per mapping key | 400 `mapping_invalid`, message `"<Field label>: <problem>"` (first problem only); `update_not_allowed` | Show the message at form level |
| I-3 | `failed` status | nothing created/updated with errors | Same; a failed job cannot be run again (409 `already_executed`) | None |
| I-4 | dependencies | — | `openpyxl`, `xlrd` added to `requirements.txt` (was `requirements/base.txt`) | None |

## reports and dashboards (branch `feat/reports`)

| # | Endpoint | Contract | Backend | Frontend change |
|---|---|---|---|---|
| R1 | `reports/*` | report objects | Inside `data` (G1) | Covered by G1 |
| R2 | `reports/leave` `approved_days`, `remaining` | maps keyed by leave type | Same keys; camelized by the frontend (mismatch S.2) | Fix S.2 in the report schema |
| R3 | `reports/*` without `from`/`to` | required | 400 `validation_error` | None |
| R4 | `dashboard/*` | superseded fields still required (S.4) | All returned, filled from live data | Optional: slim the schemas |
| R5 | `dashboard/*` `recent_activity` | not specified | Last 10 audit entries (HR: organization; employee: about themselves) | None |
| R6 | `team[].designation` | string | `—` when the person has no designation | None |

## employee records and accounts (branch `feat/employee-records`)

| # | Endpoint | Contract | Backend | Frontend change |
|---|---|---|---|---|
| ER1 | — | not in contract | **Added** `POST employees/import/` (HR sheet, multipart `file`, `dry_run`, `department_id`) creating records without accounts | Optional: an "Import HR sheet" button with a preview step |
| ER2 | — | not in contract | **Added** `POST employees/accounts/` `{employee_ids}` or `{all_without_account: true}`, `resend` | Optional: "Create accounts" bulk action on the directory |
| ER3 | employee profile and directory rows | no account field | **Added** `account` ∈ `none`, `invited`, `active` and filter `?account=` | None (extra keys are ignored by the schemas) |
| ER4 | `status` of a record without account | — | `invited` (the contract enum has no "no account" value; use `account`) | Show `account` where it matters |

## credentials by email (branch `feat/employee-records`, 2026-12-01)

Decided by the product owner: new accounts get their login email and a **temporary password** by
email instead of a set-password link, and must choose their own password at first sign-in. This
replaces D-043 for new accounts.

| # | Endpoint | Contract | Backend | Frontend change |
|---|---|---|---|---|
| CR1 | account emails (onboarding HR, `POST employees/`, `POST users/`, `POST employees/accounts/`, resend, activate) | invitation link | Login email + temporary password; old links still work until they expire | None |
| CR2 | `POST auth/login/`, `auth/me/`, refresh | user object | **Added** `must_change_password` (boolean) | **Required:** when true, show a "choose your password" screen that calls `POST auth/password/change/` `{current_password, new_password}` and uses the returned access token |
| CR3 | every other endpoint | — | 403 `password_change_required` while `must_change_password` is true | Route to the "choose your password" screen on this code |
| CR4 | `status` / `account` | — | `invited` until the person chooses their own password, then `active` | None |
