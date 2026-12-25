from .models import Notification


def notifications(request):
    if not getattr(request.user, "is_authenticated", False):
        return {"notification_unread_count": 0}
    try:
        count = Notification.objects.filter(recipient=request.user, is_read=False).count()
    except Exception:
        count = 0
    return {"notification_unread_count": count}
