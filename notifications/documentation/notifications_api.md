# Notifications and announcements API

In-app only, no email (D-093). Each person sees only their own notifications; the frontend polls
the unread count every 60 s (D-094). Organization-scoped.

## Notification object (H.1)

```json
{
  "id": "4f000000-0000-4000-8000-000000000118",
  "type": "approval_required",
  "title": "Decision needed: Ali Demo’s Casual leave",
  "body": "14 Dec 2026 – 15 Dec 2026 (2 days).",
  "link": "/leave/requests/1e000000-0000-4000-8000-000000000041",
  "actor_name": "Ali Demo",
  "created_at": "2026-11-25T11:00:00.000000+05:00",
  "read": false
}
```

`type` ∈ `leave_submitted`, `approval_required`, `leave_approved`, `leave_declined`,
`leave_cancelled`, `correction_decided`, `attendance_reminder`, `announcement`. `body`, `link` and
`actor_name` may be null. `link` is an in-app path.

## Endpoints

| Method | Path | Roles | Body / query | Success | Errors |
|---|---|---|---|---|---|
| GET | `notifications/` | all six roles (own) | `page`, `page_size`, `type`, `status` (`read`, `unread`), `from`, `to` (organization dates of `created_at`) | 200 page, newest first | 400 bad filter |
| GET | `notifications/unread-count/` | all | — | 200 `{count}` | |
| POST | `notifications/{id}/read/` | recipient | — | 200 notification (`read: true`) | 404 `notification_not_found` (also someone else's) |
| POST | `notifications/read-all/` | all | — | 200 `{updated}` | |
| GET | `notifications/preferences/` | all | — | 200 `{muted: [...]}` | |
| PUT | `notifications/preferences/` | all | `{muted: [...]}` | 200 `{muted}` | 400 `type_not_mutable` |
| GET | `announcements/` | all; `?include_inactive=true` HR only | — | 200 array, newest first | 403 `include_inactive` for non-HR |
| POST | `announcements/` | HR | `{title, body, audience: {kind, ids}, expires_on}` | 201 announcement; audience notified | 400 `audience_invalid`, `expiry_in_past`, `validation_error`; 403 |
| POST | `announcements/{id}/archive/` | HR | — | 200 announcement (`archived: true`) | 403; 404 `announcement_not_found` |

## Announcement object

```json
{
  "id": "a0000000-0000-4000-8000-000000000002",
  "title": "Engineering town hall on Friday",
  "body": "Join the town hall at 4:00 PM in the main meeting room or online.",
  "audience": { "kind": "departments", "ids": ["d0000000-0000-4000-8000-000000000001"] },
  "audience_label": "Departments: Engineering",
  "author_name": "Sana Demo",
  "created_at": "2026-11-25T09:00:00.000000+05:00",
  "expires_on": "2026-12-02",
  "archived": false
}
```

## Rules

- Only `attendance_reminder` and `announcement` can be muted; muted types are **not created**.
- `notify(recipient, type, title, body=, link=, actor_name=, source_type=, source_id=,
  dedupe_key=)` in `notifications.domain.services.notify` is the only way other apps create
  notifications; a `dedupe_key` makes it once-only per person (reminders).
- The actor is never notified of their own action; leave and correction recipients are resolved
  by those modules (H.2).
- Announcements: title 3–120, body 5–2000; audience `everyone`, or active departments/teams of
  the organization (at least one); expiry today or later. Shown until archived and through the
  expiry date. The audience is active people in those departments/teams; everyone in it except the
  author gets an `announcement` notification.
