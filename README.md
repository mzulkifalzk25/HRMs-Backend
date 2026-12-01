# HRMs Backend

Django 5.2 + Django REST Framework + PostgreSQL API for **FormbaxHR**. The contract comes from the
frontend repository (`HRMs-Frontend/docs/API_INTEGRATION.md`); deviations are listed in
[`docs/API_CHANGES.md`](docs/API_CHANGES.md).

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements/dev.txt
cp .env.example .env              # local values (DB_NAME, DB_USER, DB_PASSWORD, ...); never commit .env
docker compose up -d postgres     # PostgreSQL 17 on localhost:5432
docker exec postgres createdb -U postgres forbmax-hr   # once
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser   # platform superuser (Django admin only)
.venv/bin/python manage.py runserver
```

API under `http://localhost:8000/api/v1/`; OpenAPI at `/api/schema/` and Swagger UI at `/api/docs/` (DEBUG only).

The database is read from `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` (the older
`POSTGRES_*` names still work as a fallback). Tests create and drop their own `test_<DB_NAME>`
database on the same server.

### Resetting the local database

There is no shared or production database yet. To start again with an empty local database
(this deletes its data):

```bash
docker exec postgres dropdb -U postgres forbmax-hr
docker exec postgres createdb -U postgres forbmax-hr
.venv/bin/python manage.py migrate
```

## Scheduled jobs

Run `python manage.py send_attendance_reminders` every few minutes from cron (idempotent; see the
attendance doc).

## Checks

```bash
.venv/bin/pytest --cov=. --cov-report=term-missing:skip-covered   # needs the Docker database
.venv/bin/ruff check . && .venv/bin/ruff format --check .
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check --dry-run
```

## Architecture

`config/` holds settings (`base`, `dev`, `prod`) and URLs. Each app sits at the repo root and is layered, with
dependencies flowing downward only:

```
api/        views, serializers (<entity>_read.py / <entity>_write.py), helpers (request resolvers)
use_cases/  one class per use case with execute(); owns the transaction
domain/     rules.py, services/ (business rules and mutations), notifications/ (side effects)
queries/    read-only ORM access and guards
models.py, admin.py, urls.py, migrations/, documentation/, tests/
```

`shared/` is a plain Python package (not a Django app) with only generic code: the abstract base
model (UUID id, timestamps), the response helpers (`{"message", "data"}` / `{"message", "code"}`),
pagination, the exception handler, the use-case exceptions and the tenancy helper. Roles, role permissions and token
helpers live in `accounts`; the health check lives in `config/views.py`.

## Multi-tenancy

Shared database and schema. Every account belongs to an **organization** (tenant) except the
platform superuser, who works only in Django admin and creates organizations together with their
first HR Administrator (see `organizations/documentation/organizations_api.md`). Every query is
scoped with `shared.tenancy` (`for_org(organization)` from `request.user`); other organizations'
objects answer 404.

## Roles

| Organization role (brief) | Role value | Why |
|---|---|---|
| HR (organization admin) | `hr_admin` | Manages people and settings of the organization |
| Project Manager | `senior_pm`, `associate_pm` | The contract routes leave differently for the two levels (D-066, D-089) |
| Team Lead | `team_lead` | |
| Employee | `employee` | |
| (line manager) | `manager` | Kept: the contract makes the Manager the final leave approver (D-065) |

CEO and management are normal users (usually `manager` or `employee`) in the Management department.

## Modules

| Module | Status | API doc |
|---|---|---|
| accounts | login, refresh (rotating httpOnly cookie), logout (blacklist), me, change password, password reset, emailed temporary credentials with forced change, HR user management | `accounts/documentation/accounts_api.md` |
| organizations | tenant model, onboarding in Django admin, seeding hook | `organizations/documentation/organizations_api.md` |
| departments | per-organization departments (list, create, edit, deactivate, delete when empty), default departments seeded at onboarding, one department per user | `departments/documentation/departments_api.md` |
| employees | employee records (directory with role scope, profile, create with emailed credentials, edit, (de)activate, reporting lines), designations | `employees/documentation/employees_api.md` |
| teams | teams with lead and members | `teams/documentation/teams_api.md` |
| projects | projects with Senior/Associate PM, teams and members | `projects/documentation/projects_api.md` |
| audit | append-only audit log (`record()` service, database trigger), HR-only list and actors | `audit/documentation/audit_api.md` |
| company_settings | company details, default leave allocation, approval options, holidays (audited) | `company_settings/documentation/settings_api.md` |
| notifications | in-app notifications (mutes, read tracking, `notify()` service), announcements with audiences | `notifications/documentation/notifications_api.md` |
| attendance | check-in/out with the Karachi policy, history, team records, HR corrections, correction requests, summary, reminders command | `attendance/documentation/attendance_api.md` |
| leave | balances and ledger, HR adjustments, routing preview, apply (multipart), approvals workflow with HR override, cancel, inbox, summary | `leave/documentation/leave_api.md` |
| imports | Excel upload (.xlsx/.xls), column mapping, dry run, single execution for employees, attendance, leave history and balances | `imports/documentation/imports_api.md` |
| reports | scoped attendance, leave, employee and department reports | `reports/documentation/reports_api.md` |
| dashboards | one aggregate per role (HR, Manager, Senior PM, Associate PM, Team Lead, Employee) | `dashboards/documentation/dashboards_api.md` |
