import json

from django import forms
from django.db import transaction
from django.db.models.functions import Lower
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST, require_safe

from .models import Skill, User
from .skills import SKILL_NAME_LENGTH, SkillNameField, find_or_create_skill


class AddSkillForm(forms.Form):
    skill_id = forms.IntegerField(required=False, min_value=1, max_value=2**63 - 1)
    name = SkillNameField(required=False)

    def clean(self):
        data = super().clean()
        if not self.errors and bool(data.get("skill_id")) == bool(data.get("name")):
            raise forms.ValidationError("Выберите навык или введите его название.")
        return data


def skill_error(message, status):
    return JsonResponse({"error": message}, status=status)


@require_safe
def search_skills(request):
    query = request.GET.get("q", "").strip()
    if not query or len(query) > SKILL_NAME_LENGTH or not query.isprintable():
        return JsonResponse([], safe=False)

    matches = (
        Skill.objects.filter(name__istartswith=query)
        .order_by(Lower("name"), "name")
        .values("id", "name")[:10]
    )
    return JsonResponse(list(matches), safe=False)


@require_POST
@transaction.atomic
def add_skill(request, pk):
    if not request.user.is_authenticated:
        return skill_error("Войдите, чтобы изменить навыки.", 401)
    if request.user.pk != pk:
        return skill_error("Изменить навыки может только владелец профиля.", 403)

    data = request.POST
    if request.content_type == "application/json":
        try:
            data = json.loads(request.body)
        except ValueError:
            return skill_error("Не удалось прочитать данные навыка.", 400)
        if not isinstance(data, dict):
            return skill_error("Не удалось прочитать данные навыка.", 400)
        if "name" in data and not isinstance(data["name"], str):
            return skill_error("Название навыка должно быть строкой.", 400)

    form = AddSkillForm(data)
    if not form.is_valid():
        return skill_error(next(iter(form.errors.values()))[0], 400)

    user = get_object_or_404(User.objects.select_for_update(), pk=pk, is_active=True)
    skill_id = form.cleaned_data["skill_id"]
    if skill_id:
        skill = get_object_or_404(Skill, pk=skill_id)
        created = False
    else:
        skill, created = find_or_create_skill(form.cleaned_data["name"])

    _, added = User.skills.through.objects.get_or_create(user=user, skill=skill)
    return JsonResponse(
        {
            "id": skill.pk,
            "skill_id": skill.pk,
            "name": skill.name,
            "created": created,
            "added": added,
        }
    )


@require_POST
@transaction.atomic
def remove_skill(request, pk, skill_id):
    if not request.user.is_authenticated:
        return skill_error("Войдите, чтобы изменить навыки.", 401)
    if request.user.pk != pk:
        return skill_error("Изменить навыки может только владелец профиля.", 403)

    user = get_object_or_404(User.objects.select_for_update(), pk=pk, is_active=True)
    skill = get_object_or_404(user.skills, pk=skill_id)
    user.skills.remove(skill)
    return JsonResponse({"removed": True})
