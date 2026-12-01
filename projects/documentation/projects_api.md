# Projects API

Base path: `/api/v1/projects/`. Organization-scoped; other organizations' projects answer 404.

## Project object

```json
{
  "id": "b0000000-0000-4000-8000-000000000001",
  "name": "Payroll Portal Revamp",
  "code": "PPR",
  "senior_pm_id": "00000000-0000-4000-8000-000000000003",
  "associate_pm_id": "00000000-0000-4000-8000-000000000004",
  "team_ids": ["70000000-0000-4000-8000-000000000001"],
  "status": "active"
}
```

## Endpoints

| Method | Path | Roles | Body | Success | Errors |
|---|---|---|---|---|---|
| GET | `projects/` | all six roles | — | 200 plain array, by name | 401 |
| POST | `projects/` | HR | `{name, code, senior_pm_id?, associate_pm_id?, team_ids?}` | 201 project | 400 `project_code_taken`, `senior_pm_invalid`, `associate_pm_invalid`, `team_invalid`, `validation_error`; 403 |
| PATCH | `projects/{id}/` | HR | any of the above, or `{status}` | 200 project | 400 as above; 403; 404 `project_not_found` |

## Rules

- Name 2–120 characters; code 2–12 letters, digits or hyphens, stored uppercase, unique per
  organization.
- `senior_pm_id` must be an active employee with role `senior_pm`; `associate_pm_id` one with role
  `associate_pm`. Teams must be active.
- People join projects through the employee record (`project_ids` on `POST/PATCH employees/`).
- Senior and Associate PMs see the teams and members of their projects (employees scope); the
  Associate PM's leave goes to the Senior PM(s) of their projects (leave routing).
