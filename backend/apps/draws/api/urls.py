from django.urls import path

from . import views

urlpatterns = [
    path("draws/", views.DrawListView.as_view(), name="api-draws"),
    path("draws/<uuid:public_id>/", views.DrawDetailView.as_view(), name="api-draw-detail"),
    path(
        "draws/<uuid:public_id>/results/", views.DrawResultsView.as_view(), name="api-draw-results"
    ),
    path("draws/<uuid:public_id>/proof/", views.DrawProofView.as_view(), name="api-draw-proof"),
    path("orders/", views.OrderCreateView.as_view(), name="api-orders"),
    path("orders/<uuid:public_id>/", views.OrderDetailView.as_view(), name="api-order-detail"),
    path("tickets/", views.TicketListView.as_view(), name="api-tickets"),
    path("tickets/<str:code>/", views.TicketDetailView.as_view(), name="api-ticket-detail"),
    path("prizes/", views.PrizeListView.as_view(), name="api-prizes"),
]
