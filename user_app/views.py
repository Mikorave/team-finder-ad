import json
from http import HTTPStatus

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
    require_safe,
)

from team_finder.constants import FIRST_PAGE
from team_finder.pagination import paginate

from .constants import SKILL_NAME_MAX_LENGTH, SKILL_SUGGESTION_LIMIT
from .forms import AddSkillForm, LoginForm, ProfileForm, RegistrationForm
from .models import Skill, User


@sensitive_post_parameters("password")
@never_cache
@require_http_methods(["GET", "POST"])
def register_user(request):
    if request.user.is_authenticated:
        return redirect("projects:project_list")
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    context = {"form": form}
    if not form.is_valid():
        return render(request, "users/register.html", context)
    try:
        with transaction.atomic():
            form.save()
    except IntegrityError:
        form.add_error("email", "Эта электронная почта уже используется.")
        return render(request, "users/register.html", context)

    messages.success(request, "Аккаунт создан. Войдите с электронной почтой и паролем.")
    return redirect("users:login")


@sensitive_post_parameters("password")
@never_cache
@require_http_methods(["GET", "POST"])
def log_in_user(request):
    if request.user.is_authenticated:
        return redirect("projects:project_list")
    next_url = (
        request.POST.get("next", "") if request.method == "POST" else request.GET.get("next", "")
    )
    if not url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = ""
    form = LoginForm(request, request.POST if request.method == "POST" else None)
    if not form.is_valid():
        return render(request, "users/login.html", {"form": form, "next": next_url})
    login(request, form.user)
    return redirect(next_url or settings.LOGIN_REDIRECT_URL)


@require_POST
def log_out_user(request):
    logout(request)
    return redirect(settings.LOGOUT_REDIRECT_URL)


@login_required
@require_http_methods(["GET", "POST"])
def edit_profile(request):
    form = ProfileForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=request.user,
    )
    is_valid = form.is_valid()
    skill_names = request.user.skills.values_list("name", flat=True)
    if form.is_bound and form.cleaned_data.get("update_skills"):
        skill_names = form["skill_names"].value()
    context = {
        "form": form,
        "skill_names": skill_names,
        "skill_name_max_length": SKILL_NAME_MAX_LENGTH,
    }
    if not is_valid:
        return render(request, "users/edit_profile.html", context)
    try:
        with transaction.atomic():
            user = form.save()
            form.save_skills(user)
    except IntegrityError:
        form.add_error(None, "Электронная почта или телефон уже используются. Проверьте данные.")
        return render(request, "users/edit_profile.html", context)

    messages.success(request, "Профиль сохранён.")
    return redirect(user)


@sensitive_post_parameters("old_password", "new_password1", "new_password2")
@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def change_password(request):
    form = PasswordChangeForm(request.user, request.POST if request.method == "POST" else None)
    if not form.is_valid():
        return render(request, "users/change_password.html", {"form": form})
    user = form.save()
    update_session_auth_hash(request, user)
    messages.success(request, "Пароль изменён.")
    return redirect(user)


@require_safe
def show_participants(request):
    active_skill = request.GET.get("skill", "")
    users = User.objects.filter(is_active=True)
    if active_skill:
        users = (
            users.filter(skills__name=active_skill) if active_skill.isprintable() else users.none()
        )
    page = paginate(users, request.GET.get("page", FIRST_PAGE))
    all_skills = Skill.objects.values_list("name", flat=True)
    return render(
        request,
        "users/participants.html",
        {
            "page_obj": page,
            "participants": page.object_list,
            "all_skills": all_skills,
            "active_skill": active_skill,
        },
    )


@require_safe
def show_user_details(request, pk):
    user = get_object_or_404(
        User.objects.prefetch_related("skills", "owned_projects__participants"),
        pk=pk,
        is_active=True,
    )
    return render(
        request,
        "users/user-details.html",
        {
            "user": user,
            "skill_name_max_length": SKILL_NAME_MAX_LENGTH,
        },
    )


def respond_with_skill_error(message, status):
    return JsonResponse({"error": message}, status=status)


@require_safe
def search_skills(request):
    query = request.GET.get("q", "").strip()
    if not query or len(query) > SKILL_NAME_MAX_LENGTH or not query.isprintable():
        return JsonResponse([], safe=False)

    matches = Skill.objects.filter(name__istartswith=query).values("id", "name")[
        :SKILL_SUGGESTION_LIMIT
    ]
    return JsonResponse(list(matches), safe=False)


def check_skill_access(request, pk):
    if not request.user.is_authenticated:
        return respond_with_skill_error("Войдите, чтобы изменить навыки.", HTTPStatus.UNAUTHORIZED)
    if request.user.pk != pk:
        return respond_with_skill_error(
            "Изменить навыки может только владелец профиля.",
            HTTPStatus.FORBIDDEN,
        )
    return None


@require_POST
@transaction.atomic
def add_skill(request, pk):
    error = check_skill_access(request, pk)
    if error is not None:
        return error

    data = request.POST
    if request.content_type == "application/json":
        try:
            data = json.loads(request.body)
        except ValueError:
            data = None
    if not isinstance(data, dict):
        return respond_with_skill_error(
            "Не удалось прочитать данные навыка.",
            HTTPStatus.BAD_REQUEST,
        )

    form = AddSkillForm(data)
    if not form.is_valid():
        return respond_with_skill_error(
            next(iter(form.errors.values()))[0],
            HTTPStatus.BAD_REQUEST,
        )

    user = get_object_or_404(User.objects.select_for_update(), pk=pk, is_active=True)
    skill_id = form.cleaned_data["skill_id"]
    if skill_id:
        skill = get_object_or_404(Skill, pk=skill_id)
        created = False
    else:
        skill, created = Skill.objects.get_or_create_by_name(form.cleaned_data["name"])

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
    error = check_skill_access(request, pk)
    if error is not None:
        return error

    user = get_object_or_404(User.objects.select_for_update(), pk=pk, is_active=True)
    skill = get_object_or_404(user.skills, pk=skill_id)
    user.skills.remove(skill)
    return JsonResponse({"removed": True})
