from .base import *

DEBUG = False
SECRET_KEY = "test-secret-key"  # noqa: S105
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_BROKER_URL = "memory://"
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_THROTTLE_CLASSES": [],
}
STORAGES = {
    **STORAGES,
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
ADMIN_REQUIRE_OTP = False
THROTTLING_ENABLED = False
SMS_PROVIDER = "console"
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
FIREBASE_CREDENTIALS_JSON = ""
STORAGES = {
    **STORAGES,
    "backups": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
}
