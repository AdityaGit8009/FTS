from django.db import transaction
from django.utils import timezone

from mainapp.models import File, FileMovement

from .forms import AdminFileForm


@transaction.atomic
def update_file(file_id, data, uploads):
    file = File.objects.select_for_update().filter(pk=file_id).first()
    if file is None:
        return None
    previous_holder_id = file.current_holder_id
    previous_status = file.status
    form = AdminFileForm(data, uploads, instance=file)
    if not form.is_valid():
        return form

    if previous_holder_id != file.current_holder_id:
        FileMovement.objects.create(
            file=file, action="FORWARD", from_employee_id=previous_holder_id,
            to_employee_id=file.current_holder_id, remarks="Reassigned by Administrator",
        )
    if previous_status != "CLOSED" and file.status == "CLOSED":
        file.closed_at = timezone.now()
        FileMovement.objects.create(file=file, action="CLOSE", remarks="Closed by Administrator")
    elif file.status != "CLOSED":
        file.closed_at = None
    file.save()
    return form
