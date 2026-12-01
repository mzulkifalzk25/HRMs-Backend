# Reports API

Base path: `/api/v1/reports/`. Read-only aggregates (no models). CSV export happens in the browser
(D-097). Organization-scoped.

**Common query:** `from`, `to` (required, inclusive organization dates), `department`, `team`,
`employee` (optional). **Scope:** HR everyone; Manager, Team Lead, Senior/Associate PM their
scope (employees module); `employee` → 403. The caller and invited people are excluded.
Classifications come from stored attendance values; no second policy implementation.

| # | Path | Response |
|---|---|---|
| J.1 | `reports/attendance/` | `{summary: {people, days_recorded, late_days, incomplete_days, average_worked_ms}, by_employee: [{employee_id, name, department_name, days_present, late_days, incomplete_days, worked_ms}], by_day: [{date, present, late}] (date asc), late_arrivals: [{employee_id, name, department_name, date, check_in_at}] (date desc, then name)}` |
| J.2 | `reports/leave/` | `{by_type: [{leave_type, approved_days, pending, declined, cancelled}] (all three types), by_employee: [{employee_id, name, department_name, approved_days: {medical_sick, casual, annual}, remaining: {…} \| null}]}` |
| J.3 | `reports/employees/` | `{total, by_department: [{label, count}], by_role, by_status, joiners: [{employee_id, name, department_name, joining_date}]}` |
| J.4 | `reports/departments/` | `[{department_id, name, headcount, teams: [{name, members}], days_recorded, late_days, approved_leave_days}]` (active people, departments with headcount > 0) |

Errors: 400 `validation_error` (missing/invalid dates, `to` before `from`); 403 for `employee`.

## Rules

- `incomplete_days` = open records with `date` before today; `average_worked_ms` = mean
  `duration_ms` of completed records (0 when none).
- `approved_days` = approved working days (Mon–Fri minus holidays) **inside** the range.
- `remaining` = balance for the year of `to`, HR only (`null` for other roles, and for inactive
  people).
- Counts are sorted by count desc, then label; role labels are display labels.
