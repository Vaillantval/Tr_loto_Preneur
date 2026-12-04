from django.urls import path

from . import views

urlpatterns = [
    path("me/kyc/", views.KYCView.as_view(), name="api-kyc"),
]
