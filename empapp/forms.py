from django import forms

from mainapp.models import Employee


class AssignmentForm(forms.Form):
    emp_id = forms.ModelChoiceField(queryset=Employee.objects.none(), label="Assignee")

    def __init__(self, *args, employee, allow_self=False, **kwargs):
        super().__init__(*args, **kwargs)
        employees = Employee.objects.select_related("department").order_by("department__dept_name", "name", "pk")
        self.recipients = employees.exclude(pk=employee.pk)
        self.fields["emp_id"].queryset = employees if allow_self else self.recipients
        self.fields["emp_id"].required = not allow_self
