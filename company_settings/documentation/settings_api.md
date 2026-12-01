# Settings API

Base path: `/api/v1/settings/`. One settings object per organization (created on first read from
the organization's name and contact email) plus the company-wide holiday list (Q-SET-02).
Everyone reads (the leave form and the Holidays page need holidays); HR writes; every change is
audited (`settings` / `updated`, entity label = section).

## Settings object

```json
{
  "company": {
    "company_name": "Formbax",
    "legal_name": "Formbax (Private) Limited",
    "contact_email": "hr@formbaxhr.test",
    "phone": "",
    "address": "",
    "timezone": "Asia/Karachi"
  },
  "default_allocation": { "medical_sick": 7, "casual": 7, "annual": 7 },
  "approvals": { "decision_rule": "any", "review_required": false },
  "holidays": [ { "id": "4d000000-0000-4000-8000-000000000001", "date": "2026-12-25", "name": "Quaid Day" } ],
  "updated_at": "2026-11-25T12:30:00.000000+05:00",
  "updated_by_name": "Sana Demo"
}
```

`timezone` is the organization's zone (set in Django admin, read-only here).

## Endpoints

Every endpoint returns the full settings object.

| Method | Path | Roles | Body | Success | Errors |
|---|---|---|---|---|---|
| GET | `settings/` | all six roles | — | 200 | 401 |
| PUT | `settings/company/` | HR | `{company_name, legal_name, contact_email, phone, address}` | 200 | 400 `validation_error`; 403 |
| PUT | `settings/leave-allocation/` | HR | `{medical_sick, casual, annual}` whole days 0–365 | 200 | 400; 403 |
| PUT | `settings/approvals/` | HR | `{decision_rule: any \| all \| sequential, review_required}` | 200 | 400; 403 |
| POST | `settings/holidays/` | HR | `{date, name}` (name 2–80) | 201 | 400 `holiday_date_taken`, `validation_error`; 403 |
| DELETE | `settings/holidays/{id}/` | HR | — | 200 | 403; 404 `holiday_not_found` |

## Rules

- Company name 2–120; legal name ≤ 160; email valid or empty; phone `^\+?[0-9][0-9 -]{6,18}$` or
  empty; address ≤ 300.
- The default allocation is used for an employee's **first** allocation of a leave year; existing
  balances do not change (K3).
- Approval options apply to requests submitted afterwards (K4). `any` = one decision-maker decides
  (default, D-089); `all` = all must approve; `sequential` = in order.
- One holiday per date. Leave durations skip holidays (Mon–Fri minus holidays, D-088).
- Not editable (Q-SET-01): attendance times (09:00 / grace 15 min / 17:45 / 18:00), working days
  Mon–Fri, routing rules, leave year (calendar), proration and carry-forward (none).
- Audit labels: Company information (`Company name`, `Legal name`, …), Leave allocation
  (`Medical/Sick`, `Casual`, `Annual`), Approval workflow (`Several managers`, `Review required`),
  Holidays (`{date: name}`).
