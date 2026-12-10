from django.urls import path

from . import views

urlpatterns = [
    path("auth/register/", views.RegisterView.as_view(), name="api-register"),
    path("auth/otp/send/", views.OTPSendView.as_view(), name="api-otp-send"),
    path("auth/otp/verify/", views.OTPVerifyView.as_view(), name="api-otp-verify"),
    path("auth/login/", views.LoginView.as_view(), name="api-login"),
    path("auth/refresh/", views.RefreshView.as_view(), name="api-refresh"),
    path("auth/logout/", views.LogoutView.as_view(), name="api-logout"),
    path("auth/password/reset/", views.PasswordResetView.as_view(), name="api-password-reset"),
    path(
        "auth/password/reset/confirm/",
        views.PasswordResetConfirmView.as_view(),
        name="api-password-reset-confirm",
    ),
    path("me/", views.MeView.as_view(), name="api-me"),
    path("me/terms/accept/", views.AcceptTermsView.as_view(), name="api-accept-terms"),
    path("me/self-exclusion/", views.SelfExclusionView.as_view(), name="api-self-exclusion"),
]
