# Attendance API

Base path: `/api/v1/attendance/`. The **server takes the time** for check-in and check-out and is
authoritative for dates, classifications and durations (D-028). Organization-scoped; scope per
role comes from the employees module; out-of-scope records answer 404.

## Policy (F.1)

All rules use the organization's time zone (default `Asia/Karachi`, D-050), never the server's.
Values live in `attendance/domain/policy.py` (not editable yet, Q-SET-01).

| Rule | Value |
|---|---|
| Check-in | before 09:00:00 `early`; up to **09:15:00.000** `on_time`; from 09:15:00.001 `late` (tracking only, D-053) |
| Check-out | from 17:45:00 `within_window`; earlier `before_window`, shown neutrally (Q-ATT-01) |
| Duration | `check_out_at − check_in_at` in exact ms, no rounding, no break deduction |
| Overtime | time after 18:00 on that day (`overtime_ms`, null while open, 0 before 18:00; D-100) |
| Sessions | one per person and day (Q-ATT-03); a second check-in is 409 |
| Forgotten check-out | the session stays open, is "incomplete" from the next day, never auto-closed (Q-ATT-06) |
| Absent | not derived: `absent` is always 0 (Q-ATT-02) |

## Record object (F.2)

```json
{
  "id": "a7700000-0000-4000-8000-000000000001",
  "employee_id": "00000000-0000-4000-8000-000000000006",
  "employee_name": "Ali Demo",
  "department_name": "Engineering",
  "date": "2026-11-25",
  "check_in_at": "2026-11-25T09:20:00+05:00",
  "check_out_at": "2026-11-25T18:02:41+05:00",
  "check_in_status": "late",
  "check_out_status": "within_window",
  "duration_ms": 31361000,
  "overtime_ms": 161000,
  "corrected": false
}
```

## Endpoints

| # | Method | Path | Roles | Body / query | Success | Errors |
|---|---|---|---|---|---|---|
| F1 | GET | `attendance/me/today/` | all | — | 200 `{date, record}` (record null before check-in) | 404 `employee_not_found` (no employee record) |
| F2 | POST | `attendance/me/check-in/` | all | — | 201 record | 409 `already_checked_in` |
| F3 | POST | `attendance/me/check-out/` | all | — | 200 record | 400 `not_checked_in`; 409 `already_checked_out` |
| F4 | GET | `attendance/me/` | all | `from`, `to` (inclusive) | 200 array, newest first | 400 bad date |
| F5 | GET | `attendance/` | all except `employee` (scope) | `from`, `to`, `employee`, `department`, `team`, `filter` ∈ `late`, `incomplete`, `corrected`, `page`, `page_size` (≤ 5000) | 200 page; order date desc, then name | 400 bad filter; 403 `employee` |
| F6 | GET | `attendance/{id}/` | own or in scope | — | 200 record | 404 `attendance_not_found` |
| F7 | POST | `attendance/{id}/corrections/` | HR | `{check_in_at, check_out_at, reason}` | 200 record (`corrected: true`, recomputed) | 400 `reason_required`, `check_in_required`, `time_not_on_day`, `check_out_before_check_in`; 403; 404 |
| F8 | GET | `attendance/{id}/corrections/` | own or in scope | — | 200 array newest first `{id, record_id, actor_name, at, reason, before, after}` | 404 |
| F9 | GET | `attendance/summary/` | all (scoped; employee = self) | — | 200 `{date, total, present, late, on_leave, not_checked_in, absent, incomplete}` | |
| F10 | GET | `attendance/correction-requests/` | all | `scope` ∈ `mine`, `to_review` (required), `status`, `page`, `page_size` | 200 page, newest first | 400 |
| F11 | POST | `attendance/correction-requests/` | all (own day) | `{date, check_in_at, check_out_at, reason}` | 201 request | 400 `date_in_future`, `reason_required`, `time_not_on_day`, `check_out_before_check_in`; 409 `duplicate_request`, `no_decider` |
| F12 | POST | `…/correction-requests/{id}/approve/` | deciders, HR (not the requester) | `{note}` optional | 200 request; times applied like F7 | 403; 404 `request_not_found`; 409 `already_decided` |
| F13 | POST | `…/correction-requests/{id}/decline/` | deciders, HR | `{note}` ≥ 5 chars | 200 request | 400 `note_required`; 403; 404; 409 |
| F14 | POST | `…/correction-requests/{id}/cancel/` | requester | — | 200 request (`cancelled`) | 403; 404; 409 `already_decided` |

Correction request object: `{id, employee_id, employee_name, date, current: {check_in_at,
check_out_at}, requested: {…}, reason, status, submitted_at, decider_names, decided_at,
decided_by_name, decision_note, allowed_actions}`; `allowed_actions` ⊆ `approve`, `decline`,
`cancel`, computed for the caller.

## Rules

- **Corrections (F7, provisional D-086):** HR only; reason ≥ 5 characters; times on the record's
  day; check-out after check-in; a check-out needs a check-in. Writes a correction entry and an
  audit entry (`attendance` / `corrected`, before/after like `9:20:00 AM`).
- **Correction requests (provisional D-099):** for today or an earlier day, also a day without a
  record; one pending request per person and day. Deciders = the requester's active managers,
  otherwise active HR Administrators other than the requester. HR may decide any request but their
  own. Approval applies the requested times (actor = decider, reason `Correction request approved:
  …`). Deciders get `approval_required`; the requester gets `correction_decided`.
- **Summary (F9):** `on_leave` = active people with approved leave today and no check-in;
  `not_checked_in = total − present − on_leave`; `incomplete` = open sessions of earlier days.
- **Reminders:** run `python manage.py send_attendance_reminders` every few minutes (cron). No
  check-in by 09:15 Mon–Fri (active, not on approved leave) → one reminder per day; a missing
  check-out → one reminder from 09:00 the next day, for the last 7 days. Muted reminders are not
  created. Weekends and holidays beyond Mon–Fri have no rule yet (Q-ATT-05).
- Integrity: unique `(employee, date)`; `CHECK (check_out_at IS NULL OR check_out_at >
  check_in_at)`; check-out and corrections lock the record row.
