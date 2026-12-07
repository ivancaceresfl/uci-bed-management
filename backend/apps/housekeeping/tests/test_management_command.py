import pytest
from django.core.management import call_command

from apps.beds.choices import BedStatus
from apps.housekeeping.models import BedTask


@pytest.mark.django_db
def test_sync_bed_tasks_command_is_idempotent(bed_factory, capsys):
    bed_factory(status=BedStatus.EN_LIMPIEZA)
    bed_factory(status=BedStatus.EN_MANTENIMIENTO)

    call_command("sync_bed_tasks")
    first_count = BedTask.objects.count()
    call_command("sync_bed_tasks")
    second_count = BedTask.objects.count()

    assert first_count == 2
    assert second_count == first_count
    assert "Se sincronizaron 0 tareas" in capsys.readouterr().out
