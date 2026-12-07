from django import forms

from user_app.validators import validate_github_url

from .models import Project


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ("name", "description", "github_url", "status")
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}

    def clean_github_url(self):
        url = self.cleaned_data["github_url"]
        if url:
            validate_github_url(url)
        return url
