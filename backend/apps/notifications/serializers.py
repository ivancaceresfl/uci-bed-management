from rest_framework import serializers

from apps.notifications.catalog import notification_route
from apps.notifications.models import Notification


class NotificationReadSerializer(serializers.ModelSerializer):
    bed_id = serializers.IntegerField(read_only=True, allow_null=True)
    bed_code = serializers.SerializerMethodField()
    destination = serializers.SerializerMethodField()
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = (
            "id",
            "event_type",
            "message",
            "bed_id",
            "bed_code",
            "destination",
            "created_at",
            "is_read",
        )
        read_only_fields = fields

    def get_bed_code(self, notification):
        return notification.bed.code if notification.bed_id else None

    def get_destination(self, notification):
        return notification_route(notification.event_type, notification.bed_id)

    def get_is_read(self, notification):
        return notification.pk in self.context.get("read_ids", set())
