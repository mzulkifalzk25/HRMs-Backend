# Employees API

Base paths: `/api/v1/employees/` and `/api/v1/designations/`. Every read and write is limited to
the caller's organization; other organizations' records answer 404. Response convention:
`{"message", "data"}`; errors `{"message", "code"}`.

An employee record is one-to-one with the user account and **shares its id**. Identity (names,
email), role, department and status live on the account; the employee record holds the code,
phone, designation, joining date, managers, teams and projects.

## Employee object (profile, D.3)

```json
{
  "id": "00000000-0000-4000-8000-000000000006",
  "employee_code": "EMP-0006",
  "first_name": "Ali",
  "last_name": "Demo",
  "email": "ali.demo@formbaxhr.test",
  "phone": null,
  "role": "employee",
  "department_id": "d0000000-0000-4000-8000-000000000001",
  "designation_id": "de000000-0000-4000-8000-000000000008",
  "joining_date": "2023-05-08",
  "status": "active",
  "manager_ids": ["00000000-0000-4000-8000-000000000002"],
  "team_ids": ["70000000-0000-4000-8000-000000000001"],
  "project_ids": ["b0000000-0000-4000-8000-000000000001"],
  "deactivation_reason": null
}
```

`status` ∈ `invited` (never set a password), `active`, `inactive` (deactivated by HR).
`account` (added, also on directory rows) ∈ `none` (a record only, nothing sent yet, e.g. after a
sheet import), `invited` (credentials emailed, own password not chosen yet), `active` (own
password set).
Directory rows (D.2): `{id, employee_code, first_name, last_name, email, role, status,
department_name, designation_title, manager_names, joining_date}`.
Reporting lines (D.7): `{id, name, designation, department_name, role, status, manager_ids}`.

## Endpoints

| Method | Path | Roles | Body / query | Success | Errors |
|---|---|---|---|---|---|
| GET | `employees/` | all except `employee` (scope below) | `page`, `page_size` (≤ 5000 for CSV export), `search` (name, email, code), `department`, `team`, `role`, `status`, `manager` (direct reports of that id), `account` (`none`, `invited`, `active`), `ordering` ∈ `last_name`, `-last_name`, `joining_date`, `-joining_date`, `employee_code`, `-employee_code` | 200 page of directory rows | 400 bad filter; 403 for `employee` |
| GET | `employees/{id}/` | own id; others in scope | — | 200 profile | 404 `employee_not_found` |
| POST | `employees/` | HR | `{first_name, last_name, email, phone?, role, department_id, designation_id, joining_date, manager_ids?, team_ids?, project_ids?}` | 201 profile (`status: invited`, new `employee_code`); credentials emailed on commit; audit `created` | 400 see codes; 403 |
| PATCH | `employees/{id}/` | HR | changed fields only; lists replace the whole list | 200 profile; audit `updated` with before/after of changed fields | 400; 403; 404 |
| POST | `employees/{id}/deactivate/` | HR | `{reason}` (≥ 5 chars) | 200 profile (`inactive`); sessions ended, pending link retired; audit `deactivated` | 400 `cannot_deactivate_self`; 409 `already_inactive`; 404 |
| POST | `employees/{id}/activate/` | HR | — | 200 profile: `active`, or `invited` with fresh emailed credentials when the person never set a password; audit `activated` | 400 `cannot_deactivate_self`; 409 `not_inactive`; 404 |
| POST | `employees/accounts/` | HR | `{employee_ids: [...]}` or `{all_without_account: true}`, optional `resend` | 200 `{invited: [ids], skipped: [{employee_id, reason}]}`; invitations emailed on commit; audit `updated` (`Account`) | 400 neither given; 404 an id outside the organization |
| GET | `employees/reporting-lines/` | all six roles | — | 200 plain array of everyone in the organization (inactive included) | 401 |
| GET | `designations/` | all six roles | — | 200 plain array `{id, title, status, headcount}` | 401 |
| POST | `designations/` | HR | `{title}` (2–80) | 201 designation | 400 `designation_title_taken`; 403 |
| PATCH | `designations/{id}/` | HR | `{title?, status?}` | 200 designation | 400; 403; 404 `designation_not_found` |

## Accounts on demand

People can exist as records without a login (sheet import, `imports/documentation/imports_api.md`).
HR creates their accounts whenever they choose with one call to `POST employees/accounts/`: for the
chosen people, or `all_without_account: true` for everyone without one. Creating an account sends
an email with their login email and a temporary password; they must choose their own password
at first sign-in. Inactive people and people with an account are skipped (with a reason); people
who have not signed in yet are skipped unless `resend: true` (a new temporary password).
`GET employees/?account=none` lists who still needs an account.

## Scope (C.1, D-044, D-085)

| Role | Sees |
|---|---|
| `hr_admin` | everyone in the organization |
| `manager` | direct and indirect reports |
| `team_lead` | reports + members of the teams they lead |
| `senior_pm` / `associate_pm` | reports + members of the teams of their projects + the projects' members |
| `employee` | only their own profile (no directory) |

`employees.domain.services.scope.visible_employee_ids(user)` is the single implementation; the
attendance, leave and report modules reuse it. Out-of-scope ids answer 404.

## Rules

- First/last name 1–50 characters; email unique across all organizations, stored lowercase; phone
  optional, `^\+?[0-9][0-9 -]{6,18}$`.
- Department and designation must be active; managers must be existing, not deactivated
  employees of the organization; teams and projects must be active.
- Nobody reports to themselves; a change that would create a reporting loop is refused and the
  message names the loop (`A → B → A`). Several managers, or none, are allowed.
- HR cannot change their own role or status (D-084).
- Employee code: `EMP-0001`, sequential per organization (format open, Q-ORG-01).
- No hard delete (R-008). People created with `POST users/` (accounts) have no employee record:
  create people with `POST employees/`.

## Error codes

| Code | Status | When |
|---|---|---|
| `employee_not_found` | 404 | Unknown id, another organization, or outside the caller's scope |
| `email_taken` | 400 | The email belongs to another account |
| `department_invalid`, `designation_invalid` | 400 | Not an active department/designation of the organization |
| `manager_invalid` | 400 | A manager is unknown, foreign or deactivated |
| `manager_self`, `reporting_loop` | 400 | Hierarchy rules |
| `team_invalid`, `project_invalid` | 400 | Not an active team/project of the organization |
| `cannot_change_own_role`, `cannot_deactivate_self` | 400 | HR acting on their own record |
| `already_inactive`, `not_inactive` | 409 | State conflicts |
| `designation_title_taken` | 400 | Another designation has this title (ignoring case) |
| `designation_not_found` | 404 | Unknown or foreign designation |
