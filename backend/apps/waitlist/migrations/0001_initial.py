import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("accounts", "0001_initial"),
        ("beds", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="WaitlistEntry",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("full_name", models.CharField(max_length=150)),
                ("document_number", models.CharField(max_length=50)),
                ("age", models.PositiveSmallIntegerField()),
                ("reason", models.TextField()),
                (
                    "severity",
                    models.CharField(
                        choices=[
                            ("critico", "Crítico"),
                            ("urgente", "Urgente"),
                            ("estable", "Estable"),
                        ],
                        max_length=20,
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("en_espera", "En espera"),
                            ("asignado", "Asignado"),
                            ("cancelado", "Cancelado"),
                        ],
                        default="en_espera",
                        max_length=20,
                    ),
                ),
                ("assigned_at", models.DateTimeField(blank=True, null=True)),
                ("cancel_reason", models.TextField(blank=True, default="")),
                (
                    "assigned_bed",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="waitlist_entries",
                        to="beds.bed",
                    ),
                ),
                (
                    "assigned_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="waitlist_assignments",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ("created_at", "pk"),
                "indexes": [
                    models.Index(
                        fields=["status", "created_at"],
                        name="waitentry_status_time_idx",
                    ),
                    models.Index(
                        fields=["assigned_bed", "status", "assigned_at"],
                        name="waitentry_bed_assign_idx",
                    ),
                ],
                "constraints": [
                    models.UniqueConstraint(
                        condition=Q(("status", "en_espera")),
                        fields=("document_number",),
                        name="waitentry_pending_doc_uniq",
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="WaitlistLog",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "event_type",
                    models.CharField(
                        choices=[
                            ("alta", "Alta"),
                            ("cambio_gravedad", "Cambio de gravedad"),
                            ("asignacion", "Asignación"),
                            ("cancelacion", "Cancelación"),
                        ],
                        max_length=20,
                    ),
                ),
                ("detail", models.TextField()),
                (
                    "changed_by",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="waitlist_logs",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "entry",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="logs",
                        to="waitlist.waitlistentry",
                    ),
                ),
            ],
            options={
                "ordering": ("-created_at", "-pk"),
                "indexes": [
                    models.Index(
                        fields=["entry", "created_at"],
                        name="waitlog_entry_created_idx",
                    )
                ],
            },
        ),
    ]
