# Leave and approvals API

Base path: `/api/v1/leave/`. Organization-scoped. The pure modules in `leave/domain/`
(`duration`, `routing`, `workflow`, `recipients`, `policy`) are ports of the frontend reference
code (`src/features/leave/lib`, `src/features/notifications/lib`) and carry their tests.

## Rules (G.1)

| Rule | Value |
|---|---|
| Types | `medical_sick`, `casual`, `annual`; default 7 + 7 + 7 per year, separate balances (D-060) |
| Ledger | append-only; `allocated = allocations + adjustments`, `used = deductions − reversals`, `remaining = allocated − used` (D-062) |
| First allocation | the HR default allocation (settings), created on first use in a year for active people (D-097) |
| Duration | Monday–Friday minus company holidays, whole days (D-088); the server recomputes `requested_days` and rejects a mismatch |
| Balance | no negative balance: checked at submission **and** at approval; pending requests do not reserve days |
| Overlap | none with own pending/approved requests; backdating allowed (`backdated: true`) |
| Leave year | calendar year; a request stays within one year (provisional D-090, Q-LEAVE-01) |
| Cancel | requester: pending, or approved until the day before the start (approved → `reversal`) |
| Reasons | application reason, decline, HR override and comment ≥ 5 characters (provisional D-090) |
| Attachment | optional; PDF/JPG/PNG by content sniffing (magic bytes), ≤ 5 MB; stored under `MEDIA_ROOT`, never served publicly |

## Routing (G.2)

| Requester | Decided by |
|---|---|
| Employee / Team Lead with active managers | the selected managers (default all); reviewers = Team Lead of their active teams + Associate PM of their active projects |
| Employee / Team Lead without manager, Manager, Senior PM | HR Administrators |
| Associate PM | Senior PM(s) of their active projects; HR if none |
| HR Administrator | another HR Administrator; `400 no_approver` if none |

All active HR Administrators except the requester are mandatory recipients. Nobody decides or
reviews their own request. Steps: optional `review` (parallel, all; `required` from settings) and
`decision` (`any` → parallel/any, `all` → parallel/all, `sequential`). Status is derived:
`pending`, `under_review`, `pending_final_approval`, `approved`, `declined`, `cancelled`.

## Endpoints

| # | Method | Path | Roles | Body / query | Success | Errors |
|---|---|---|---|---|---|---|
| G1 | GET | `leave/balances/` | all; `employee` ≠ self → HR | `year`, `employee` | 200 `[{leave_type, allocated, used, remaining}]` | 403; 404 |
| G2 | GET | `leave/ledger/` | same | same | 200 ledger entries, oldest first | 403; 404 |
| G3 | POST | `leave/allocations/` | HR | `{employee_id, leave_type, year, days, reason}` | 201 ledger entry (`adjustment`) | 400 `days_invalid`, `below_used`, `reason_required`; 404 unknown/inactive employee |
| G4 | GET | `leave/route/` | all | `manager` (repeat) | 200 `{routed_to, manager_choices, participants, problem}` | |
| G5 | GET | `leave/requests/me/` | all | — | 200 own list items, newest first | |
| G6 | POST | `leave/requests/` | all | multipart: `leave_type, start_date, end_date, requested_days, reason, manager_ids` (repeat), `attachment` | 201 detail (`pending`) | 400 see codes |
| G7 | GET | `leave/requests/` | all except `employee` | `page`, `page_size` (≤ 5000), `status`, `leave_type`, `department`, `employee`, `from`, `to` (overlapping) | 200 page, `start_date` desc | 403 |
| G8 | GET | `leave/requests/{id}/` | requester, participants, scope, HR | — | 200 detail | 404 `leave_not_found` |
| G9 | POST | `leave/requests/{id}/actions/` | per `allowed_actions` | `{action, comment, version}` | 200 detail (`version` + 1) | 400 `comment_required`; 403; 404; 409 `conflict`, `already_decided`, `insufficient_balance` |
| G10 | POST | `leave/requests/{id}/cancel/` | requester | `{reason, version}` | 200 detail (`cancelled`) | 403; 409 `conflict`, `cannot_cancel` |
| G11 | GET | `leave/approvals/` | all | `tab` ∈ `pending`, `history` | 200 inbox items (list item + `stage`) | 400 |
| G12 | GET | `leave/summary/` | all (scoped) | — | 200 `{pending, approved_this_month, on_leave_today}` | |

Detail = list item + `version`, `routed_to`, `steps`, `participants`, `actions`, `allowed_actions`
(computed for the caller). List item: `{id, employee_id, employee_name, department_name,
leave_type, start_date, end_date, requested_days, reason, status, backdated, attachment,
submitted_at}`; `attachment` = `{name, size, content_type}` or null.

## Submission error codes (G6)

`end_before_start`, `crosses_leave_year`, `no_working_days`, `duration_mismatch`,
`reason_required`, `attachment_invalid`, `attachment_too_large`, `overlapping_leave`,
`insufficient_balance`, `manager_required`, `manager_invalid`, `no_approver` (all 400).

## Integrity (D-069)

- Every action locks the request row (`select_for_update`) and compares `version`; a stale
  version answers 409 `conflict`; acting twice or on a decided request answers 409
  `already_decided`.
- Balance-changing operations lock the employee row; a partial unique constraint allows at most
  one `deduction` and one `reversal` per request.
- Audit: `leave_request` / `approved`, `declined` (comment as reason), `cancelled`; `leave_balance`
  / `adjusted` for deductions, reversals and HR adjustments (`{"Change": "-2 days", "Kind": …}`).
- Notifications (H.2): submitted → decision-makers and reviewers `approval_required`, HR
  `leave_submitted`; approved/declined → requester and HR; cancelled → HR (+ approvers while
  pending). The actor is never notified.
- Attendance uses `leave.queries.on_leave_ids(organization, day)` for its on-leave counts.
