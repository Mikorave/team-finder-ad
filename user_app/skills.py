from django import forms
from django.db.models import Value
from django.db.models.functions import Lower

from .models import Skill


SKILL_NAME_LENGTH = Skill._meta.get_field("name").max_length


class SkillNameField(forms.CharField):
    def __init__(self, **kwargs):
        super().__init__(max_length=SKILL_NAME_LENGTH, **kwargs)

    def clean(self, value):
        name = super().clean(value)
        if name and not name.isprintable():
            raise forms.ValidationError("Введите название навыка без управляющих символов.")
        return name


def find_or_create_skill(name):
    return Skill.objects.alias(name_key=Lower("name")).get_or_create(
        name_key__exact=Lower(Value(name)),
        defaults={"name": name},
    )
