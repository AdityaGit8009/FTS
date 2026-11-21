from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from mainapp import workflow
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

    def test_directory_query_count_is_independent_of_the_number_of_files(self):
        def incoming(title):
            file = File.objects.create(title=title, initiated_by=self.author, current_holder=self.reviewer)
            FileMovement.objects.create(file=file, action="CREATE", from_employee=self.author, to_employee=self.reviewer)

        incoming("First record")
        self.sign_in(self.reviewer)
        self.client.get(reverse("viewfiles"))
        with CaptureQueriesContext(connection) as one:
            self.client.get(reverse("viewfiles"))
        for index in range(4):
            incoming(f"Additional record {index}")
        with CaptureQueriesContext(connection) as many:
            response = self.client.get(reverse("viewfiles"))
        self.assertContains(response, "Additional record 3")
        self.assertEqual(len(many), len(one))

    def test_optional_assignee_and_invalid_forward(self):
        self.sign_in(self.author)
        data = {"title": "Local record", "subject": "", "priority": "LOW"}
        invalid = self.client.post(reverse("initiatefile"), {**data, "emp_id": "missing"})
        self.assertFormError(invalid.context["assignment"], "emp_id", "Select a valid choice. That choice is not one of the available choices.")
        self.assertFalse(File.objects.exists())
        self.client.post(reverse("initiatefile"), data)
        file = File.objects.get()
        self.assertEqual(file.current_holder, self.author)
        for recipient in ("", "invalid", self.author.pk, 99999):
            response = self.client.post(reverse("forwardfile", args=[file.pk]), {"emp_id": recipient})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["assignment"].errors)
        self.assertEqual(file.movements.count(), 1)
        page = self.client.get(reverse("forwardfile", args=[file.pk]))
        self.assertContains(page, '<optgroup label="Finance">')
        self.assertContains(page, f'<option value="{self.reviewer.pk}">')

    def test_invalid_file_metadata_is_redisplayed_without_creating_a_file(self):
        self.sign_in(self.author)
        response = self.client.post(reverse("initiatefile"), {
            "title": "   ", "subject": "Keep this description", "priority": "UNKNOWN",
            "remarks": "Keep this remark", "emp_id": self.reviewer.pk,
        })
        self.assertEqual(set(response.context["form"].errors), {"title", "priority"})
        self.assertContains(response, "Keep this description")
        self.assertContains(response, "Keep this remark")
        self.assertContains(response, f'value="{self.reviewer.pk}" selected')
        self.assertFalse(File.objects.exists())

    def test_initial_movement_failure_rolls_back_creation_before_upload(self):
        file = File(title="Unfinished", attachment=SimpleUploadedFile("order.pdf", b"test document"))
        with patch.object(FileMovement.objects, "create", side_effect=RuntimeError("audit unavailable")):
            with self.assertRaisesMessage(RuntimeError, "audit unavailable"):
                workflow.initiate(file, self.author, self.reviewer, "")
        self.assertFalse(File.objects.exists())

    def test_stale_handoffs_and_repeated_closes_cannot_append_movements(self):
        file = File.objects.create(title="Review", initiated_by=self.author, current_holder=self.author)
        self.assertTrue(workflow.handoff(file, self.author, self.reviewer, "FORWARD", "First"))
        self.assertFalse(workflow.handoff(file, self.author, self.colleague, "FORWARD", "Stale"))
        self.assertTrue(workflow.close(file, self.author, "Complete"))
        self.assertFalse(workflow.close(file, self.author, "Again"))
        self.assertFalse(workflow.handoff(file, self.reviewer, self.author, "RETURN", "Late"))
        self.assertEqual(list(file.movements.values_list("action", flat=True)), ["FORWARD", "CLOSE"])

    def test_movement_failure_restores_the_previous_holder(self):
        file = File.objects.create(title="Pending", initiated_by=self.author, current_holder=self.author)
        with patch.object(FileMovement.objects, "create", side_effect=RuntimeError("audit unavailable")):
            with self.assertRaisesMessage(RuntimeError, "audit unavailable"):
                workflow.handoff(file, self.author, self.reviewer, "FORWARD", "")
        file.refresh_from_db()
        self.assertEqual((file.current_holder, file.status), (self.author, "OPEN"))

    def test_employee_edits_validate_metadata_and_preserve_assignments(self):
        file = File.objects.create(title="Original", initiated_by=self.author, current_holder=self.reviewer)
        url = reverse("emp_editfile", args=[file.pk])
        self.sign_in(self.reviewer)
        self.client.post(url, {"title": "", "priority": "INVALID"})
        file.refresh_from_db()
        self.assertEqual(file.title, "Original")
        self.client.post(url, {"title": "  Corrected  ", "priority": "HIGH", "subject": ""})
        self.sign_in(self.colleague)
        self.client.post(url, {"title": "Unrelated change", "priority": "LOW"})
        file.refresh_from_db()
        self.assertEqual((file.title, file.priority, file.current_holder), ("Corrected", "HIGH", self.reviewer))
