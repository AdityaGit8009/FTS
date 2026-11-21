from django import forms

from .models import File


class FileDetailsForm(forms.ModelForm):
    class Meta:
        model = File
        fields = ["title", "subject", "priority", "attachment"]
        labels = {"subject": "Subject or description"}
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "subject": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "priority": forms.Select(attrs={"class": "form-select"}),
            "attachment": forms.FileInput(attrs={"class": "form-control"}),
        }
