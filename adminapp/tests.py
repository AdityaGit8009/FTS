from django.test import TestCase
from django.urls import reverse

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
