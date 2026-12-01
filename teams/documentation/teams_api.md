# Teams API

Base path: `/api/v1/teams/`. Organization-scoped; other organizations' teams answer 404.

## Team object

```json
{
  "id": "70000000-0000-4000-8000-000000000001",
  "name": "Frontend",
  "department_id": "d0000000-0000-4000-8000-000000000001",
  "team_lead_id": "00000000-0000-4000-8000-000000000005",
  "member_ids": ["00000000-0000-4000-8000-000000000006"],
  "status": "active"
}
```

## Endpoints

| Method | Path | Roles | Body | Success | Errors |
|---|---|---|---|---|---|
| GET | `teams/` | all six roles | — | 200 plain array, by name | 401 |
| POST | `teams/` | HR | `{name, department_id, team_lead_id?, member_ids?}` | 201 team | 400 `team_name_taken`, `department_invalid`, `team_lead_invalid`, `team_member_invalid`, `validation_error`; 403 |
| PATCH | `teams/{id}/` | HR | any of the above, or `{status}` | 200 team | 400 as above; 403; 404 `team_not_found` |

## Rules

- Name 2–80 characters, unique per organization ignoring case. Department must be active.
- Lead and members must be existing, not deactivated employees. `member_ids` replaces the whole
  membership, which is the same relation as the employees' `team_ids`.
- `PATCH {"status": "inactive"}` deactivates; members stay assigned. Nothing is deleted (R-008).
- A Team Lead sees the members of the teams they lead (employees scope).
