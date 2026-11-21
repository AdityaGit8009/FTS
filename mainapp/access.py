from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect

from .models import Employee, LoginInfo


def session_employee(request):
    username = request.session.get("eid")
    if not username:
        return None
    return Employee.objects.select_related("department", "log").filter(
        log__username=username, log__usertype="employee",
    ).first()


def session_admin(request):
    username = request.session.get("adminid")
    return bool(username) and LoginInfo.objects.filter(username=username, usertype="admin").exists()


def employee_required(view):
    @wraps(view)
    def checked(request, *args, **kwargs):
        request.employee = session_employee(request)
        if request.employee is None:
            request.session.pop("eid", None)
            messages.error(request, "Sign in with an employee account to continue.")
            return redirect("userlogin")
        return view(request, *args, **kwargs)
    return checked


def admin_required(view):
    @wraps(view)
    def checked(request, *args, **kwargs):
        if not session_admin(request):
            request.session.pop("adminid", None)
            messages.error(request, "Sign in with an administrator account to continue.")
            return redirect("adminlogin")
        return view(request, *args, **kwargs)
    return checked
