"""Site d'administration exigeant la double authentification (TOTP) quand
`settings.ADMIN_REQUIRE_OTP` est actif (production)."""

from django.conf import settings
from django.contrib.admin import AdminSite
from django_otp.admin import OTPAdminAuthenticationForm, OTPAdminSite


class LotoAdminSite(AdminSite):
    def has_permission(self, request):
        allowed = super().has_permission(request)
        if not settings.ADMIN_REQUIRE_OTP:
            return allowed
        return allowed and request.user.is_verified()

    def login(self, request, extra_context=None):
        if settings.ADMIN_REQUIRE_OTP:
            self.login_form = OTPAdminAuthenticationForm
            self.login_template = OTPAdminSite.login_template
        else:
            self.login_form = None
            self.login_template = None
        return super().login(request, extra_context)
