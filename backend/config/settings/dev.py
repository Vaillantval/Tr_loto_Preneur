from .base import *

DEBUG = env.bool("DEBUG", default=True)
API_DOCS_ENABLED = env.bool("API_DOCS_ENABLED", default=True)
CORS_ALLOW_ALL_ORIGINS = True
ADMIN_REQUIRE_OTP = env.bool("ADMIN_REQUIRE_OTP", default=False)
