# Imports API

Base path: `/api/v1/imports/`. HR only. Organization-scoped. Provisional rules D-096
(Q-IMP-01 to Q-IMP-05). Files are parsed on the server (`openpyxl` for .xlsx, `xlrd` for .xls), values
only: formulas are not evaluated and macros never run. Processing is synchronous (≤ 5,000 rows).

## Types, fields and matching (I.1)

Mapping keys are the camelCase field keys below (`*` = required).

| `type` | Fields | Match / duplicates | Effect |
|---|---|---|---|
| `employees` | `firstName*`, `lastName*`, `email*`, `role*` (label or value), `department*` (name or code), `designation*` (title), `joiningDate*` (YYYY-MM-DD), `phone`, `managerEmails` (`;`-separated) | by email; existing → `skip` unless `update_existing` (then department, designation, phone) | create (status `invited`, credentials emailed, audited) / update (audited) |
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
- Employee rows go through the same use cases as the API (validation, credentials email, audit).
- No notifications for imported leave or import completion (H.2: not implemented).

## HR employee record sheet (`POST employees/import/`)

One call creates employee records from the sheet HR already keeps; no column mapping, no job.

| Method | Path | Roles | Body (multipart) | Success | Errors |
|---|---|---|---|---|---|
| POST | `employees/import/` | HR | `file` (.xlsx/.xls), `dry_run` (default false), `department_id` (optional default department) | `dry_run=true`: 200 preview, nothing changed; otherwise 201. Body `{dry_run, summary: {create, skip, error, designations_created}, rows: [{row, action, key, messages, changes}]}` | 400 file errors (as I1), `columns_missing`, `department_invalid`; 403 |

Columns are found by header, ignoring case, spaces and punctuation:

| Field | Headers | Rule |
|---|---|---|
| Full name (required) | Full Name, Name, Employee Name | first word = first name, the rest = last name (may be empty) |
| Email (required) | Assigned Email, Email, Work Email, Official Email | rows without one are `error` (the email is the login) |
| Designation (required) | Designation, Job Title, Title, Position | matched ignoring case, spaces and dots; missing designations are created |
| Joining date (required) | Joining date, Date of Joining, DOJ | a date cell or YYYY-MM-DD |
| Employee code | Emp.ID, Employee ID, Employee Code, Emp Code | kept as the employee code; generated (`EMP-0001`) when empty; must be unused |
| Status | Status | empty or Active → record; anything else → imported as inactive with the status as reason |
| Department, Role, Phone | Department/Dept, Role, Phone/Mobile/Contact No | optional; role defaults to `employee`; department falls back to `department_id`, else none |

Every other column (for example ID Card No, Confidential Doc, Address, Bank Details,
Probation/Permanent) is **ignored and never stored** (no national IDs, D-084).

- Records are created **without accounts**: no emails are sent. HR then creates accounts with
  `POST employees/accounts/` (employees doc), for chosen people or everyone at once.
- People whose email already exists in the organization are `skip`; re-running the same sheet
  is safe. Each row runs in its own savepoint; one audit entry `import` / `imported` plus
  `employee` / `created` per person (reason "Imported from an HR sheet").
- Fix rows marked `error` in the sheet (typically a missing email or joining date) and upload it
  again: only those rows are created.
