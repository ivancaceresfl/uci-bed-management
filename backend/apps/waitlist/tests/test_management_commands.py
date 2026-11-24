from io import StringIO

import pytest
from django.core.management import call_command

from apps.waitlist.models import WaitlistEntry, WaitlistLog


@pytest.mark.django_db
def test_load_example_waitlist_is_idempotent(admin_user):
    first_output = StringIO()
    call_command("load_example_waitlist", stdout=first_output)
    first_entry_count = WaitlistEntry.objects.count()
    first_log_count = WaitlistLog.objects.count()

    second_output = StringIO()
    call_command("load_example_waitlist", stdout=second_output)

    assert first_entry_count == 3
    assert first_log_count == 3
    assert WaitlistEntry.objects.count() == first_entry_count
    assert WaitlistLog.objects.count() == first_log_count
    assert "Entradas ficticias creadas: 3." in first_output.getvalue()
    assert "Entradas ficticias creadas: 0." in second_output.getvalue()
