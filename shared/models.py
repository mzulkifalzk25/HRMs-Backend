import uuid

from django.db import models

from shared.tenancy import TenantQuerySet


class BaseModel(models.Model):
    """UUID primary key (IDs are strings in every API response) and timestamps."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class TenantModel(BaseModel):
    """A row owned by one organization. Read it only through `objects.for_org(organization)`."""

    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT)

    objects = TenantQuerySet.as_manager()

    class Meta:
        abstract = True
