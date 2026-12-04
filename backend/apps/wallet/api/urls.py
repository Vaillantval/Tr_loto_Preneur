from django.urls import path

from . import views

urlpatterns = [
    path("wallet/", views.WalletView.as_view(), name="api-wallet"),
    path(
        "wallet/transactions/", views.TransactionListView.as_view(), name="api-wallet-transactions"
    ),
]
