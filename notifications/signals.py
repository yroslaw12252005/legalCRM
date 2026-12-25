from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from leads.models import Record
from smart_calendar.models import Booking

from .services import create_notification, notify_company_roles, notify_record_users


@receiver(pre_save, sender=Record)
def remember_record_state(sender, instance, **kwargs):
    if instance.pk:
        instance._notification_old = Record.objects.filter(pk=instance.pk).values(
            "status", "employees_KC", "employees_UPP", "employees_REP", "lawyer_id", "representative_user_id"
        ).first()


@receiver(post_save, sender=Record)
def record_notifications(sender, instance, created, **kwargs):
    if created:
        notify_company_roles(
            instance,
            ["Оператор", "Администратор"],
            "Новая заявка",
            f"Поступила новая заявка «{instance.name or 'Без имени'}».",
            kind="new_record",
            dedupe_key=f"new-record-{instance.pk}",
        )
        notify_record_users(
            instance,
            "Заявка назначена вам",
            f"Вам назначена заявка «{instance.name or 'Без имени'}».",
            kind="assignment",
            dedupe_key=f"assignment-{instance.pk}-created",
        )
        return

    old = getattr(instance, "_notification_old", None) or {}
    if old.get("status") != instance.status and instance.status in {"Перезвон", "Недозвон"}:
        notify_record_users(
            instance,
            f"Статус: {instance.status}",
            f"По заявке «{instance.name or 'Без имени'}» установлен статус «{instance.status}».",
            kind="status",
        )
    assignment_changed = any(
        old.get(field) != getattr(instance, field, None)
        for field in ("employees_KC", "employees_UPP", "employees_REP", "lawyer_id", "representative_user_id")
    )
    if assignment_changed:
        notify_record_users(
            instance,
            "Клиент назначен вам",
            f"Заявка «{instance.name or 'Без имени'}» назначена вам или перераспределена.",
            kind="assignment",
        )


@receiver(post_save, sender=Booking)
def booking_notifications(sender, instance, created, **kwargs):
    if created and instance.employees_id:
        create_notification(
            instance.employees,
            "Запись в офис создана",
            f"Клиент «{instance.client.name if instance.client else 'Без имени'}» записан в офис на {instance.date} {instance.time}.",
            kind="office_booking",
            record=instance.client,
            booking=instance,
            dedupe_key=f"booking-created-{instance.pk}",
        )
