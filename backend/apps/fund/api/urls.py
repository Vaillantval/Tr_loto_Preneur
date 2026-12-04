from django.urls import path

from . import views

urlpatterns = [
    path("fund/calls/", views.FundCallListView.as_view(), name="api-fund-calls"),
    path(
        "fund/calls/<uuid:public_id>/",
        views.FundCallDetailView.as_view(),
        name="api-fund-call-detail",
    ),
    path(
        "fund/applications/",
        views.ApplicationListCreateView.as_view(),
        name="api-fund-applications",
    ),
    path(
        "fund/applications/<uuid:public_id>/",
        views.ApplicationDetailView.as_view(),
        name="api-fund-application-detail",
    ),
    path(
        "fund/applications/<uuid:public_id>/documents/",
        views.ApplicationDocumentView.as_view(),
        name="api-fund-application-documents",
    ),
    path(
        "fund/applications/<uuid:public_id>/submit/",
        views.ApplicationSubmitView.as_view(),
        name="api-fund-application-submit",
    ),
    path(
        "fund/applications/<uuid:public_id>/reports/",
        views.FollowUpReportView.as_view(),
        name="api-fund-application-reports",
    ),
    path("fund/stories/", views.StoryListView.as_view(), name="api-fund-stories"),
]
