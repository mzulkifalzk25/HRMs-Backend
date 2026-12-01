from django.utils.text import slugify

from organizations.domain.rules import is_valid_timezone
from organizations.models import Organization
from organizations.queries import slug_in_use
from shared.exceptions import DomainError


def create_organization(
    *, name: str, contact_email: str, timezone: str, slug: str = ""
) -> Organization:
    """A new active tenant. The slug defaults to the name and must be unique."""
    slug = slugify(slug or name)
    if not slug:
        raise DomainError("Give the organization a name with letters or digits.", "slug_invalid")
    if slug_in_use(slug):
        raise DomainError("This organization slug is already used.", "slug_taken")
    if not is_valid_timezone(timezone):
        raise DomainError("Choose a valid time zone, e.g. Asia/Karachi.", "timezone_invalid")
    return Organization.objects.create(
        name=name.strip(), slug=slug, contact_email=contact_email.lower(), timezone=timezone
    )
