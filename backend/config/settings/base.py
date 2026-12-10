"""Réglages communs à tous les environnements LotoPreneur."""

from datetime import timedelta
from pathlib import Path

import django.conf.locale
import environ
from celery.schedules import crontab

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env", overwrite=False)

SECRET_KEY = env("SECRET_KEY", default="insecure-dev-key-change-me")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

# "production" ou "demo". En démo : bandeau permanent et paiements simulés.
APP_ENVIRONMENT = env("APP_ENVIRONMENT", default="demo")
IS_DEMO_ENVIRONMENT = APP_ENVIRONMENT != "production"

INSTALLED_APPS = [
    "modeltranslation",  # doit précéder django.contrib.admin
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Tiers
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "corsheaders",
    "storages",
    "django_otp",
    "django_otp.plugins.otp_totp",
    # LotoPreneur
    "apps.core",
    "apps.audit",
    "apps.accounts",
    "apps.kyc",
    "apps.wallet",
    "apps.payments",
    "apps.accounting",
    "apps.draws",
    "apps.prizes",
    "apps.sponsors",
    "apps.fund",
    "apps.impact",
    "apps.notifications",
    "apps.ops",
    "apps.releases",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.middleware.RejectNullBytesMiddleware",
    "apps.core.middleware.ContentSecurityPolicyMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "apps.core.middleware.ApiLanguageMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.audit.middleware.AuditRequestMiddleware",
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
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.i18n",
                "apps.core.context_processors.site",
            ],
        },
    },
]

# Base de données
DATABASES = {
    "default": env.db("DATABASE_URL", default="postgres://loto:loto@localhost:5432/lotopreneur"),
}
DATABASES["default"]["ATOMIC_REQUESTS"] = False
DATABASES["default"]["CONN_MAX_AGE"] = env.int("CONN_MAX_AGE", default=60)
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Cache / Redis
REDIS_URL = env("REDIS_URL", default="")
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": REDIS_URL,
            "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient"},
        }
    }
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# Authentification
AUTH_USER_MODEL = "accounts.User"
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 6},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]
LOGIN_URL = "admin:login"

# Double authentification (TOTP) obligatoire pour le back-office
ADMIN_REQUIRE_OTP = env.bool("ADMIN_REQUIRE_OTP", default=True)
OTP_TOTP_ISSUER = env("OTP_TOTP_ISSUER", default="LotoPreneur")

# Verrouillage après échecs de connexion
LOGIN_MAX_FAILED_ATTEMPTS = 5
LOGIN_LOCK_MINUTES = 15

# OTP par SMS : "console" (démo, tests) ou "twilio"
SMS_PROVIDER = env("SMS_PROVIDER", default="console")
TWILIO_ACCOUNT_SID = env("TWILIO_ACCOUNT_SID", default="")
TWILIO_AUTH_TOKEN = env("TWILIO_AUTH_TOKEN", default="")
TWILIO_VERIFY_SERVICE_SID = env("TWILIO_VERIFY_SERVICE_SID", default="")
# SMS transactionnels (gain, annulation, retrait échoué) : service de messagerie Twilio
TWILIO_MESSAGING_SERVICE_SID = env("TWILIO_MESSAGING_SERVICE_SID", default="")

# Notifications (lot 7)
# Push : compte de service Firebase (JSON complet) ; vide ou démo = push simulé.
FIREBASE_CREDENTIALS_JSON = env("FIREBASE_CREDENTIALS_JSON", default="")
# Email : Resend en production ; console en démo / sans clé.
RESEND_API_KEY = env("RESEND_API_KEY", default="")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="LotoPreneur <noreply@lotopreneur.ht>")
SERVER_EMAIL = DEFAULT_FROM_EMAIL
EMAIL_BACKEND = (
    "apps.notifications.channels.ResendEmailBackend"
    if RESEND_API_KEY and APP_ENVIRONMENT == "production"
    else "django.core.mail.backends.console.EmailBackend"
)

# Exploitation : destinataires supplémentaires des alertes, rétention des sauvegardes
ALERT_EMAILS = env.list("ALERT_EMAILS", default=[])
BACKUP_RETENTION_DAYS = env.int("BACKUP_RETENTION_DAYS", default=30)
OTP_TTL_MINUTES = 10
OTP_MAX_ATTEMPTS = 5

# PlopPlop (paiements et retraits marchand) — https://plopplop.solutionip.app/paiement-doc
PLOPPLOP_BASE_URL = env("PLOPPLOP_BASE_URL", default="https://plopplop.solutionip.app/")
PLOPPLOP_CLIENT_ID = env("PLOPPLOP_CLIENT_ID", default="")
PLOPPLOP_CLIENT_SECRET = env("PLOPPLOP_CLIENT_SECRET", default="")
PLOPPLOP_TIMEOUT = 20
DEPOSIT_EXPIRY_HOURS = 24
# PlopPlop impose 120 s entre deux retraits depuis la même IP : marge de 5 s
WITHDRAWAL_COOLDOWN_SECONDS = env.int("WITHDRAWAL_COOLDOWN_SECONDS", default=125)
WITHDRAWAL_MAX_ATTEMPTS = 5

# Aléa public drand, réseau quicknet (https://drand.love)
DRAND_URLS = env.list(
    "DRAND_URLS", default=["https://api.drand.sh", "https://drand.cloudflare.com"]
)
DRAND_CHAIN_HASH = "52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971"
DRAND_GENESIS_TIME = 1692803367
DRAND_PERIOD = 3
DRAND_ALERT_AFTER_MINUTES = 15

# Âge minimum pour jouer
MINIMUM_AGE = 18

# Internationalisation : kreyòl, français (défaut), anglais
django.conf.locale.LANG_INFO["ht"] = {
    "bidi": False,
    "code": "ht",
    "name": "Haitian Creole",
    "name_local": "Kreyòl ayisyen",
}
LANGUAGE_CODE = "fr"
LANGUAGES = [
    ("fr", "Français"),
    ("ht", "Kreyòl"),
    ("en", "English"),
]
LOCALE_PATHS = [BASE_DIR / "locale"]
MODELTRANSLATION_DEFAULT_LANGUAGE = "fr"
MODELTRANSLATION_FALLBACK_LANGUAGES = ("fr",)
TIME_ZONE = "America/Port-au-Prince"
USE_I18N = True
USE_TZ = True
FORMS_URLFIELD_ASSUME_HTTPS = True

# Fichiers statiques et médias
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
# Fichiers déposés sur disque : volume Railway (monté sur RAILWAY_VOLUME_MOUNT_PATH) ou DATA_DIR ;
# à défaut, le dossier du projet (développement).
DATA_DIR = Path(env("DATA_DIR", default=env("RAILWAY_VOLUME_MOUNT_PATH", default=str(BASE_DIR))))
MEDIA_ROOT = DATA_DIR / "media"
PRIVATE_MEDIA_ROOT = DATA_DIR / "private_media"
BACKUP_ROOT = DATA_DIR / "backups"
# Lien Android par défaut tant qu'aucune version n'est publiée dans le back-office : APK
# `lotopreneur.apk` de la dernière release GitHub (lien stable).
DEFAULT_ANDROID_DOWNLOAD_URL = env(
    "DEFAULT_ANDROID_DOWNLOAD_URL",
    default="https://github.com/Vaillantval/Tr_loto_Preneur/releases/latest/download/lotopreneur.apk",
)
# Durée de validité d'un lien vers un document privé (KYC, Fonds, PV…).
PRIVATE_URL_MAX_AGE = 300

R2_BUCKET_NAME = env("R2_BUCKET_NAME", default="")
# Sans R2, Django sert lui-même les médias stockés sur le volume.
SERVE_LOCAL_MEDIA = not R2_BUCKET_NAME
# FILE_STORAGE=none : service sans volume (worker, withdrawals, beat en mode volume découpé).
FILE_STORAGE_AVAILABLE = env("FILE_STORAGE", default="") != "none"
# Documents privés et sauvegardes : bucket distinct, jamais exposé publiquement (contrôle
# `core.E001` si le bucket public est servi par un domaine et partagé avec eux).
R2_PRIVATE_BUCKET_NAME = env("R2_PRIVATE_BUCKET_NAME", default=R2_BUCKET_NAME)
R2_BACKUP_BUCKET_NAME = env("R2_BACKUP_BUCKET_NAME", default=R2_PRIVATE_BUCKET_NAME)
R2_PUBLIC_DOMAIN = env("R2_PUBLIC_DOMAIN", default="")
if R2_BUCKET_NAME:
    _r2_options = {
        "access_key": env("R2_ACCESS_KEY_ID"),
        "secret_key": env("R2_SECRET_ACCESS_KEY"),
        "bucket_name": R2_BUCKET_NAME,
        "endpoint_url": env("R2_ENDPOINT_URL"),
        "region_name": "auto",
        "signature_version": "s3v4",
        "file_overwrite": False,
    }
    _public_domain = R2_PUBLIC_DOMAIN
    STORAGES = {
        # Médias publics (logos, images de pages)
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                **_r2_options,
                "default_acl": None,
                "querystring_auth": not _public_domain,
                **({"custom_domain": _public_domain} if _public_domain else {}),
            },
        },
        # Documents privés (KYC, dossiers Fonds, PV) : URL signées de courte durée
        "private": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                **_r2_options,
                "bucket_name": R2_PRIVATE_BUCKET_NAME,
                "location": "private",
                "querystring_auth": True,
                "querystring_expire": 300,
            },
        },
        # Sauvegardes PostgreSQL quotidiennes (rétention BACKUP_RETENTION_DAYS)
        "backups": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                **_r2_options,
                "bucket_name": R2_BACKUP_BUCKET_NAME,
                "location": "db",
                "querystring_auth": True,
                "querystring_expire": 300,
            },
        },
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }
else:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        # Liens signés de courte durée, servis par apps.core.media.private_media
        "private": {
            "BACKEND": "apps.core.storage.SignedFileSystemStorage",
            "OPTIONS": {"location": PRIVATE_MEDIA_ROOT, "base_url": "/private/"},
        },
        "backups": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": BACKUP_ROOT},
        },
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }

# Django REST Framework
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "apps.core.api.pagination.DefaultCursorPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "apps.core.api.exceptions.exception_handler",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "60/min",
        "user": "120/min",
        "auth": "5/min",
        "otp": "6/hour",
        "withdrawal": "3/hour",
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=30),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "USER_ID_FIELD": "public_id",
    "USER_ID_CLAIM": "uid",
}

THROTTLING_ENABLED = env.bool("THROTTLING_ENABLED", default=True)

API_DOCS_ENABLED = env.bool("API_DOCS_ENABLED", default=False)
SPECTACULAR_SETTINGS = {
    "TITLE": "LotoPreneur API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "ENUM_NAME_OVERRIDES": {
        "DepositMethodEnum": "apps.payments.models.Deposit.Method",
        "WithdrawalMethodEnum": "apps.payments.models.WITHDRAWAL_METHOD_CHOICES",
        "DepositStatusEnum": "apps.payments.models.Deposit.Status",
        "WithdrawalStatusEnum": "apps.payments.models.Withdrawal.Status",
        "DrawStatusEnum": "apps.draws.models.Draw.Status",
        "PoolStatusEnum": "apps.draws.models.DrawPool.Status",
        "OrderStatusEnum": "apps.draws.models.Order.Status",
        "TicketStatusEnum": "apps.draws.models.Ticket.Status",
        "PrizeStatusEnum": "apps.prizes.models.Prize.Status",
        "KycStatusEnum": "apps.kyc.models.KYCProfile.Status",
        "FundDocumentKindEnum": "apps.fund.models.DocumentKind",
        "ApplicationStatusEnum": "apps.fund.models.Application.Status",
        "FundSectorEnum": "apps.fund.models.Sector",
        "PageKindEnum": "apps.core.models.Page.Kind",
        "KycDocumentKindEnum": "apps.kyc.models.KYCDocument.Kind",
    },
}

CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])

if not FILE_STORAGE_AVAILABLE and not R2_BUCKET_NAME:
    STORAGES["default"]["BACKEND"] = "apps.core.storage.NoAccessFileSystemStorage"
    STORAGES["private"]["BACKEND"] = "apps.core.storage.NoAccessSignedFileSystemStorage"
    STORAGES["backups"]["BACKEND"] = "apps.core.storage.NoAccessFileSystemStorage"

# Celery
CELERY_BROKER_URL = REDIS_URL or "memory://"
CELERY_RESULT_BACKEND = None
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_DEFAULT_QUEUE = "default"
CELERY_BEAT_SCHEDULE = {
    "heartbeat": {"task": "apps.core.tasks.heartbeat", "schedule": 60.0},
    "check-ledger": {"task": "apps.wallet.tasks.check_ledger_task", "schedule": 24 * 3600.0},
    "expire-otp": {"task": "apps.accounts.tasks.expire_otp_challenges", "schedule": 3600.0},
    "reconcile-deposits": {"task": "apps.payments.tasks.reconcile_deposits", "schedule": 300.0},
    "withdrawal-queue": {"task": "apps.payments.tasks.withdrawal_queue_tick", "schedule": 60.0},
    "verify-withdrawals": {
        "task": "apps.payments.tasks.verify_sent_withdrawals",
        "schedule": 300.0,
    },
    "merchant-balance": {"task": "apps.payments.tasks.check_merchant_balance", "schedule": 3600.0},
    "draws-tick": {"task": "apps.draws.tasks.draws_tick", "schedule": 60.0},
    "draws-generate": {"task": "apps.draws.tasks.generate_upcoming_draws", "schedule": 3600.0},
    "prizes-expire": {"task": "apps.prizes.tasks.expire_unclaimed_prizes", "schedule": 24 * 3600.0},
    "fund-topups": {
        "task": "apps.accounting.tasks.propose_monthly_topups",
        "schedule": 24 * 3600.0,
    },
    "impact-snapshot": {"task": "apps.impact.tasks.compute_snapshot", "schedule": 24 * 3600.0},
    "purge-idempotency": {"task": "apps.core.tasks.purge_idempotency_keys", "schedule": 6 * 3600.0},
    "draws-overdue": {"task": "apps.ops.tasks.check_overdue_draws", "schedule": 600.0},
    "audit-chain": {
        "task": "apps.ops.tasks.verify_audit_chain",
        "schedule": crontab(hour=3, minute=15),
    },
    "db-backup": {"task": "apps.ops.tasks.nightly_backup", "schedule": crontab(hour=2, minute=30)},
}
# Les retraits passent par une file dédiée, consommée par un worker à concurrence 1.
# Les tâches qui écrivent des fichiers passent par la file « files », consommée là où se
# trouve le stockage (service web qui porte le volume, ou n'importe quel worker avec R2).
CELERY_TASK_ROUTES = {
    "apps.payments.tasks.withdrawal_queue_tick": {"queue": "withdrawals"},
    "apps.draws.tasks.render_snapshot_pdf": {"queue": "files"},
    "apps.impact.tasks.build_monthly_report": {"queue": "files"},
    "apps.ops.tasks.nightly_backup": {"queue": "files"},
}

# Sentry (optionnel)
SENTRY_DSN = env("SENTRY_DSN", default="")
if SENTRY_DSN:
    import sentry_sdk

    sentry_sdk.init(
        dsn=SENTRY_DSN, environment=APP_ENVIRONMENT, send_default_pii=False, traces_sample_rate=0.0
    )

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
