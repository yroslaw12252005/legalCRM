from django.db.models import Q

from .access import lead_access_rules, status_variants
from .models import Record


def representative_assignment(user):
    return Q(representative_user=user) | Q(representative_user__isnull=True, employees_REP=user.username)


def lawyer_assignment(user):
    return Q(lawyer=user) | Q(lawyer__isnull=True, employees_UPP=user.username)


def base_records_for_user(user):
    if not user.companys_id:
        return Record.objects.none()
    records = Record.objects.filter(companys_id=user.companys_id)
    if user.status in {"Директор КЦ", "Оператор", "Администратор"}:
        return records
    if user.status in {"Директор представителей", "Представитель"}:
        return records.filter(representative=True)
    return records.filter(felial_id=user.felial_id)


def visible_records_for_user(records, user):
    rules = lead_access_rules(user)
    assignment_mode = rules.get("assignment")
    if user.status in {"Директор ЮПП", "Менеджер"}:
        records = records.filter(in_work=True)
    if assignment_mode in {"mine", "not_mine"}:
        assigned = Q(employees_KC=user.username) | lawyer_assignment(user) | representative_assignment(user)
        records = records.filter(assigned) if assignment_mode == "mine" else records.exclude(assigned)
    elif assignment_mode != "all":
        if user.status == "Оператор":
            records = records.filter(employees_KC=user.username)
        elif user.status in {"Юрист первичник", "ОП"}:
            records = records.filter(lawyer_assignment(user))
        elif user.status == "Представитель":
            records = records.filter(representative_assignment(user))

    statuses = rules.get("visible_statuses")
    if statuses is not None:
        records = records.filter(status__in={value for status in statuses for value in status_variants(status)})
    return records


def has_custom_lead_visibility(user):
    rules = lead_access_rules(user)
    return rules.get("visible_statuses") is not None or rules.get("assignment") in {"all", "mine", "not_mine"}


def restrict_by_lead_visibility(queryset, user, lead_field="pk"):
    """Limit another entry point to the employee's configured lead zone."""
    if not has_custom_lead_visibility(user):
        return queryset
    visible = visible_records_for_user(base_records_for_user(user), user).order_by().values("pk")
    return queryset.filter(**{f"{lead_field}__in": visible})
