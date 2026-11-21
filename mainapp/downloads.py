from pathlib import PurePosixPath

from django.http import FileResponse, Http404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from .access import session_admin, session_employee
from .models import File


@require_safe
@never_cache
def attachment(request, id=None, name=None):
    files = File.objects.all()
    if not session_admin(request):
        employee = session_employee(request)
        if employee is None:
            raise Http404
        files = files.visible_to(employee)

    if id is not None:
        file = files.filter(pk=id).first()
    else:
        file = files.filter(attachment=f"attachments/{name}").first()
    if file is None or not file.attachment:
        raise Http404
    try:
        stream = file.attachment.open("rb")
    except FileNotFoundError:
        raise Http404 from None
    return FileResponse(stream, as_attachment=True, filename=PurePosixPath(file.attachment.name).name)
