from django.test import TestCase
from django.urls import reverse

from mainapp.models import File, FileMovement
from mainapp.testing import TrackerFixtures


class FileRoutingTests(TrackerFixtures, TestCase):
    def test_create_forward_return_close_through_employee_pages(self):
        self.sign_in(self.author)
        response = self.client.post(reverse("initiatefile"), {
            "title": "Office supplies", "subject": "Monthly order", "priority": "HIGH",
            "emp_id": self.reviewer.pk, "remarks": "Review the quantities",
        })
        self.assertRedirects(response, reverse("viewfiles"))
        file = File.objects.get()
        self.assertEqual((file.initiated_by, file.current_holder), (self.author, self.reviewer))

        self.sign_in(self.reviewer)
        self.client.post(reverse("forwardfile", args=[file.pk]), {
            "emp_id": self.colleague.pk, "remarks": "Check the invoice",
        })
        file.refresh_from_db()
        self.assertEqual((file.status, file.current_holder), ("IN_PROGRESS", self.colleague))

        self.sign_in(self.colleague)
        self.client.post(reverse("returnfile", args=[file.pk]), {"remarks": "Checked"})
        file.refresh_from_db()
        self.assertEqual(file.current_holder, self.reviewer)

        self.sign_in(self.author)
        self.client.post(reverse("closefile", args=[file.pk]), {"remarks": "Filed"})
        file.refresh_from_db()
        self.assertEqual(file.status, "CLOSED")
        self.assertIsNotNone(file.closed_at)
        self.assertEqual(list(file.movements.values_list(
            "action", "from_employee_id", "to_employee_id", "remarks",
        )), [
            ("CREATE", self.author.pk, self.reviewer.pk, "Review the quantities"),
            ("FORWARD", self.reviewer.pk, self.colleague.pk, "Check the invoice"),
            ("RETURN", self.colleague.pk, self.reviewer.pk, "Checked"),
            ("CLOSE", self.author.pk, None, "Filed"),
        ])

    def test_history_includes_current_holder_and_previous_participants(self):
        held = File.objects.create(title="Legacy handoff", initiated_by=self.author, current_holder=self.reviewer)
        handled = File.objects.create(title="Past handoff", initiated_by=self.author, current_holder=self.colleague)
        for _ in range(2):
            FileMovement.objects.create(file=handled, from_employee=self.reviewer, to_employee=self.colleague, action="FORWARD")
        File.objects.create(title="Other colleague file", initiated_by=self.colleague, current_holder=self.colleague)

        self.sign_in(self.reviewer)
        response = self.client.get(reverse("viewfiles"))
        self.assertCountEqual(response.context["handled_files"], [held, handled])
        self.assertNotContains(response, "Other colleague file")
