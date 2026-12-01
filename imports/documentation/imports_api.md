# Imports API

Base path: `/api/v1/imports/`. HR only. Organization-scoped. Provisional rules D-096
(Q-IMP-01 to Q-IMP-05). Files are parsed on the server (`openpyxl` for .xlsx, `xlrd` for .xls), values
only: formulas are not evaluated and macros never run. Processing is synchronous (≤ 5,000 rows).

## Types, fields and matching (I.1)

Mapping keys are the camelCase field keys below (`*` = required).

| `type` | Fields | Match / duplicates | Effect |
|---|---|---|---|
| `employees` | `firstName*`, `lastName*`, `email*`, `role*` (label or value), `department*` (name or code), `designation*` (title), `joiningDate*` (YYYY-MM-DD), `phone`, `managerEmails` (`;`-separated) | by email; existing → `skip` unless `update_existing` (then department, designation, phone) | create (status `invited`, invitation sent, audited) / update (audited) |
| `attendance` | `employeeCode*`, `date*`, `checkIn*`, `checkOut` (HH:MM[:SS], organization local time) | employee + date; existing → `skip`; only past days | record classified like a check-in |
| `leave_history` | `employeeCode*`, `leaveType*` (Medical/Sick, Sick, Casual, Annual), `startDate*`, `endDate*`, `reason` | overlap with pending/approved leave or earlier rows → `skip` | approved request + `deduction`, no notifications; `error` when the balance does not cover it |
| `leave_balances` | `employeeCode*`, `leaveType*`, `year*`, `allocated*` (0–365) | `skip` unless `update_existing`; below `used` → `error` | ledger `adjustment` "Imported opening balance (N days)" |

Files: `.xlsx`/`.xls` (checked by content, not only the name), ≤ 10 MB, ≤ 5,000 data rows; header
in row 1; empty rows ignored; row numbers start at 2.

## Objects

Job: `{id, type, file_name, file_size, status, created_at, created_by_name, columns,
preview_rows (first 10), total_rows, sample_data (always false), mapping, update_existing,
summary {create, update, skip, error}, executed_at}`. `status` ∈ `uploaded`, `validated`,
`completed`, `failed` (nothing created or updated and some errors).

Row result: `{row, action, key, messages, changes}`; `action` ∈ `create`, `update`, `skip`,
`error`; `changes` = `{label: [before, after]}` or null.

## Endpoints

| # | Method | Path | Body | Success | Errors |
|---|---|---|---|---|---|
| I1 | POST | `imports/` | multipart `type`, `file` | 201 job (`uploaded`) | 400 `file_invalid`, `file_empty`, `file_too_large`, `too_many_rows`; 403 |
| I2 | GET | `imports/` | — | 200 array, newest first | 403 |
| I3 | GET | `imports/{id}/` | — | 200 job | 404 `import_not_found` |
| I4 | GET | `imports/{id}/rows/` | — | 200 row results of the last dry run / execution | 404 |
| I5 | POST | `imports/{id}/dry-run/` | `{mapping, update_existing}` | 200 `{job, rows}`; **changes nothing**; job `validated` | 400 `mapping_invalid` (message names the field), `update_not_allowed`; 409 `already_executed` |
| I6 | POST | `imports/{id}/execute/` | — | 200 `{job, rows}` | 409 `dry_run_required`, `already_executed` |

## Rules

- A dry run plans every row against current data and stores the results; anything planning
  creates (such as a first yearly allocation) is rolled back.
- Execution locks the job, plans again (data may have changed since the dry run), and applies
  each row in its own savepoint: a failing row becomes `error`, the others still apply. It runs
  at most once. One audit entry `import` / `imported` with the counts.
- Employee rows go through the same use cases as the API (validation, invitation, audit).
- No notifications for imported leave or import completion (H.2: not implemented).
