from django.db import transaction

from .models import FileMovement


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
