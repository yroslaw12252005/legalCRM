import threading
import time
from datetime import datetime, timedelta

from django.conf import settings
from django.db import close_old_connections
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from leads.models import Record
from smart_calendar.models import Booking

from .models import Notification


_monitor_thread = None
_monitor_lock = threading.Lock()


def create_notification(recipient, title, message, *, kind="general", record=None, booking=None, dedupe_key=""):
    if not recipient or not getattr(recipient, "is_active", True):
        return None
    if dedupe_key and Notification.objects.filter(recipient=recipient, dedupe_key=dedupe_key).exists():
        return None
    url = reverse("record", args=[record.pk]) if record else ""
    return Notification.objects.create(
        recipient=recipient,
        company=getattr(recipient, "companys", None),
        record=record,
        booking=booking,
        kind=kind,
        title=title,
        message=message,
        url=url,
        dedupe_key=dedupe_key,
    )


def notify_record_users(record, title, message, *, kind="record", dedupe_key=""):
    users = []
    if record.lawyer_id:
        users.append(record.lawyer)
    if record.representative_user_id:
        users.append(record.representative_user)
    if record.employees_KC and record.employees_KC != "Не прикреплён":
        operator = User.objects.filter(companys_id=record.companys_id, username=record.employees_KC, is_active=True).first()
        if operator:
            users.append(operator)
    seen = set()
    for user in users:
        if user and user.pk not in seen:
            create_notification(user, title, message, kind=kind, record=record, dedupe_key=dedupe_key)
            seen.add(user.pk)


def notify_company_roles(record, roles, title, message, *, kind="record", dedupe_key=""):
    users = User.objects.filter(companys_id=record.companys_id, is_active=True, status__in=roles)
    for user in users:
        create_notification(user, title, message, kind=kind, record=record, dedupe_key=dedupe_key)


def run_scheduled_notifications():
    now = timezone.now()
    cutoff = now - timedelta(minutes=15)
    records = Record.objects.filter(in_work=False, created_at__lte=cutoff).exclude(status__in=["Брак", "Отказ", "Договор", "Акт"])
    for record in records.iterator():
        dedupe_key = f"unprocessed-15-{record.pk}"
        if not Notification.objects.filter(record_id=record.pk, kind="unprocessed", dedupe_key=dedupe_key).exists():
            notify_company_roles(
                record,
                ["Администратор", "Менеджер", "Директор КЦ"],
                "Заявка не обработана",
                f"Заявка «{record.name or 'Без имени'}» не обработана более 15 минут.",
                kind="unprocessed",
                dedupe_key=dedupe_key,
            )

    for booking in Booking.objects.select_related("client", "employees").filter(date__isnull=False, time__isnull=False).iterator():
        try:
            appointment = datetime.combine(booking.date, datetime.strptime(booking.time, "%H:%M").time())
            if settings.USE_TZ:
                appointment = timezone.make_aware(appointment, timezone.get_current_timezone())
        except (TypeError, ValueError):
            continue
        seconds_left = (appointment - now).total_seconds()
        reminder = "24h" if 23 * 3600 <= seconds_left <= 24 * 3600 + 60 else "1h" if 59 * 60 <= seconds_left <= 60 * 60 + 60 else None
        if reminder and booking.employees_id:
            create_notification(
                booking.employees,
                "Напоминание о записи в офис",
                f"Запись клиента «{booking.client.name if booking.client else 'Без имени'}» состоится через {'24 часа' if reminder == '24h' else '1 час'}.",
                kind="office_booking_reminder",
                record=booking.client,
                booking=booking,
                dedupe_key=f"booking-{booking.pk}-{reminder}",
            )


def _monitor_loop():
    while True:
        close_old_connections()
        try:
            run_scheduled_notifications()
        except Exception:
            pass
        time.sleep(60)


def start_notification_monitor():
    global _monitor_thread
    if not getattr(settings, "NOTIFICATIONS_AUTO_MONITOR", True):
        return False
    with _monitor_lock:
        if _monitor_thread and _monitor_thread.is_alive():
            return False
        _monitor_thread = threading.Thread(target=_monitor_loop, name="notification-monitor", daemon=True)
        _monitor_thread.start()
        return True
