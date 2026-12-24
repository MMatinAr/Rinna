"""Django settings for the RINNA backend."""

import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    return env(name, "1" if default else "0").strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY is required; copy backend/.env.example to .env and set it."
    )

DEBUG = env_bool("DJANGO_DEBUG", False)

# Development-only plain Django session login (accounts.views.UserViewSet.
# session_login). Opt-in explicitly; DEBUG alone must never enable it.
DEV_SESSION_AUTH = env_bool("DEV_SESSION_AUTH", False)

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "apps.accounts",
    "apps.roasteries",
    "apps.cafes",
    "apps.marketplace",
    "apps.commerce",
    "apps.finance",
    "apps.leads",
    "apps.notifications",
    "apps.manufacturers",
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

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", "rinna"),
        "USER": env("POSTGRES_USER", "rinna"),
        "PASSWORD": env("POSTGRES_PASSWORD", ""),
        "HOST": env("POSTGRES_HOST", "localhost"),
        "PORT": env("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 60,
        "OPTIONS": {"connect_timeout": 5},
    }
}


AUTH_USER_MODEL = "accounts.CustomUser"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fa-ir"

TIME_ZONE = "Asia/Tehran"

USE_I18N = True

USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    (
        "django.core.mail.backends.console.EmailBackend"
        if DEBUG
        else "django.core.mail.backends.smtp.EmailBackend"
    ),
)

# The front end address used inside table QR codes.
FRONTEND_BASE_URL = env("FRONTEND_BASE_URL", "http://localhost:5173").rstrip("/")

# Guest cafe carts inactive longer than this become abandoned.
CAFE_CART_EXPIRY_HOURS = int(env("CAFE_CART_EXPIRY_HOURS", "3"))

# Maximum concurrent active guest carts allowed per table.
CAFE_TABLE_MAX_ACTIVE_CARTS = int(env("CAFE_TABLE_MAX_ACTIVE_CARTS", "20"))

# CORS: the Vite dev server runs on 5173 by default.
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
CORS_ALLOW_CREDENTIALS = True

# Session auth only backs the development session helper and the browsable API;
# production stays on JWT alone.
AUTHENTICATION_CLASSES = ["apps.accounts.authentication.RevocableJWTAuthentication"]
if DEV_SESSION_AUTH:
    AUTHENTICATION_CLASSES.append(
        "rest_framework.authentication.SessionAuthentication"
    )

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": tuple(AUTHENTICATION_CLASSES),
    # Protected by default; public endpoints opt in with AllowAny.
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_PAGINATION_CLASS": "config.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_RENDERER_CLASSES": (
        ("rest_framework.renderers.JSONRenderer",)
        if not DEBUG
        else (
            "rest_framework.renderers.JSONRenderer",
            "rest_framework.renderers.BrowsableAPIRenderer",
        )
    ),
    "DEFAULT_THROTTLE_RATES": {
        "auth-login": env("AUTH_LOGIN_THROTTLE_RATE", "10/min"),
        "auth-register": env("AUTH_REGISTER_THROTTLE_RATE", "5/hour"),
        "auth-register-verify": env(
            "AUTH_REGISTER_VERIFY_THROTTLE_RATE", "10/min"
        ),
        "auth-register-resend": env(
            "AUTH_REGISTER_RESEND_THROTTLE_RATE", "5/hour"
        ),
        "leads": env("LEADS_THROTTLE_RATE", "20/hour"),
        "partnership-requests": env(
            "PARTNERSHIP_REQUESTS_THROTTLE_RATE", "10/hour"
        ),
        "cafe-partnership-requests": env(
            "CAFE_PARTNERSHIP_REQUESTS_THROTTLE_RATE", "10/hour"
        ),
        "cafe-qr": env("CAFE_QR_THROTTLE_RATE", "200/min"),
        "cafe-qr-write": env("CAFE_QR_WRITE_THROTTLE_RATE", "120/min"),
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=14),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}
