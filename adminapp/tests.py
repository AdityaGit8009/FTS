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
