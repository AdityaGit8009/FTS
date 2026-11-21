from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import File, FileMovement
from .testing import TrackerFixtures


class AttachmentAccessTests(TrackerFixtures, TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        media = override_settings(MEDIA_ROOT=Path(directory.name))
        media.enable()
        self.addCleanup(media.disable)
        self.file = File.objects.create(
            title="Invoice", initiated_by=self.author, current_holder=self.reviewer,
            attachment=SimpleUploadedFile("invoice.pdf", b"demo content"),
        )
        self.urls = [
            reverse("file_attachment", args=[self.file.pk]),
            reverse("legacy_attachment", args=["invoice.pdf"]),
        ]

    def assert_download(self):
        for url in self.urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(b"".join(response.streaming_content), b"demo content")
            self.assertIn("attachment;", response.headers["Content-Disposition"])
            self.assertIn("no-store", response.headers["Cache-Control"])
            response.close()

    def test_anonymous_and_unrelated_employees_do_not_receive_attachments(self):
        for url in self.urls:
            self.assertEqual(self.client.get(url).status_code, 404)
        self.sign_in(self.colleague)
        for url in self.urls:
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_author_holder_previous_handler_and_admin_can_download(self):
        for employee in (self.author, self.reviewer):
            self.sign_in(employee)
            self.assert_download()
        FileMovement.objects.create(file=self.file, from_employee=self.colleague, to_employee=self.reviewer, action="FORWARD")
        self.sign_in(self.colleague)
        self.assert_download()
        self.sign_in()
        self.assert_download()

    def test_missing_document_returns_a_normal_not_found_response(self):
        self.sign_in(self.author)
        self.file.attachment.storage.delete(self.file.attachment.name)
        self.assertEqual(self.client.get(self.urls[0]).status_code, 404)
