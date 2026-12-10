from django.urls import path

from . import views

urlpatterns = [
    path("deposits/", views.DepositCreateView.as_view(), name="api-deposits"),
    path(
        "deposits/<uuid:public_id>/", views.DepositDetailView.as_view(), name="api-deposit-detail"
    ),
    path("withdrawals/quote/", views.WithdrawalQuoteView.as_view(), name="api-withdrawal-quote"),
    path("withdrawals/", views.WithdrawalListCreateView.as_view(), name="api-withdrawals"),
    path(
        "withdrawals/<uuid:public_id>/",
        views.WithdrawalDetailView.as_view(),
        name="api-withdrawal-detail",
    ),
    path("webhooks/plopplop/", views.PlopPlopWebhookView.as_view(), name="api-webhook-plopplop"),
]
