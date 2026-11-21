from django.shortcuts import render,redirect
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.db.models import Q, Prefetch
from mainapp import workflow
from mainapp.access import employee_required
from mainapp.forms import FileDetailsForm
from mainapp.models import File, FileMovement
from .forms import AssignmentForm


# Create your views here.
@employee_required
def empdash(request):
    emp = request.employee
    eid = emp.log.username

    # 1. Employee-specific counts
    # Files initiated by the employee
    initiated_files = File.objects.filter(initiated_by=emp)
    total_initiated = initiated_files.count()
    
    # Files currently holding (pending with employee)
    holding_files = File.objects.filter(current_holder=emp, status__in=['OPEN', 'IN_PROGRESS'])
    total_holding = holding_files.count()
    
    # Closed files initiated by employee
    closed_initiated = initiated_files.filter(status='CLOSED').count()
    
    # Open / In-progress files initiated by employee
    open_initiated = initiated_files.filter(status='OPEN').count()
    inprogress_initiated = initiated_files.filter(status='IN_PROGRESS').count()
    
    # 2. File movements involving this employee
    from django.db.models import Q
    movements = FileMovement.objects.filter(
        Q(from_employee=emp) | Q(to_employee=emp)
    ).select_related('file', 'from_employee', 'to_employee').order_by('-moved_at')[:6]
    
    # Recent files initiated
    recent_initiated = initiated_files.order_by('-created_at')[:5]
    
    context = {
        'eid': eid,
        'emp': emp,
        'total_initiated': total_initiated,
        'total_holding': total_holding,
        'closed_initiated': closed_initiated,
        'open_initiated': open_initiated,
        'inprogress_initiated': inprogress_initiated,
        'movements': movements,
        'holding_files': holding_files[:5],  # top 5 pending files
        'recent_initiated': recent_initiated,
    }
    return render(request, "empdash.html", context)

def emplogout(request):
    if 'eid' in request.session:
        request.session.flush()
        messages.success(request, "Logged out Successfully")
    return redirect('userlogin')
    
@employee_required
def viewprofile(request):
    emp = request.employee
    eid = emp.log.username

    context = {
        'eid': eid,
        'emp' :emp, 
    }
    return render(request, "viewprofile.html", context)

@employee_required
def updateprofile(request):
    emp = request.employee
    eid = emp.log.username

    context = {
        'eid': eid,
        'emp' :emp, 
        
    }
    if request.method == "POST":
        name = request.POST.get("name")
        contactno = request.POST.get("contactno")
        picture = request.FILES.get("picture")
        address = request.POST.get("address")
        emp.name=name
        emp.contactno=contactno
        if picture:
            emp.picture=picture
        emp.address=address
        emp.save()
        messages.success(request, "Profile Updated Successfully")
        return redirect('viewprofile')
    return render(request, "updateprofile.html", context)

@employee_required
def initiatefile(request):
    emp = request.employee
    eid = emp.log.username

    data = request.POST if request.method == "POST" else None
    details = FileDetailsForm(data, request.FILES)
    assignment = AssignmentForm(data, employee=emp, allow_self=True)

    if request.method == "POST" and details.is_valid() and assignment.is_valid():
        target_emp = assignment.cleaned_data["emp_id"] or emp
        remarks = request.POST.get("remarks", "").strip()
        file_obj = workflow.initiate(details.save(commit=False), emp, target_emp, remarks)

        messages.success(request, f"File {file_obj.file_no} initiated successfully!")
        return redirect('viewfiles')
        
    context = {
        'eid': eid,
        'emp': emp,
        'assignment': assignment,
        'form': details,
    }
    return render(request, "initiatefile.html", context)

@employee_required
def viewfiles(request):
    emp = request.employee
    eid = emp.log.username

    movements = FileMovement.objects.select_related(
        "from_employee__department", "to_employee__department",
    ).order_by("moved_at", "pk")
    handled_files = list(
        File.objects.visible_to(emp)
        .select_related("initiated_by__department", "current_holder__department")
        .prefetch_related(Prefetch("movements", queryset=movements, to_attr="timeline"))
        .order_by("-created_at", "-pk")
    )
    pending_files = [file for file in handled_files if file.current_holder_id == emp.pk and file.status != "CLOSED"]
    received_files = [file for file in pending_files if file.initiated_by_id != emp.pk]
    initiated_files = [file for file in handled_files if file.initiated_by_id == emp.pk]
    for file in received_files:
        file.last_receipt = next(
            (movement for movement in reversed(file.timeline) if movement.to_employee_id == emp.pk), None,
        )

    context = {
        'eid': eid,
        'emp': emp,
        'pending_files': pending_files,
        'received_files': received_files,
        'initiated_files': initiated_files,
        'handled_files': handled_files,
    }
    return render(request, "viewfiles.html", context)

@employee_required
def emp_editfile(request, id):
    emp = request.employee
    eid = emp.log.username
    file_obj = File.objects.filter(pk=id).first()
    if file_obj is None:
        messages.error(request, "File not found")
        return redirect("viewfiles")

    # Check permissions
    if file_obj.current_holder != emp and file_obj.initiated_by != emp:
        messages.error(request, "Unauthorized to edit this file")
        return redirect('viewfiles')
        
    if request.method == "POST":
        file_obj.title = request.POST.get('title')
        file_obj.subject = request.POST.get('subject')
        file_obj.priority = request.POST.get('priority')
        
        attachment_file = request.FILES.get('attachment')
        if attachment_file:
            file_obj.attachment = attachment_file
            
        file_obj.save()
        messages.success(request, "File updated successfully!")
        return redirect('viewfiles')
        
    context = {
        'eid': eid,
        'emp': emp,
        'file': file_obj,
    }
    return render(request, "emp_editfile.html", context)

@employee_required
@require_POST
def emp_deletefile(request, id):
    emp = request.employee
    file_obj = File.objects.filter(pk=id).first()
    if file_obj is None:
        messages.error(request, "File not found")
        return redirect("viewfiles")

    # Check permissions: only initiator can delete
    if file_obj.initiated_by != emp:
        messages.error(request, "Only the file initiator can delete it")
        return redirect('viewfiles')
        
    file_obj.delete()
    messages.success(request, "File deleted successfully!")
    return redirect('viewfiles')

@employee_required
def forwardfile(request, id):
    emp = request.employee
    eid = emp.log.username
    file_obj = File.objects.filter(pk=id).first()
    if file_obj is None:
        messages.error(request, "File not found")
        return redirect("viewfiles")

    if file_obj.current_holder != emp or file_obj.status == "CLOSED":
        messages.error(request, "You cannot forward this file")
        return redirect('viewfiles')
        
    assignment = AssignmentForm(request.POST if request.method == "POST" else None, employee=emp)
    if request.method == "POST" and assignment.is_valid():
        target_emp = assignment.cleaned_data["emp_id"]
        remarks = request.POST.get("remarks", "")

        if not workflow.handoff(file_obj, emp, target_emp, "FORWARD", remarks.strip()):
            messages.error(request, "The file assignment changed. Refresh your queue.")
            return redirect("viewfiles")

        messages.success(request, f"File {file_obj.file_no} forwarded to {target_emp.name}!")
        return redirect('viewfiles')
        
    context = {
        'eid': eid,
        'emp': emp,
        'file': file_obj,
        'assignment': assignment,
    }
    return render(request, "forwardfile.html", context)

@employee_required
def returnfile(request, id):
    emp = request.employee
    eid = emp.log.username
    file_obj = File.objects.filter(pk=id).first()
    if file_obj is None:
        messages.error(request, "File not found")
        return redirect("viewfiles")

    if file_obj.current_holder != emp or file_obj.status == "CLOSED":
        messages.error(request, "You cannot return this file")
        return redirect('viewfiles')
        
    target_emp = workflow.return_recipient(file_obj, emp)

    if target_emp == emp:
        messages.error(request, "You cannot return a file to yourself.")
        return redirect('viewfiles')
        
    if request.method == "POST":
        remarks = request.POST.get('remarks', '')
        
        if not workflow.handoff(file_obj, emp, target_emp, "RETURN", remarks.strip()):
            messages.error(request, "The file assignment changed. Refresh your queue.")
            return redirect("viewfiles")

        messages.success(request, f"File {file_obj.file_no} returned to {target_emp.name}!")
        return redirect('viewfiles')
        
    context = {
        'eid': eid,
        'emp': emp,
        'file': file_obj,
        'target_emp': target_emp,
    }
    return render(request, "returnfile.html", context)

@employee_required
def closefile(request, id):
    emp = request.employee
    eid = emp.log.username
    file_obj = File.objects.filter(pk=id).first()
    if file_obj is None:
        messages.error(request, "File not found")
        return redirect("viewfiles")

    # Check permission: Only the initiator of the file can close it
    if file_obj.initiated_by != emp:
        messages.error(request, "Only the file initiator can close it")
        return redirect('viewfiles')
        
    if file_obj.status == "CLOSED":
        messages.error(request, "This file is already closed")
        return redirect('viewfiles')
        
    if request.method == "POST":
        remarks = request.POST.get('remarks', '')
        
        if not workflow.close(file_obj, emp, remarks.strip()):
            messages.error(request, "The file is already closed or unavailable.")
            return redirect("viewfiles")

        messages.success(request, f"File {file_obj.file_no} closed successfully!")
        return redirect('viewfiles')
        
    context = {
        'eid': eid,
        'emp': emp,
        'file': file_obj,
    }
    return render(request, "closefile.html", context)

@employee_required
def emp_changepass(request):
    emp = request.employee
    eid = emp.log.username

    if request.method == "POST":
        old_pass = request.POST.get('old_pass')
        new_pass = request.POST.get('new_pass')
        confirm_pass = request.POST.get('confirm_pass')
        
        log_info = emp.log
        if log_info.password != old_pass:
            messages.error(request, "Old password does not match")
            return redirect('emp_changepass')
            
        if new_pass != confirm_pass:
            messages.error(request, "New password and confirm password do not match")
            return redirect('emp_changepass')
            
        log_info.password = new_pass
        log_info.save()
        messages.success(request, "Password changed successfully")
        return redirect('empdash')
        
    context = {
        'eid': eid,
        'emp': emp,
    }
    return render(request, "emp_changepass.html", context)

