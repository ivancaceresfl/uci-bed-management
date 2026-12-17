from django.db.models import Exists, OuterRef
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import Throttled
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.notifications.models import Notification, NotificationRead
from apps.notifications.serializers import NotificationReadSerializer
from apps.notifications.services import (
    create_websocket_ticket,
    mark_all_notifications_read,
    mark_notification_read,
)
from apps.notifications.throttles import WebSocketTicketThrottle


class NotificationListView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        user = request.user
        read_subquery = NotificationRead.objects.filter(
            notification_id=OuterRef("pk"),
            user=user,
        )
        notifications = (
            Notification.objects.filter(recipient_role=user.role)
            .select_related("bed")
            .annotate(is_read=Exists(read_subquery))
        )
        unread_count = notifications.filter(is_read=False).count()
        latest = notifications.order_by("-created_at", "-pk")[:50]
        latest = list(latest)
        read_ids = set(
            NotificationRead.objects.filter(
                user=user,
                notification_id__in=[notification.pk for notification in latest],
            ).values_list("notification_id", flat=True)
        )
        data = NotificationReadSerializer(
            latest,
            many=True,
            context={"read_ids": read_ids},
        ).data
        return Response({"results": data, "unread_count": unread_count})


class NotificationReadView(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request, pk):
        notification = get_object_or_404(
            Notification.objects.filter(recipient_role=request.user.role),
            pk=pk,
        )
        mark_notification_read(notification=notification, user=request.user)
        return Response({"id": notification.pk, "is_read": True})


class NotificationReadAllView(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request):
        notifications = Notification.objects.filter(
            recipient_role=request.user.role,
        )
        marked_read = mark_all_notifications_read(
            notifications=notifications,
            user=request.user,
        )
        return Response(
            {"marked_read": marked_read},
            status=status.HTTP_200_OK,
        )


class WebSocketTicketView(APIView):
    permission_classes = (IsAuthenticated,)
    throttle_classes = (WebSocketTicketThrottle,)

    def post(self, request):
        token, expires_at = create_websocket_ticket(user=request.user)
        return Response(
            {"ticket": token, "expires_at": expires_at},
            status=status.HTTP_201_CREATED,
        )

    def throttled(self, request, wait):
        raise Throttled(
            wait=wait,
            detail="Se permiten como máximo 10 tickets WebSocket por minuto.",
        )
