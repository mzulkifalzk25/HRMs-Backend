# Departments API

Base path: `/api/v1/departments/`. Departments are **data** owned by each organization, not code.
Every read and write is limited to the caller's organization; other organizations' departments
answer 404. Response convention: `{"message", "data"}`; errors `{"message", "code"}`.

## Department object

```json
{ "id": "d0000000-0000-4000-8000-000000000001", "name": "Backend", "code": "BE", "status": "active", "headcount": 12 }
```

`code` is optional (`null`). `status` ∈ `active`, `inactive`. `headcount` = active people assigned.

## Endpoints

| Method | Path | Roles | Body | Success | Errors |
|---|---|---|---|---|---|
| GET | `departments/` | all six roles | — | 200, plain array (not paginated), ordered by name | 401 |
| POST | `departments/` | HR | `{name, code?}` | 201 department | 400 `validation_error`, `department_name_taken`, `department_code_taken`; 403 |
| PATCH | `departments/{id}/` | HR | any of `{name, code, status}` | 200 department | 400 as above; 403; 404 `department_not_found` |
| DELETE | `departments/{id}/` | HR | — | 200 `data: null` | 403; 404; 409 `department_in_use` (people assigned) |

## Rules

- Name 2–80 characters, unique per organization ignoring case. Code up to 12 letters, digits or
  hyphens, stored uppercase, unique per organization when set; empty means no code.
- `PATCH {"status": "inactive"}` deactivates: people stay assigned, but nobody new can be assigned.
- Delete only works for a department nobody belongs to (any status); otherwise deactivate it.
- Each person belongs to exactly one department (`department_id` on `POST /api/v1/users/`).
- New organizations get these departments at onboarding, which HR can rename, add to or delete:
  Frontend, Backend, Project Management, Management, Office Staff (support staff such as kitchen
  and cleaning, who may have no project, team or computer work).

## Error codes

| Code | Status | When |
|---|---|---|
| `department_name_taken` | 400 | Another department of the organization has this name |
| `department_code_taken` | 400 | Another department of the organization has this code |
| `department_not_found` | 404 | Unknown id or another organization's department |
| `department_in_use` | 409 | Delete while people still belong to it |
| `department_invalid` | 400 | (users API) assigning a person to an inactive or foreign department |
