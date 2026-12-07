from django.apps import AppConfig


class HousekeepingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.housekeeping"

    def ready(self):
        from apps.beds.services import register_bed_status_handler
        from apps.housekeeping.services import handle_bed_status_transition

        register_bed_status_handler(handle_bed_status_transition)
