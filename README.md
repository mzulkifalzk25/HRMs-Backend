# HRMs Backend

Django 5.2 + Django REST Framework + PostgreSQL API for **FormbaxHR**. The contract comes from the
frontend repository (`HRMs-Frontend/docs/API_INTEGRATION.md`); deviations are listed in
[`docs/API_CHANGES.md`](docs/API_CHANGES.md).

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements/dev.txt
cp .env.example .env              # local values; never commit .env
docker compose up -d db           # PostgreSQL 17 on localhost:5433
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser   # technical admin (Django admin only)
.venv/bin/python manage.py runserver
```

API under `http://localhost:8000/api/v1/`; OpenAPI at `/api/schema/` and Swagger UI at `/api/docs/` (DEBUG only).

## Checks

```bash
.venv/bin/pytest --cov=accounts --cov=shared --cov=config        # needs the Docker database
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
model (UUID id, timestamps), the response helpers (`{"message", "data"}` / `{"message"}`),
pagination, the exception handler and the use-case exceptions. Roles, role permissions and token
helpers live in `accounts`; the health check lives in `config/views.py`.

## Modules

| Module | Status | API doc |
|---|---|---|
| accounts | login, refresh (rotating httpOnly cookie), logout (blacklist), me, change password, password reset, invitations | `apps/accounts/documentation/accounts_api.md` |
