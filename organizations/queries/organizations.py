from organizations.models import Organization


def slug_in_use(slug: str) -> bool:
    return Organization.objects.filter(slug__iexact=slug).exists()
