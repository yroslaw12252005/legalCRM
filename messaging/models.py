from django.conf import settings
from django.db import models


class Conversation(models.Model):
    company = models.ForeignKey("company.Companys", on_delete=models.CASCADE)
    user_a = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_conversations_a")
    user_b = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_conversations_b")
    updated_at = models.DateTimeField(auto_now=True)
    last_message_preview = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["company", "user_a", "user_b"], name="unique_company_direct_chat"),
        ]
        ordering = ["-updated_at", "-id"]

    def other_user(self, user):
        return self.user_b if self.user_a_id == user.id else self.user_a


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_chat_messages")
    body = models.TextField(blank=True)
    attachment = models.FileField(upload_to="chat_attachments/%Y/%m/%d/", null=True, blank=True)
    attachment_name = models.CharField(max_length=255, blank=True)
    attachment_type = models.CharField(max_length=80, blank=True)
    is_voice = models.BooleanField(default=False)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at", "id"]
