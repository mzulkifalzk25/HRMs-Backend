"""Shared settings. Environment-specific values live in dev.py / prod.py."""

from datetime import timedelta

from .env import BASE_DIR, env, env_bool, env_list

SECRET_KEY = env("DJANGO_SECRET_KEY", "")
DEBUG = False
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third party
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "drf_spectacular",
    # Project
    "organizations",
    "departments",
    "employees",
    "teams",
    "projects",
    "accounts",
    "audit",
    "company_settings",
    "notifications",
    "attendance",
    "leave",
    "imports",
    "reports",
    "dashboards",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]


def _db(name: str, legacy: str, default: str) -> str:
    """`DB_*` names (current) win over the older `POSTGRES_*` names."""
    return env(name, env(legacy, default))


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _db("DB_NAME", "POSTGRES_DB", "forbmax-hr"),
        "USER": _db("DB_USER", "POSTGRES_USER", "postgres"),
        "PASSWORD": _db("DB_PASSWORD", "POSTGRES_PASSWORD", ""),
        "HOST": _db("DB_HOST", "POSTGRES_HOST", "localhost"),
        "PORT": _db("DB_PORT", "POSTGRES_PORT", "5432"),
    }
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Organization timezone (D-050): every policy decision uses Pakistan time.
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Karachi"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Uploaded files (leave attachments, import files). Never served from a public URL.
MEDIA_ROOT = env("MEDIA_ROOT", str(BASE_DIR / "media"))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "accounts.api.authentication.OrganizationJWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_PAGINATION_CLASS": "shared.pagination.StandardPagination",
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "shared.exception_handler.api_exception_handler",
    "DEFAULT_THROTTLE_RATES": {"auth": "5/min"},
    "UNAUTHENTICATED_USER": None,
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}

# JWT (D-078, D-079): short-lived access token in the response body; refresh token in an
# httpOnly cookie, rotated on every refresh, old one blacklisted.
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=10),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

AUTH_REFRESH_COOKIE = {
    "name": "refresh",
    "path": "/api/v1/auth/",
    "secure": env_bool("AUTH_COOKIE_SECURE", False),
    "samesite": "Lax",
}

# One-time token lifetimes (Q-AUTH-02 open: invitation expiry is provisional).
PASSWORD_RESET_TOKEN_LIFETIME = timedelta(hours=1)
INVITATION_TOKEN_LIFETIME = timedelta(hours=72)

FRONTEND_URL = env("FRONTEND_URL", "http://localhost:5173").rstrip("/")

CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")
CORS_ALLOW_CREDENTIALS = True

# Email (SMTP, read from .env). With EMAIL_HOST set, mail goes out over SMTP; without it, emails
# are printed to the console. Tests always use Django's in-memory backend.
EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", False)
EMAIL_TIMEOUT = int(env("EMAIL_TIMEOUT", "20"))
EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    "django.core.mail.backends.smtp.EmailBackend"
    if EMAIL_HOST
    else "django.core.mail.backends.console.EmailBackend",
)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER or "no-reply@formbaxhr.test")

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

SPECTACULAR_SETTINGS = {
    "TITLE": "FormbaxHR API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "ENUM_NAME_OVERRIDES": {
        # Departments, designations, teams and projects share one active/inactive choice set.
        "ActiveStatusEnum": "departments.models.DepartmentStatus",
        "AuditActionEnum": "audit.models.AuditAction",
        "AuditEntityEnum": "audit.models.AuditEntity",
        "DecisionRuleEnum": "company_settings.models.DecisionRule",
        "NotificationTypeEnum": "notifications.models.NotificationType",
        "AudienceKindEnum": "notifications.models.AudienceKind",
        "CheckInStatusEnum": "attendance.models.CheckInStatus",
        "CheckOutStatusEnum": "attendance.models.CheckOutStatus",
        "CorrectionRequestStatusEnum": "attendance.models.CorrectionRequestStatus",
        "LeaveTypeEnum": "leave.models.LeaveType",
        "LeaveStatusEnum": "leave.models.LeaveStatus",
        "LedgerKindEnum": "leave.models.LedgerKind",
        "ParticipantKindEnum": "leave.models.ParticipantKind",
        "ActionKindEnum": "leave.models.ActionKind",
        "ImportTypeEnum": "imports.models.ImportType",
        "ImportStatusEnum": "imports.models.ImportStatus",
        "RowActionEnum": "imports.models.RowAction",
    },
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
