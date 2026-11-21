from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect

from .models import Employee, LoginInfo


def session_employee(request):
    username = request.session.get("eid")
    if not username:
        return None
    matches = Employee.objects.select_related("department", "log").filter(log__username=username, log__usertype="employee")
    if "account_id" in request.session:
        matches = matches.filter(log_id=request.session["account_id"])
    employee = matches.first()
    if employee and "account_id" not in request.session:
        request.session["account_id"] = employee.log_id
    return employee


def session_admin(request):
    username = request.session.get("adminid")
    if not username:
        return False
    matches = LoginInfo.objects.filter(username=username, usertype="admin")
    if "account_id" in request.session:
        return matches.filter(pk=request.session["account_id"]).exists()
    account_id = matches.values_list("pk", flat=True).first()
    if account_id is not None:
        request.session["account_id"] = account_id
    return account_id is not None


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
