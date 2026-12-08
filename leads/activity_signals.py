from django.db.models.signals import post_delete, post_save, pre_delete
from django.dispatch import receiver
from django.utils import timezone

from contract.models import Contract
from cost.models import Surcharge
from marketplace.models import LeadPurchase
from smart_calendar.models import Booking, CallBooking, RepresentativeBooking

from .audit import write_record_audit
from .models import Record, RecordDocument


def touch_record(record_id, using, action=None):
    if record_id:
        Record.objects.using(using).filter(pk=record_id).update(updated_at=timezone.now())
        if action:
            write_record_audit(using, [{"record_id": record_id, "action": action}])


def is_direct_deletion(sender, origin):
    return isinstance(origin, sender) or getattr(origin, "model", None) is sender


RELATED_ACTIONS = {
    RecordDocument: ("Документ добавлен", "Документ обновлён", "Документ удалён"),
    Contract: ("Договор добавлен", "Договор обновлён", "Договор удалён"),
    Booking: ("Приём в офисе назначен", "Запись на приём обновлена", "Запись на приём удалена"),
    CallBooking: ("Созвон назначен", "Запись на созвон обновлена", "Запись на созвон удалена"),
    RepresentativeBooking: ("Встреча с представителем назначена", "Встреча с представителем обновлена", "Встреча с представителем удалена"),
}


@receiver([post_save, post_delete], sender=RecordDocument)
@receiver([post_save, post_delete], sender=Contract)
@receiver([post_save, post_delete], sender=Booking)
@receiver([post_save, post_delete], sender=CallBooking)
@receiver([post_save, post_delete], sender=RepresentativeBooking)
def touch_record_for_related_item(sender, instance, signal, using, created=False, raw=False, origin=None, **kwargs):
    if raw:
        return
    record_id = instance.record_id if sender in (RecordDocument, Contract) else instance.client_id
    if signal is post_save:
        action = RELATED_ACTIONS[sender][0 if created else 1]
    else:
        action = RELATED_ACTIONS[sender][2] if is_direct_deletion(sender, origin) else None
    touch_record(record_id, using, action)


@receiver(post_save, sender=Surcharge)
def touch_record_for_saved_surcharge(sender, instance, using, created, raw, **kwargs):
    if raw:
        return
    record_id = Contract.objects.using(using).filter(pk=instance.contract_id).values_list("record_id", flat=True).first()
    action = "Доплата добавлена" if created else "Доплата обновлена"
    if not created and instance.is_paid and "is_paid" in (kwargs.get("update_fields") or ()):
        action = "Оплата доплаты подтверждена"
    touch_record(record_id, using, action)


@receiver(pre_delete, sender=Surcharge)
def touch_record_for_deleted_surcharge(sender, instance, using, origin, **kwargs):
    record_id = Contract.objects.using(using).filter(pk=instance.contract_id).values_list("record_id", flat=True).first()
    action = "Доплата удалена" if is_direct_deletion(sender, origin) else None
    touch_record(record_id, using, action)


@receiver([post_save, post_delete], sender=LeadPurchase)
def touch_record_for_marketplace_purchase(sender, instance, using, **kwargs):
    touch_record(instance.crm_record_id, using)
