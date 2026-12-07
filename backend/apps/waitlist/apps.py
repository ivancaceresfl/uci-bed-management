from django.apps import AppConfig


class WaitlistConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.waitlist"

    def ready(self):
        from apps.beds.services import register_active_patient_guard
        from apps.waitlist.services import has_active_inpatient_on_bed

        register_active_patient_guard(has_active_inpatient_on_bed)
