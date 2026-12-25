from django.conf import settings
from django.db import models


class Notification(models.Model):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    company = models.ForeignKey("company.Companys", on_delete=models.CASCADE, null=True, blank=True)
    record = models.ForeignKey("leads.Record", on_delete=models.CASCADE, null=True, blank=True, related_name="notifications")
    booking = models.ForeignKey("smart_calendar.Booking", on_delete=models.CASCADE, null=True, blank=True)
    kind = models.CharField(max_length=60, default="general")
    title = models.CharField(max_length=255)
    message = models.TextField()
    url = models.CharField(max_length=500, blank=True)
    dedupe_key = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "-created_at"]),
            models.Index(fields=["company", "-created_at"]),
        ]
