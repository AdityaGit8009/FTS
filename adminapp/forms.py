from django import forms

from mainapp.forms import FileDetailsForm
from mainapp.models import Employee


class HolderField(forms.ModelChoiceField):
    def label_from_instance(self, employee):
        return f"{employee.name} ({employee.designation}, {employee.department.dept_name})"


class AdminFileForm(FileDetailsForm):
    current_holder = HolderField(
        queryset=Employee.objects.select_related("department").order_by("department__dept_name", "name", "pk"),
        widget=forms.Select(attrs={"class": "form-select"}), label="Current holder",
    )

    class Meta(FileDetailsForm.Meta):
        fields = [*FileDetailsForm.Meta.fields, "status", "current_holder"]
        widgets = {**FileDetailsForm.Meta.widgets, "status": forms.Select(attrs={"class": "form-select"})}
