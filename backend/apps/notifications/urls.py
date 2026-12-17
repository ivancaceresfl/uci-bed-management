from django.urls import path

from apps.notifications.views import (
    NotificationListView,
    NotificationReadAllView,
    NotificationReadView,
    WebSocketTicketView,
)


urlpatterns = [
    path("", NotificationListView.as_view(), name="notification-list"),
    path("read-all/", NotificationReadAllView.as_view(), name="notification-read-all"),
    path("ws-ticket/", WebSocketTicketView.as_view(), name="notification-ws-ticket"),
    path("<int:pk>/read/", NotificationReadView.as_view(), name="notification-read"),
]
