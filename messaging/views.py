from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.models import User
from notifications.services import create_notification

from .models import Conversation, Message
from .services import get_or_create_conversation, user_can_access_conversation


def _colleagues(user):
    return User.objects.filter(companys_id=user.companys_id, is_active=True).exclude(pk=user.pk).order_by("username")


def _conversation_rows(user):
    conversations = Conversation.objects.filter(company_id=user.companys_id).filter(user_a=user) | Conversation.objects.filter(company_id=user.companys_id, user_b=user)
    conversations = conversations.select_related("user_a", "user_b").order_by("-updated_at")
    conversation_map = {item.other_user(user).pk: item for item in conversations}
    rows = []
    for colleague in _colleagues(user):
        conversation = conversation_map.get(colleague.pk)
        rows.append({
            "user": colleague,
            "conversation": conversation,
            "unread": Message.objects.filter(conversation=conversation, is_read=False).exclude(sender=user).count() if conversation else 0,
        })
    rows.sort(key=lambda row: row["conversation"].updated_at.timestamp() if row["conversation"] else -1, reverse=True)
    return rows


@login_required
def inbox(request):
    return render(request, "messaging/inbox.html", {"colleague_rows": _conversation_rows(request.user), "active_conversation": None})


@login_required
def open_conversation(request, user_id):
    other = get_object_or_404(_colleagues(request.user), pk=user_id)
    conversation = get_or_create_conversation(request.user, other)
    return redirect("messages_conversation", conversation_id=conversation.pk)


@login_required
def conversation_page(request, conversation_id):
    conversation = get_object_or_404(Conversation.objects.select_related("user_a", "user_b"), pk=conversation_id)
    if not user_can_access_conversation(request.user, conversation):
        return redirect("messages_inbox")
    other = conversation.other_user(request.user)
    chat_messages = list(conversation.messages.select_related("sender")[:300])
    Message.objects.filter(conversation=conversation, is_read=False).exclude(sender=request.user).update(is_read=True)
    return render(request, "messaging/inbox.html", {
        "colleague_rows": _conversation_rows(request.user),
        "active_conversation": conversation,
        "other_user": other,
        "chat_messages": chat_messages,
    })


@login_required
@require_POST
def upload_attachment(request, conversation_id):
    conversation = get_object_or_404(Conversation.objects.select_related("user_a", "user_b"), pk=conversation_id)
    if not user_can_access_conversation(request.user, conversation):
        return JsonResponse({"error": "forbidden"}, status=403)
    uploaded = request.FILES.get("file")
    if not uploaded:
        return JsonResponse({"error": "file is required"}, status=400)
    if uploaded.size > 25 * 1024 * 1024:
        return JsonResponse({"error": "Максимальный размер файла — 25 МБ"}, status=400)
    content_type = uploaded.content_type or "application/octet-stream"
    message = Message.objects.create(
        conversation=conversation,
        sender=request.user,
        attachment=uploaded,
        attachment_name=uploaded.name[:255],
        attachment_type=content_type,
        is_voice=content_type.startswith("audio/"),
    )
    conversation.last_message_preview = "🎤 Голосовое сообщение" if message.is_voice else f"📎 {message.attachment_name}"
    conversation.save(update_fields=["last_message_preview", "updated_at"])
    recipient = conversation.other_user(request.user)
    create_notification(
        recipient,
        "Новое сообщение",
        f"{request.user.username}: {conversation.last_message_preview}",
        kind="chat_message",
        url=reverse("messages_conversation", args=[conversation.pk]),
    )
    from asgiref.sync import async_to_sync
    from channels.layers import get_channel_layer
    async_to_sync(get_channel_layer().group_send)(
        f"direct_chat_{conversation.pk}",
        {
            "type": "chat.message",
            "message": {
                "id": message.pk,
                "body": "",
                "sender_id": request.user.id,
                "sender_name": request.user.username,
                "created_at": message.created_at.strftime("%d.%m.%Y %H:%M"),
                "attachment_url": message.attachment.url,
                "attachment_name": message.attachment_name,
                "is_voice": message.is_voice,
            },
        },
    )
    return JsonResponse({"id": message.pk, "url": message.attachment.url, "name": message.attachment_name, "is_voice": message.is_voice})


@login_required
@require_POST
def send_message(request, conversation_id):
    conversation = get_object_or_404(Conversation.objects.select_related("user_a", "user_b"), pk=conversation_id)
    if not user_can_access_conversation(request.user, conversation):
        return JsonResponse({"error": "forbidden"}, status=403)
    body = (request.POST.get("body") or "").strip()
    if not body or len(body) > 10000:
        return JsonResponse({"error": "Введите сообщение до 10000 символов"}, status=400)

    message = Message.objects.create(conversation=conversation, sender=request.user, body=body)
    conversation.last_message_preview = body[:255]
    conversation.save(update_fields=["last_message_preview", "updated_at"])
    recipient = conversation.other_user(request.user)
    create_notification(
        recipient,
        "Новое сообщение",
        f"{request.user.username}: {body[:160]}",
        kind="chat_message",
        url=reverse("messages_conversation", args=[conversation.pk]),
    )

    from asgiref.sync import async_to_sync
    from channels.layers import get_channel_layer
    async_to_sync(get_channel_layer().group_send)(
        f"direct_chat_{conversation.pk}",
        {"type": "chat.message", "message": {
            "id": message.pk,
            "body": message.body,
            "sender_id": request.user.id,
            "sender_name": request.user.username,
            "created_at": message.created_at.strftime("%d.%m.%Y %H:%M"),
        }},
    )
    return JsonResponse({"id": message.pk, "ok": True})
