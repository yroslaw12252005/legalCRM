from contextvars import ContextVar
from ipaddress import ip_address

from asgiref.sync import iscoroutinefunction
from django.contrib.auth import get_user_model
from django.db import models, router, transaction
from django.utils.decorators import sync_and_async_middleware


AUDIT_EMAIL = "yrik@gmail.com"
audit_request = ContextVar("record_audit_request", default=None)

RECORD_FIELD_LABELS = {
    "name": "имя клиента",
    "phone": "телефон",
    "email": "электронная почта",
    "birth_date": "дата рождения",
    "social_links": "социальные сети",
    "description": "описание обращения",
    "work_comment_kc": "комментарий КЦ",
    "work_comment": "комментарий ЮПП",
    "work_comment_op": "комментарий отдела представителей",
    "status": "статус",
    "type": "тематика заявки",
    "employees_KC": "оператор",
    "employees_UPP": "юрист",
    "lawyer_id": "юрист",
    "employees_REP": "представитель",
    "representative_user_id": "представитель",
    "where": "источник заявки",
    "cost": "стоимость",
    "companys_id": "компания",
    "felial_id": "филиал",
    "in_work": "отметка «В работе»",
    "representative": "передача представителям",
    "doc": "ссылка на документ",
    "paid_online": "онлайн-оплата",
}

ASSIGNMENT_FIELDS = {
    "employees_UPP": "lawyer_id",
    "employees_REP": "representative_user_id",
}
ASSIGNMENT_SNAPSHOTS = {field: snapshot for snapshot, field in ASSIGNMENT_FIELDS.items()}


@sync_and_async_middleware
def RecordAuditMiddleware(get_response):
    if iscoroutinefunction(get_response):
        async def middleware(request):
            token = audit_request.set(request)
            try:
                return await get_response(request)
            finally:
                audit_request.reset(token)
    else:
        def middleware(request):
            token = audit_request.set(request)
            try:
                return get_response(request)
            finally:
                audit_request.reset(token)
    return middleware


def can_view_record_audit(user):
    if not user.is_authenticated or not user.is_active or user.email.lower() != AUDIT_EMAIL:
        return False
    # Legacy data can contain duplicate email addresses.
    return not get_user_model().objects.filter(email__iexact=AUDIT_EMAIL).exclude(pk=user.pk).exists()


class AuditedRelatedSave(models.Model):
    class Meta:
        abstract = True

    def save(self, force_insert=False, force_update=False, using=None, update_fields=None):
        using = using or router.db_for_write(type(self), instance=self)
        with transaction.atomic(using=using):
            return super().save(
                force_insert=force_insert, force_update=force_update, using=using, update_fields=update_fields,
            )


def write_record_audit(using, events):
    from .models import RecordAuditEvent

    if not events:
        return

    request = audit_request.get()
    user = request.user if request is not None else None
    actor = user.username if user is not None and user.is_authenticated else ""
    actor_id = user.pk if actor else None
    if request is not None and not actor:
        actor = "Без входа в CRM"
    address = request.META.get("REMOTE_ADDR", "") if request is not None else ""
    try:
        address = str(ip_address(address))
    except ValueError:
        address = None

    entries = [
        RecordAuditEvent(actor=actor, actor_id=actor_id, ip_address=address, **event)
        for event in events
    ]
    RecordAuditEvent.objects.using(using).bulk_create(entries)


def record_change_event(record_id, before, after, using):
    from .models import Record

    changed_fields = {
        label: ASSIGNMENT_FIELDS.get(field, field)
        for field, label in RECORD_FIELD_LABELS.items()
        if before[field] != after[field]
    }
    if not changed_fields:
        return None

    changes = []
    for label, field in changed_fields.items():
        value = after[field]
        related_model = Record._meta.get_field(field).related_model
        if related_model and value is not None:
            related = related_model._base_manager.using(using).filter(pk=value).first()
            value = str(related) if related is not None else str(value)
        elif field in ASSIGNMENT_SNAPSHOTS:
            value = after[ASSIGNMENT_SNAPSHOTS[field]]
        changes.append({"label": label, "value": value})

    return {
        "record_id": record_id,
        "action": "Изменены поля «" + "», «".join(changed_fields) + "»",
        "changes": changes,
    }
