from django.db import transaction
from django.db.models import Q

from django.utils import timezone

from .models import File, FileMovement


@transaction.atomic
def initiate(file, author, recipient, remarks):
    file.initiated_by = author
    file.current_holder = recipient
    # Write the opening event before persisting the optional uploaded document.
    attachment = file.attachment
    file.attachment = None
    file.save()
    FileMovement.objects.create(
        file=file, from_employee=author, to_employee=recipient,
        action="CREATE", remarks=remarks or "File Initiated",
    )
    if attachment:
        file.attachment = attachment
        file.save(update_fields=["attachment"])
    return file


def return_recipient(file, holder):
    arrival = (
        file.movements.filter(to_employee=holder, from_employee__isnull=False)
        .exclude(from_employee=holder).select_related("from_employee")
        .order_by("-moved_at", "-pk").first()
    )
    return arrival.from_employee if arrival else file.initiated_by


@transaction.atomic
def handoff(file, sender, recipient, action, remarks):
    if action not in {"FORWARD", "RETURN"}:
        raise ValueError("Unknown handoff action")
    if sender == recipient or (action == "RETURN" and return_recipient(file, sender) != recipient):
        return False
    updated = File.objects.filter(pk=file.pk, current_holder=sender).exclude(status="CLOSED").update(
        current_holder=recipient, status="IN_PROGRESS",
    )
    if updated:
        FileMovement.objects.create(
            file=file, from_employee=sender, to_employee=recipient, action=action,
            remarks=remarks or {"FORWARD": "Forwarded", "RETURN": "Returned"}[action],
        )
    return bool(updated)


@transaction.atomic
def close(file, initiator, remarks):
    updated = File.objects.filter(pk=file.pk, initiated_by=initiator).exclude(status="CLOSED").update(
        status="CLOSED", closed_at=timezone.now(),
    )
    if updated:
        FileMovement.objects.create(
            file=file, from_employee=initiator, action="CLOSE", remarks=remarks or "Closed",
        )
    return bool(updated)


@transaction.atomic
def save_employee_details(form, employee):
    file = form.instance
    eligible = File.objects.select_for_update().filter(
        Q(current_holder=employee) | Q(initiated_by=employee), pk=file.pk,
    ).first()
    if eligible is None:
        return False
    if form.changed_data:
        file.save(update_fields=form.changed_data)
    return True
