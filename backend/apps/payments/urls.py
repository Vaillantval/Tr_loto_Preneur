from django.urls import path

from . import views

app_name = "payments"

# URL sans préfixe de langue : c'est le `lien_retour` déclaré chez PlopPlop.
urlpatterns = [
    path("paiement/retour/", views.payment_return, name="return"),
    path("paiement/demo/<str:reference>/", views.demo_checkout, name="demo-checkout"),
]
