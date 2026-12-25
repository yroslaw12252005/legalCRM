from .models import Conversation, Message


def unread_count(request):
    if not getattr(request.user, "is_authenticated", False):
        return {"messages_unread_count": 0}
    try:
        conversations = Conversation.objects.filter(company_id=request.user.companys_id).filter(user_a=request.user) | Conversation.objects.filter(company_id=request.user.companys_id, user_b=request.user)
        count = Message.objects.filter(conversation__in=conversations, is_read=False).exclude(sender=request.user).count()
    except Exception:
        count = 0
    return {"messages_unread_count": count}
