from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Notification


@login_required
def registry(request):
    notifications = Notification.objects.filter(recipient=request.user).select_related("record")[:200]
    return render(request, "notifications/registry.html", {"notifications": notifications})


@login_required
def unread(request):
    items = list(Notification.objects.filter(recipient=request.user, is_read=False).order_by("-created_at")[:10])
    return JsonResponse({
        "count": Notification.objects.filter(recipient=request.user, is_read=False).count(),
        "latest_id": items[0].pk if items else 0,
        "notifications": [{"id": item.pk, "title": item.title, "message": item.message, "url": item.url} for item in reversed(items)],
    })


@login_required
@require_POST
def mark_read(request, pk):
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    notification.is_read = True
    notification.read_at = timezone.now()
    notification.save(update_fields=["is_read", "read_at"])
    return JsonResponse({"status": "ok", "url": notification.url or reverse("notification_registry")})


@login_required
@require_POST
def mark_all_read(request):
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True, read_at=timezone.now())
    return JsonResponse({"status": "ok"})
