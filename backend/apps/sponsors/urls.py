from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

app_name = "sponsors"

urlpatterns = [
    path("espace-sponsor/", views.portal, name="portal"),
    path("espace-sponsor/connexion/", views.SponsorLoginView.as_view(), name="login"),
    path(
        "espace-sponsor/deconnexion/",
        auth_views.LogoutView.as_view(next_page=reverse_lazy("impact:partners")),
        name="logout",
    ),
]
