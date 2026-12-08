from django.core.serializers.json import DjangoJSONEncoder
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("leads", "0042_recordauditevent")]

    operations = [
        migrations.AddField(
            model_name="recordauditevent",
            name="changes",
            field=models.JSONField(blank=True, null=True, encoder=DjangoJSONEncoder),
        ),
    ]
