# Organizations (tenants and onboarding)

There is **no tenant API** for organizations: the platform superuser manages them in Django admin
(`/admin/organizations/organization/`). This document describes the model, onboarding and the
isolation rules other apps follow.

## Model

| Field | Notes |
|---|---|
| `name` | display name |
| `slug` | unique, lowercase; defaults to the slugified name |
| `contact_email` | |
| `timezone` | IANA name, default `Asia/Karachi`; attendance and leave rules use it (`organization.zone`) |
| `status` | `active` or `suspended` |
| `created_at`, `updated_at` | |

## Onboarding (Django admin)

1. The platform superuser opens **Organizations → Add** and fills one form: organization (name,
   optional slug, contact email, timezone) and its first HR Administrator (first name, last name,
   email).
2. `CreateOrganizationUseCase` runs in one transaction: creates the organization, creates the HR
   user (role `hr_admin`) with a random temporary password and runs the seeding hook. Any
   failure creates nothing.
3. After commit, the HR user receives an email with the sign-in address, their login email and
   the temporary password (SMTP settings in `.env`). Only the password hash is stored.
4. HR signs in and must choose their own password first (`POST /api/v1/auth/password/change/`);
   until then every other call answers 403 `password_change_required`.
5. The admin action **Resend login credentials to pending HR Administrators** emails a new
   temporary password to HR users who have not chosen their own yet (the old one stops working).
6. HR then adds people (`POST /api/v1/employees/` or the sheet import `POST
   /api/v1/employees/import/`) and creates their accounts (`POST /api/v1/employees/accounts/`).

Errors on the form: `slug_taken`, `slug_invalid`, `timezone_invalid`, `email_taken` (the HR email
already belongs to an account).

**Suspending:** set `status = suspended` in admin. Login answers 403 `organization_suspended` (after a
correct password) and existing access and refresh tokens answer 401.

## Seeding hook

`organizations.domain.services.seeding.organization_created` is a signal sent inside the onboarding
transaction (`organization` kwarg). Apps that own per-organization defaults connect a receiver; the
departments app will create the default departments (Frontend, Backend, Project Management,
Management, Office Staff).

## Tenant isolation (for every app)

- Tenant-owned models have a required `organization` foreign key and a manager built from
  `shared.tenancy.TenantQuerySet`.
- Every read in `queries/` starts from `.for_org(organization)`; the organization comes from
  `shared.tenancy.require_organization(request.user)`, never from client input.
- Objects of another organization are not found (404). Uniqueness rules (names, codes) are per
  organization; email is global because login is by email.
