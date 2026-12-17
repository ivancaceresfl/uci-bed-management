from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.notifications"

    def ready(self):
        from apps.core.events import register_event_handler
        from apps.notifications.events import handle_domain_event

        register_event_handler(handle_domain_event)
