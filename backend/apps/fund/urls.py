from django.urls import path

from . import views

app_name = "fund"

urlpatterns = [
    path("fonds/", views.fund_home, name="home"),
    path("fonds/appels/<uuid:public_id>/", views.call_detail, name="call"),
    path("histoires/<uuid:public_id>/", views.story_detail, name="story"),
]
