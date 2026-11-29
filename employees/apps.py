from django.apps import AppConfig


class EmployeesConfig(AppConfig):
    name = "employees"
    label = "employees"

    def ready(self) -> None:
        from employees.domain.services.onboarding import create_records_for_onboarded_users
        from organizations.domain.services.seeding import organization_created

        organization_created.connect(
            create_records_for_onboarded_users, dispatch_uid="employees.onboarded_users"
        )
