from django.urls import path

from . import views

app_name = "impact"

urlpatterns = [
    path("impact/", views.impact, name="impact"),
    path("partenaires/", views.partners, name="partners"),
]
