# Audit API

Base path: `/api/v1/audit/`. HR only, read-only, append-only, no export (provisional D-097,
Q-AUD-01). Organization-scoped.

## Entry object

```json
{
  "id": "ad000000-0000-4000-8000-000000000031",
  "at": "2026-11-25T12:10:00.000000+05:00",
  "actor_id": "00000000-0000-4000-8000-000000000001",
  "actor_name": "Sana Demo",
  "action": "corrected",
  "entity": "attendance",
  "entity_id": "a7700000-0000-4000-8000-000000000001",
  "entity_label": "Ali Demo, 2026-11-25",
  "reason": "Biometric device was offline",
  "before": { "Check-in": "9:20:00 AM", "Check-out": "none" },
  "after": { "Check-in": "9:00:00 AM", "Check-out": "6:05:00 PM" }
}
```

`action` ∈ `created`, `updated`, `activated`, `deactivated`, `corrected`, `approved`, `declined`,
`cancelled`, `adjusted`, `imported`. `entity` ∈ `employee`, `attendance`, `leave_request`,
`leave_balance`, `import`, `settings`. `before`/`after` hold display strings of the changed fields
only, or `null`. `actor_id` is null and `actor_name` is `System` for scheduled jobs.

## Endpoints

| Method | Path | Query | Success | Errors |
|---|---|---|---|---|
| GET | `audit/` | `page`, `page_size` (≤ 100), `actor`, `action`, `entity`, `from`, `to` (inclusive organization dates), `ordering` ∈ `-at` (default), `at` | 200 page of entries | 400 bad filter; 403 non-HR |
| GET | `audit/actors/` | — | 200 `[{id, name}]` sorted by name | 403 |

## Writing entries (for other apps)

Call `audit.domain.services.entries.record(actor, action, entity, entity_id, entity_label,
before=..., after=..., reason=...)` inside the same `transaction.atomic()` as the change. The model
refuses updates and deletes and a PostgreSQL trigger refuses `UPDATE`/`DELETE` on the table, so
the log cannot be rewritten through the ORM or raw SQL. Names are stored denormalized.
