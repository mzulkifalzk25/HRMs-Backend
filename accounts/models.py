import hashlib

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models

from shared.models import BaseModel
from shared.tenancy import TenantQuerySet


class Role(models.TextChoices):
    """The six application roles (D-040). The Django superuser has none (D-041)."""

    HR_ADMIN = "hr_admin", "HR Administrator"
    MANAGER = "manager", "Manager"
    SENIOR_PM = "senior_pm", "Senior Project Manager"
    ASSOCIATE_PM = "associate_pm", "Associate Project Manager"
    TEAM_LEAD = "team_lead", "Team Lead"
    EMPLOYEE = "employee", "Employee"


def hash_token(raw: str) -> str:
    """How one-time link tokens are stored: SHA-256 of the raw value (never the raw value)."""
    return hashlib.sha256(raw.encode()).hexdigest()


class UserManager(BaseUserManager["User"]):
    """Default manager (Django auth, admin, createsuperuser). API code uses `api_objects`."""

    use_in_migrations = True

    def create_user(self, email: str, password: str | None = None, **extra) -> "User":
        if not email:
            raise ValueError("An email address is required.")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()  # set when the invitation is accepted
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **extra) -> "User":
        extra.update(is_staff=True, is_superuser=True, is_active=True, role="")
        return self.create_user(email, password, **extra)


class ApiUserManager(models.Manager.from_queryset(TenantQuerySet)):
    """Accounts visible to the API: everything not soft-deleted.

    Invited and deactivated accounts stay visible here (invitations and email uniqueness need
    them); whether an account may sign in is a domain rule (`rules.can_sign_in`). Tenant reads
    use `User.api_objects.for_org(organization)`.
    """

    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class User(BaseModel, AbstractBaseUser, PermissionsMixin):
    # Only the platform superuser has no organization (enforced by a database constraint).
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="users",
    )
    # Each person belongs to one department of their organization (none for the superuser;
    # the first HR user may get one later).
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="users",
    )
    # Globally unique: people sign in by email without choosing an organization.
    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    # Empty for the technical superuser, who has no application role (D-041).
    role = models.CharField(max_length=20, choices=Role.choices, blank=True, default="")
    is_active = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    # Set when HR deactivates the account; distinguishes "inactive" from "invited".
    deactivated_at = models.DateTimeField(null=True, blank=True)
    # True while the person still uses the emailed temporary password: every API call except
    # the password change answers 403 `password_change_required` until they choose their own.
    must_change_password = models.BooleanField(default=False)

    objects = UserManager()
    api_objects = ApiUserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        ordering = ["last_name", "first_name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(organization__isnull=False) | models.Q(is_superuser=True),
                name="user_has_organization_unless_superuser",
            )
        ]

    def __str__(self) -> str:
        return self.email

    def save(self, *args, **kwargs) -> None:
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


class OneTimeToken(BaseModel):
    """A single-use link token. Only the SHA-256 of the raw token is stored."""

    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True


class InvitationToken(OneTimeToken):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="invitation_tokens")


class PasswordResetToken(OneTimeToken):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="password_reset_tokens")
