import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("leads", "0041_record_representative_user")]

    operations = [
        migrations.CreateModel(
            name="RecordAuditEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("occurred_at", models.DateTimeField(auto_now_add=True)),
                ("action", models.TextField()),
                ("actor", models.CharField(blank=True, max_length=150)),
                ("actor_id", models.PositiveBigIntegerField(null=True)),
                ("ip_address", models.GenericIPAddressField(null=True, unpack_ipv4=True)),
                ("record", models.ForeignKey(db_index=False, on_delete=django.db.models.deletion.CASCADE, related_name="audit_events", to="leads.record")),
            ],
            options={
                "ordering": ["-occurred_at", "-id"],
                "indexes": [models.Index(fields=["record", "-occurred_at", "-id"], name="record_audit_timeline_idx")],
            },
        ),
    ]
