from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.urls import reverse

from notifications.services import create_notification

from .models import Conversation, Message
from .services import user_can_access_conversation


class DirectChatConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.user = self.scope.get("user")
        try:
            conversation_id = int(self.scope["url_route"]["kwargs"]["conversation_id"])
        except (KeyError, TypeError, ValueError):
            await self.close(code=4400)
            return
        self.conversation = await self.get_conversation(conversation_id)
        if not self.user or not self.user.is_authenticated or not self.conversation:
            await self.close(code=4403)
            return
        self.group_name = f"direct_chat_{self.conversation.pk}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.mark_messages_read()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        action = content.get("action")
        if action == "mark_read":
            await self.mark_messages_read()
            return
        if action != "send":
            return
        body = str(content.get("body") or "").strip()
        if not body or len(body) > 10000:
            return
        message = await self.save_message(body)
        await self.channel_layer.group_send(self.group_name, {"type": "chat.message", "message": message})

    async def chat_message(self, event):
        await self.send_json(event["message"])

    @database_sync_to_async
    def get_conversation(self, conversation_id):
        conversation = Conversation.objects.select_related("user_a", "user_b").filter(pk=conversation_id).first()
        return conversation if conversation and user_can_access_conversation(self.user, conversation) else None

    @database_sync_to_async
    def mark_messages_read(self):
        Message.objects.filter(conversation=self.conversation, is_read=False).exclude(sender_id=self.user.id).update(is_read=True)

    @database_sync_to_async
    def save_message(self, body):
        message = Message.objects.create(conversation=self.conversation, sender=self.user, body=body)
        self.conversation.last_message_preview = body[:255]
        self.conversation.save(update_fields=["last_message_preview", "updated_at"])
        recipient = self.conversation.other_user(self.user)
        create_notification(
            recipient,
            "Новое сообщение",
            f"{self.user.username}: {body[:160]}",
            kind="chat_message",
            url=reverse("messages_conversation", args=[self.conversation.pk]),
        )
        return {
            "id": message.pk,
            "body": message.body,
            "sender_id": self.user.id,
            "sender_name": self.user.username,
            "created_at": message.created_at.strftime("%d.%m.%Y %H:%M"),
            "is_own": True,
        }
