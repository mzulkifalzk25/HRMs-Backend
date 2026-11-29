from django.apps import AppConfig


class DepartmentsConfig(AppConfig):
    name = "departments"
    label = "departments"

    def ready(self) -> None:
        from departments.domain.services.defaults import seed_default_departments
        from organizations.domain.services.seeding import organization_created

        organization_created.connect(
            seed_default_departments, dispatch_uid="departments.seed_default_departments"
        )
