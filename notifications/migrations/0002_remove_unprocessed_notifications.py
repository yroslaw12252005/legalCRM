from django.db import migrations


def remove_unprocessed_notifications(apps, schema_editor):
    Notification = apps.get_model("notifications", "Notification")
    Notification.objects.filter(kind="unprocessed").delete()


class Migration(migrations.Migration):
    dependencies = [("notifications", "0001_initial")]

    operations = [migrations.RunPython(remove_unprocessed_notifications, migrations.RunPython.noop)]
