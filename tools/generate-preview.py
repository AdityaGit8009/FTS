"""Export fixture-only FTS timelines using the application's workflow."""
import json
import os
import secrets
import sys
from pathlib import Path

import django
from django.core.management import call_command

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "ftsproject.settings"
os.environ["FTS_SQLITE_PATH"] = ":memory:"
os.environ["FTS_SECRET_KEY"] = secrets.token_urlsafe(32)

django.setup()

from django.conf import settings
from mainapp import workflow
from mainapp.models import Department, Employee, File, LoginInfo

if settings.DATABASES["default"]["NAME"] != ":memory:":
    raise RuntimeError("Expected an isolated in-memory SQLite fixture database.")
call_command("migrate", verbosity=0, interactive=False)

department = Department.objects.create(dept_name="Demo Services")


def desk(label, index):
    email = f"desk-{index}@example.test"
    account = LoginInfo.objects.create(
        usertype="employee", username=email, password=secrets.token_urlsafe(32)
    )
    return Employee.objects.create(
        log=account, empid=f"DEMO-{index}", name=label, contactno="0000000000",
        email=email, designation=label, department=department, address="Synthetic fixture",
    )


intake = desk("Intake desk", 1)
records = desk("Records review", 2)
archive = desk("Archive desk", 3)

open_file = workflow.initiate(
    File(file_no="DEMO-001", title="Procurement checklist", priority="MEDIUM"),
    intake, intake, "Checklist added to the intake queue."
)
forwarded = workflow.initiate(
    File(file_no="DEMO-002", title="Handbook update", priority="HIGH"),
    intake, intake, "Draft handbook entered for review."
)
if not workflow.handoff(forwarded, intake, records, "FORWARD", "Send to records for review."):
    raise RuntimeError("Expected handbook handoff to succeed.")

closed = workflow.initiate(
    File(file_no="DEMO-003", title="Training room schedule", priority="LOW"),
    intake, records, "Schedule sent for a records check."
)
if not workflow.handoff(closed, records, archive, "FORWARD", "Confirm the retention period."):
    raise RuntimeError("Expected archive handoff to succeed.")
recipient = workflow.return_recipient(closed, archive)
if not workflow.handoff(closed, archive, recipient, "RETURN", "Return to records with retention details."):
    raise RuntimeError("Expected archive return to succeed.")
if workflow.close(closed, archive, "Archive is not the originator."):
    raise RuntimeError("A staff desk other than the originator closed a record.")
if not workflow.close(closed, intake, "Intake completed the review."):
    raise RuntimeError("Expected the file originator to close the record.")

cases = []
for file in (open_file, forwarded, closed):
    file.refresh_from_db()
    movement = file.movements.select_related("from_employee", "to_employee").order_by("pk")
    cases.append({
        "name": file.title,
        "summary": f"{file.file_no} · Current assignment: {file.current_holder.name}",
        "metrics": [
            ["Status", file.get_status_display()],
            ["Priority", file.get_priority_display()],
            ["Recorded events", movement.count()],
        ],
        "columns": ["Action", "From", "To", "Note"],
        "rows": [
            [event.get_action_display(), event.from_employee.name,
             event.to_employee.name if event.to_employee else "—", event.remarks]
            for event in movement
        ],
    })

(ROOT / "preview" / "report.json").write_text(
    json.dumps({"cases": cases}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
