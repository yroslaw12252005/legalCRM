from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from company.models import Companys
from leads.models import Record, RecordDocument


class RecordAuditTests(TestCase):
    def setUp(self):
        self.company = Companys.objects.create(title="CRM")
        self.owner = User.objects.create_user(username="audit_owner", email="Yrik@gmail.com", companys=self.company)
        self.editor = User.objects.create_superuser(
            username="audit_editor", email="editor@example.com", companys=self.company, status="Администратор",
        )
        self.record = Record.objects.create(companys=self.company, name="Клиент", description="Исходная тема")
        self.url = reverse("record", args=[self.record.pk])

    def test_async_card_edit_records_actor_and_address_but_only_owner_sees_history(self):
        self.client.force_login(self.editor)
        response = self.client.post(
            self.url, {"action": "update_topic", "type": "Семейка"},
            REMOTE_ADDR="2001:db8::18", HTTP_X_FORWARDED_FOR="203.0.113.18",
        )
        self.assertNotContains(response, "История действий")
        self.assertNotContains(response, "<dd>Семейка</dd>")
        self.assertNotContains(response, "2001:db8::18")
        event = self.record.audit_events.first()
        self.assertEqual(event.action, "Изменены поля «тематика заявки»")
        self.assertEqual(event.changes, [{"label": "тематика заявки", "value": "Семейка"}])
        self.assertEqual(event.actor, self.editor.username)
        self.assertEqual(event.actor_id, self.editor.pk)
        self.assertEqual(event.ip_address, "2001:db8::18")

        self.client.force_login(self.owner)
        response = self.client.get(self.url)
        self.assertContains(response, "История действий")
        self.assertContains(response, event.action)
        self.assertContains(response, "<dd>Семейка</dd>")
        self.assertContains(response, "2001:db8::18")
        self.assertIn("no-store", response.headers["Cache-Control"])

        other_record = Record.objects.create(companys=Companys.objects.create(title="Other CRM"), name="Другой клиент")
        self.assertEqual(self.client.get(reverse("record", args=[other_record.pk])).status_code, 404)

    def test_duplicate_email_cannot_open_history(self):
        User.objects.create_user(username="duplicate", email="yrik@gmail.com", companys=self.company)
        self.client.force_login(self.owner)
        self.assertNotContains(self.client.get(self.url), "История действий")

    def test_queryset_changes_and_document_actions(self):
        self.record.save()
        self.assertEqual(self.record.audit_events.count(), 1)
        Record.objects.filter(status="Новая").update(status="В работе")
        self.assertEqual(self.record.audit_events.first().changes, [{"label": "статус", "value": "В работе"}])
        Record.objects.filter(pk=self.record.pk).update(status="В работе")
        self.assertEqual(self.record.audit_events.count(), 2)

        doc = RecordDocument.objects.create(record=self.record, file_name="test.pdf", file_url="https://example.com/doc")
        self.assertEqual(self.record.audit_events.first().action, "Документ добавлен")
        doc.delete()
        self.assertEqual(self.record.audit_events.first().action, "Документ удалён")
        RecordDocument.objects.create(record=self.record, file_name="test.pdf", file_url="https://example.com/doc")
        self.record.delete()

    def test_multiple_changes_keep_new_values_and_resolve_assignments(self):
        self.record.lawyer = self.editor
        self.record.employees_UPP = self.editor.username
        self.record.description = ""
        self.record.paid_online = 10
        self.record.save()
        event = self.record.audit_events.first()
        self.assertEqual(event.changes, [
            {"label": "описание обращения", "value": ""},
            {"label": "юрист", "value": self.editor.username},
            {"label": "онлайн-оплата", "value": 10},
        ])

        self.editor.username = "renamed_editor"
        self.editor.save(update_fields=["username"])
        self.client.force_login(self.owner)
        response = self.client.get(self.url)
        self.assertContains(response, "<dd>Очищено</dd>")
        self.assertContains(response, "<dd>audit_editor</dd>")
