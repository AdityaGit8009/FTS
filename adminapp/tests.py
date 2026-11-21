from django.test import TestCase
from django.urls import reverse

from mainapp.models import Department, Employee, File
from mainapp.testing import TrackerFixtures


class DirectoryAccessTests(TrackerFixtures, TestCase):
    def test_deleted_admin_account_can_no_longer_open_the_directory(self):
        self.sign_in()
        self.admin.delete()
        self.assertRedirects(self.client.get(reverse("viewemp")), reverse("adminlogin"))
        self.assertNotIn("adminid", self.client.session)

    def test_deleted_employee_profile_is_handled_on_every_profile_page(self):
        self.sign_in(self.author)
        self.author.delete()
        for page in ("viewprofile", "updateprofile", "viewfiles", "empdash"):
            self.assertRedirects(self.client.get(reverse(page)), reverse("userlogin"))

    def test_using_another_portal_replaces_the_previous_role(self):
        self.sign_in()
        previous_key = self.client.session.session_key
        self.sign_in(self.author)
        self.assertNotEqual(self.client.session.session_key, previous_key)
        self.assertNotIn("adminid", self.client.session)
        self.assertRedirects(self.client.get(reverse("viewallfiles")), reverse("adminlogin"))
        self.assertEqual(self.client.get(reverse("viewfiles")).status_code, 200)

    def test_reusing_an_email_does_not_reassign_an_open_session(self):
        self.sign_in(self.author)
        original_email = self.author.log.username
        self.author.log.username = "renamed@example.test"
        self.author.log.save()
        self.reviewer.log.username = original_email
        self.reviewer.log.save()
        self.assertRedirects(self.client.get(reverse("viewfiles")), reverse("userlogin"))

    def test_directory_deletion_requires_post_and_preserves_protected_employees(self):
        self.sign_in()
        empty = Department.objects.create(dept_name="Vacant")
        file = File.objects.create(title="Archived", initiated_by=self.author, current_holder=self.reviewer)
        for route, record in (("deletedept", empty), ("deleteemp", self.author), ("deletefile", file)):
            self.assertEqual(self.client.get(reverse(route, args=[record.pk])).status_code, 405)
            self.assertTrue(type(record).objects.filter(pk=record.pk).exists())
        self.client.post(reverse("deleteemp", args=[self.author.pk]))
        self.assertTrue(Employee.objects.filter(pk=self.author.pk).exists())
        self.client.post(reverse("deletedept", args=[empty.pk]))
        self.assertFalse(Department.objects.filter(pk=empty.pk).exists())

    def test_employee_file_deletion_belongs_to_the_author(self):
        file = File.objects.create(title="Draft", initiated_by=self.author, current_holder=self.reviewer)
        url = reverse("emp_deletefile", args=[file.pk])
        self.sign_in(self.reviewer)
        self.client.post(url)
        self.assertTrue(File.objects.filter(pk=file.pk).exists())
        self.sign_in(self.author)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertContains(self.client.get(reverse("viewfiles")), f'action="{url}"')
        self.client.post(url)
        self.assertFalse(File.objects.filter(pk=file.pk).exists())


class FileAdministrationTests(TrackerFixtures, TestCase):
    def setUp(self):
        self.sign_in()
        self.file = File.objects.create(title="Order", initiated_by=self.author, current_holder=self.author)
        self.url = reverse("editfile", args=[self.file.pk])

    def test_invalid_holder_and_status_do_not_change_file_or_history(self):
        response = self.client.post(self.url, {
            "title": "Changed", "priority": "LOW", "current_holder": "invalid", "status": "INVALID",
        })
        self.assertEqual(set(response.context["form"].errors), {"current_holder", "status"})
        self.file.refresh_from_db()
        self.assertEqual(self.file.title, "Order")
        self.assertFalse(self.file.movements.exists())

    def test_editing_a_closed_record_keeps_its_original_closure(self):
        data = {"title": "Order", "priority": "HIGH", "current_holder": self.reviewer.pk, "status": "CLOSED"}
        self.client.post(self.url, data)
        self.file.refresh_from_db()
        closed_at = self.file.closed_at
        self.assertIsNotNone(closed_at)
        self.client.post(self.url, {**data, "title": "Final order"})
        self.file.refresh_from_db()
        self.assertEqual(self.file.closed_at, closed_at)
        self.assertEqual(list(self.file.movements.values_list("action", flat=True)), ["FORWARD", "CLOSE"])
