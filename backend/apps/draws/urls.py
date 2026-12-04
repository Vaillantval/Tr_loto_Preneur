from django.urls import path

from . import views

app_name = "draws"

urlpatterns = [
    path("tirages/", views.draw_list, name="list"),
    path("tirages/<uuid:public_id>/", views.draw_detail, name="detail"),
]
