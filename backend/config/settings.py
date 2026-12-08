"""Django settings for the Cabas backend.

Everything that changes from one machine to another comes from environment
variables, read from backend/.env if the file exists (see .env.example).
The defaults are made for local development: SQLite, DEBUG on, Vite dev
server on http://localhost:5173.
"""
import os
from pathlib import Path

import dj_database_url
from corsheaders.defaults import default_headers
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


# --- Core -----------------------------------------------------------------------

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me-in-production")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,10.0.2.2")

# Public address of the React app (used in e-mails: password reset links...)
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
# Public address of this backend (used by Wagtail in its own links)
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")

INSTALLED_APPS = [
    # Cabas
    "accounts",
    "catalogue",
    "ordering",
    "cms",
    # Wagtail (back-office and editorial content)
    "wagtail.embeds",
    "wagtail.sites",
    "wagtail.users",
    "wagtail.snippets",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    "wagtail",
    "modelcluster",
    "taggit",
    "django_filters",
    # API
    "rest_framework",
    "drf_spectacular",
    "corsheaders",
    # Accounts (headless: the React app and the mobile app talk to allauth over JSON)
    "allauth",
    "allauth.account",
    "allauth.headless",
    # Django
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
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
    "allauth.account.middleware.AccountMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# --- Database -------------------------------------------------------------------
# SQLite by default (nothing to install). PostgreSQL, the target database:
#   DATABASE_URL=postgres://cabas:cabas@localhost:5432/cabas  (see docker-compose.yml)

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=60,
    )
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Users and authentication ---------------------------------------------------

AUTH_USER_MODEL = "accounts.User"

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# django-allauth: e-mail + password, no username.
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*"]
ACCOUNT_UNIQUE_EMAIL = True
# "none" for the V1 (no mail server). Switch to "mandatory" once e-mails are sent.
ACCOUNT_EMAIL_VERIFICATION = os.getenv("ACCOUNT_EMAIL_VERIFICATION", "none")

# Headless mode: allauth only exposes its JSON API (/_allauth/...), the screens
# are in the React app. Links sent by e-mail point to these React pages.
HEADLESS_ONLY = True
HEADLESS_FRONTEND_URLS = {
    "account_confirm_email": f"{FRONTEND_URL}/verifier-email/{{key}}",
    "account_reset_password_from_key": f"{FRONTEND_URL}/mot-de-passe/nouveau/{{key}}",
    "account_signup": f"{FRONTEND_URL}/inscription",
}

EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "Cabas <no-reply@cabas.local>")
# Real sending (EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend): SMTP server.
EMAIL_HOST = os.getenv("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_TIMEOUT = 10  # seconds: a slow mail server must not freeze the sign-up

# --- API ------------------------------------------------------------------------

REST_FRAMEWORK = {
    # Web app: session cookie (+ CSRF). Mobile app: X-Session-Token from allauth.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "allauth.headless.contrib.rest_framework.authentication.XSessionTokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "API Cabas",
    "DESCRIPTION": (
        "API de Cabas : profil étudiant, menu de la semaine recommandé, commandes, "
        "notes, espace prestataire et pages éditoriales. L'authentification passe par "
        "django-allauth en mode headless (/_allauth/browser/v1 pour le web, "
        "/_allauth/app/v1 pour l'appli mobile)."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "DietEnum": "catalogue.models.Diet",
        "DeliveryModeEnum": "ordering.models.DeliveryMode",
        "OrderStatusEnum": "ordering.models.Order.Status",
        "PaymentStatusEnum": "ordering.models.Order.PaymentStatus",
        "MenuStatusEnum": "ordering.models.WeeklyMenu.Status",
        "IssueCategoryEnum": "ordering.models.Issue.Category",
        "IssueStatusEnum": "ordering.models.Issue.Status",
        "LineStatusEnum": "ordering.models.LineStatus",
    },
}

# --- Cabas ----------------------------------------------------------------------

# What a student can spend on food in a month. The app shows the total of the month against
# this amount (and warns above it); it does not block the order.
CABAS_MONTHLY_BUDGET = int(os.getenv("CABAS_MONTHLY_BUDGET", "200"))

# CORS: only needed when the front is not served from the same address as the API
# (mobile app built with Capacitor, or front hosted elsewhere).
CORS_URLS_REGEX = r"^/(api|_allauth|media)/.*$"
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,capacitor://localhost,https://localhost,http://localhost",
)
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = (*default_headers, "x-session-token")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")

# --- Internationalisation ---------------------------------------------------------

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Europe/Paris"
USE_I18N = True
USE_TZ = True

# --- Static and media files -------------------------------------------------------

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
DATA_UPLOAD_MAX_NUMBER_FIELDS = 10_000

# --- Wagtail ----------------------------------------------------------------------

WAGTAIL_SITE_NAME = "Cabas"
WAGTAILADMIN_BASE_URL = BACKEND_URL
WAGTAILSEARCH_BACKENDS = {"default": {"BACKEND": "wagtail.search.backends.database"}}
WAGTAILDOCS_EXTENSIONS = ["csv", "docx", "odt", "pdf", "pptx", "txt", "xlsx"]
WAGTAILIMAGES_MAX_UPLOAD_SIZE = 5 * 1024 * 1024
# A back-office to the point: no "new version of Wagtail" notice, no "what's new" banner.
WAGTAIL_ENABLE_UPDATE_CHECK = False
WAGTAIL_ENABLE_WHATS_NEW_BANNER = False
# Login page of the back-office in French (see cms/forms.py).
WAGTAILADMIN_USER_LOGIN_FORM = "cms.forms.CabasLoginForm"

# --- Production hardening (only when DEBUG is off) ------------------------------------

if not DEBUG:
    # WhiteNoise serves the static files (Wagtail admin) after `python manage.py collectstatic`.
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
    SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", True)
    CSRF_COOKIE_SECURE = env_bool("CSRF_COOKIE_SECURE", True)
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
