# Dashboards API

`GET /api/v1/dashboard/{hr|manager|senior-pm|associate-pm|team-lead|employee}/`, each only for
that role (403 otherwise), data already scoped. Some fields are now loaded by the frontend from
live services but are still returned because its schemas require them (S.4).

| Endpoint | Response |
|---|---|
| `dashboard/hr/` | `{metrics: {total_employees, present_today, absent_today, late_arrivals, pending_leave_requests}, departments: [{id, name, headcount, present_today}], attendance_trend: [{date, present, late, absent}] (14 days), recent_activity: [{id, actor, action, target, at}]}` |
| `dashboard/manager/` | `{team_attendance, team_leave_requests, approval_inbox, team}` |
| `dashboard/senior-pm/` | `{project_teams: [{id, project_name, associate_pm_name, team_size, present_today, pending_approvals}], pending_approvals, team_attendance, leave_summary: {pending, approved_this_month, on_leave_today}}` |
| `dashboard/associate-pm/`, `dashboard/team-lead/` | `{team, team_attendance, review_tasks}` |
| `dashboard/employee/` | `{today: {date, status, check_in_at, check_out_at}, month_summary: {present_days, late_days, leave_days}, leave_balances, recent_leave_requests, notifications: [{id, title, at, read}], recent_activity}` |

Shapes: `team_attendance` = `{total, present, late, on_leave, not_checked_in, absent}`; `team` =
`[{id, name, designation, today_status}]` with `today_status` ∈ `present`, `late`, `on_leave`,
`not_checked_in` (`absent` is never derived, Q-ATT-02); leave items = `{id, employee_name,
leave_type, start_date, end_date, requested_days, status, submitted_at}`; approval tasks add
`stage` instead of `status`.

## Rules

- `absent_today` and `absent` are always 0 (Q-ATT-02).
- `recent_activity` (no decision, S.7): HR = the last 10 audit entries of the organization;
  employee = the last 10 audit entries about their own record, attendance or leave.
- `team` = active people in the caller's scope; designation `—` when none.
- `project_teams` counts active members of the project's teams plus its direct members;
  `pending_approvals` = their open leave requests.
