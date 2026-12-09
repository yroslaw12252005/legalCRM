from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from company.models import Companys
from leads.models import Record, RecordDocument


class EmployeeLeadAccessTests(TestCase):
    def setUp(self):
        self.company = Companys.objects.create(title="Доступ сотрудников")
        self.admin = self.make_employee("admin", "Администратор")
        self.operator = self.make_employee("operator", "Оператор")
        self.mine = Record.objects.create(companys=self.company, name="Моя заявка", employees_KC=self.operator.username)
        self.unassigned = Record.objects.create(companys=self.company, name="Свободная заявка", phone="+79995551208")
        self.other = Record.objects.create(companys=self.company, name="Чужая заявка", employees_KC="Другой оператор")
        self.hidden = Record.objects.create(companys=self.company, name="Закрытая заявка", status="Договор")
        self.outside = Record.objects.create(companys=Companys.objects.create(title="Другая компания"), name="Вне компании")

    def make_employee(self, username, role):
        return User.objects.create_user(username=username, email=f"{username}@example.com", companys=self.company, status=role)

    def change_rules(self, employee, rules):
        employee.lead_access_rules = rules
        employee.save(update_fields=["lead_access_rules"])

    def card_url(self, record):
        return reverse("record", args=[record.pk])

    def test_admin_saves_personal_rules_that_override_the_role(self):
        self.client.force_login(self.admin)
        url = reverse("update_employee", args=[self.operator.pk])
        self.assertContains(self.client.get(url), "Только не назначенные мне")
        profile = {
            "username": self.operator.username, "email": self.operator.email, "status": self.operator.status,
            "type_zp": User.SALARY_FIXED, "bet": "1000", "visible_mode": "custom", "visible_statuses": ["Новая"],
            "editable_mode": "custom", "editable_statuses": ["Договор"], "assignment_mode": "not_mine", "phone_mode": "show",
        }
        self.assertEqual(self.client.post(url, profile).status_code, 302)
        self.operator.refresh_from_db()
        self.assertEqual(self.operator.lead_access_rules, {
            "visible_statuses": ["Новая"], "editable_statuses": ["Договор"], "assignment": "not_mine", "phone": "show",
        })

        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(self.card_url(self.unassigned)).status_code, 200)
        self.assertEqual(self.client.get(self.card_url(self.other)).status_code, 200)
        for record in (self.mine, self.hidden, self.outside):
            self.assertEqual(self.client.get(self.card_url(record)).status_code, 404)
        self.assertEqual(self.client.get(reverse("update_record", args=[self.hidden.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("client_inform", args=[self.hidden.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("client_portal", args=[self.hidden.client_access_token])).status_code, 404)
        listing = self.client.get(reverse("all_leads"))
        self.assertContains(listing, self.unassigned.name)
        self.assertNotContains(listing, self.mine.name)
        self.assertNotContains(listing, self.hidden.name)
        search = self.client.get(reverse("search"), {"q": self.hidden.name})
        self.assertNotContains(search, self.hidden.name)

        url = self.card_url(self.unassigned)
        self.assertEqual(self.client.post(url, {"action": "update_status", "status": "Перезвон"}).status_code, 200)
        self.unassigned.refresh_from_db()
        self.assertEqual(self.unassigned.status, "Новая")
        self.assertRedirects(self.client.post(url, {"action": "update_status", "status": "Договор"}), reverse("all_leads"))
        self.unassigned.refresh_from_db()
        self.assertEqual(self.unassigned.status, "Договор")
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_bulk_status_uses_both_personal_status_rules_and_visibility(self):
        self.change_rules(self.operator, {"assignment": "all", "visible_statuses": ["Новая"], "editable_statuses": ["Договор"]})
        self.client.force_login(self.operator)
        self.assertContains(self.client.get(self.card_url(self.mine)), self.mine.name)
        self.assertContains(self.client.get(self.card_url(self.unassigned)), self.unassigned.name)
        url = reverse("all_leads_bulk_in_work")
        payload = {"action": "change_status", "selected_records": [self.unassigned.pk, self.hidden.pk]}
        self.client.post(url, {**payload, "bulk_status": "Перезвон"})
        self.unassigned.refresh_from_db()
        self.assertEqual(self.unassigned.status, "Новая")
        self.client.post(url, {**payload, "bulk_status": "Договор"})
        self.unassigned.refresh_from_db()
        self.assertEqual(self.unassigned.status, "Договор")
        self.assertFalse(self.hidden.audit_events.filter(changes__isnull=False).exists())

    def test_phone_mode_uses_role_can_expand_it_and_hides_number_in_direct_edit(self):
        manager = self.make_employee("manager", "Менеджер")
        self.client.force_login(manager)
        url = self.card_url(self.unassigned)
        self.assertNotContains(self.client.get(url), self.unassigned.phone)
        self.change_rules(manager, {"phone": "show"})
        self.assertContains(self.client.get(url), self.unassigned.phone)

        self.change_rules(self.admin, {"phone": "hide", "assignment": "mine"})
        self.unassigned.lawyer = self.admin
        self.unassigned.save(update_fields=["lawyer"])
        self.client.force_login(self.admin)
        self.assertNotContains(self.client.get(url), self.unassigned.phone)
        self.assertNotContains(self.client.get(reverse("update_record", args=[self.unassigned.pk])), self.unassigned.phone)
        self.assertNotContains(self.client.get(reverse("search"), {"q": self.unassigned.phone}), self.unassigned.name)
        self.assertEqual(self.client.get(self.card_url(self.other)).status_code, 404)
        doc = RecordDocument.objects.create(record=self.hidden, file_name="test.pdf", file_url="https://example.com/doc")
        self.assertEqual(self.client.get(reverse("download_document", args=[doc.pk])).status_code, 404)
