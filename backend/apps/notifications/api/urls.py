from django.urls import path

from . import views

urlpatterns = [
    path("me/push-token/", views.PushTokenView.as_view(), name="api-push-token"),
    path(
        "me/notification-preferences/",
        views.PreferenceView.as_view(),
        name="api-notification-preferences",
    ),
    path("notifications/", views.NotificationListView.as_view(), name="api-notifications"),
    path(
        "notifications/read-all/",
        views.NotificationReadAllView.as_view(),
        name="api-notifications-read-all",
    ),
    path(
        "notifications/<int:pk>/read/",
        views.NotificationReadView.as_view(),
        name="api-notification-read",
    ),
]
