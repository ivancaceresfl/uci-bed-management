from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.notifications.models import Notification, WebSocketTicket


class Command(BaseCommand):
    help = (
        "Elimina notificaciones de más de 30 días y tickets WebSocket "
        "vencidos hace más de un día."
    )

    def handle(self, *args, **options):
        now = timezone.now()
        cutoff = now - timedelta(days=30)
        ticket_cutoff = now - timedelta(days=1)
        old_notifications = Notification.objects.filter(created_at__lt=cutoff)
        notification_count = old_notifications.count()
        old_notifications.delete()

        expired_tickets = WebSocketTicket.objects.filter(
            expires_at__lt=ticket_cutoff,
        )
        ticket_count = expired_tickets.count()
        expired_tickets.delete()

        self.stdout.write(
            self.style.SUCCESS(
                f"Notificaciones eliminadas: {notification_count}; "
                f"tickets vencidos eliminados: {ticket_count}."
            )
        )
