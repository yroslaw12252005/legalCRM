from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "notifications"

    def ready(self):
        from . import signals  # noqa: F401
        from .services import start_notification_monitor

        start_notification_monitor()
