from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0013_rename_primary_lawyer_status")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="lead_access_rules",
            field=models.JSONField(blank=True, null=True),
        ),
    ]
