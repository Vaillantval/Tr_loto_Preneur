from django.urls import path

from . import views

urlpatterns = [
    path("config/", views.ConfigView.as_view(), name="api-config"),
    path("app-version/", views.AppVersionView.as_view(), name="api-app-version"),
    path("departments/", views.DepartmentListView.as_view(), name="api-departments"),
    path("pages/", views.PageListView.as_view(), name="api-pages"),
    path("pages/<slug:slug>/", views.PageDetailView.as_view(), name="api-page-detail"),
]
