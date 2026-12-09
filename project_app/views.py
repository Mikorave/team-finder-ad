from http import HTTPStatus

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
    require_safe,
)

from team_finder.constants import FIRST_PAGE
from team_finder.pagination import paginate

from .forms import ProjectForm
from .models import Project


def get_projects_for_user(user):
    projects = Project.objects.select_related("owner").prefetch_related("participants")
    if not user.is_authenticated:
        return projects
    return projects.annotate(is_favorite=Exists(user.favorites.filter(pk=OuterRef("pk"))))


@require_safe
def show_project_list(request):
    projects = get_projects_for_user(request.user).filter(status=Project.Status.OPEN)
    page = paginate(projects, request.GET.get("page", FIRST_PAGE))
    return render(
        request, "projects/project_list.html", {"projects": page.object_list, "page_obj": page}
    )


@require_safe
def show_project_details(request, pk):
    project = get_object_or_404(get_projects_for_user(request.user), pk=pk)
    is_participant = request.user.is_authenticated and request.user in project.participants.all()
    return render(
        request,
        "projects/project-details.html",
        {"project": project, "is_participant": is_participant},
    )


@login_required
@require_safe
def show_favorite_projects(request):
    projects = get_projects_for_user(request.user).filter(interested_users=request.user)
    return render(request, "projects/favorite_projects.html", {"projects": projects})


@login_required
@require_http_methods(["GET", "POST"])
def create_project(request):
    form = ProjectForm(request.POST if request.method == "POST" else None)
    if request.method != "POST" or not form.is_valid():
        return render(request, "projects/create-project.html", {"form": form})

    with transaction.atomic():
        project = form.save(commit=False)
        project.owner = request.user
        project.save()
        project.participants.add(request.user)
    messages.success(request, "Проект опубликован.")
    return redirect(project)


@login_required
@require_http_methods(["GET", "POST"])
def edit_project(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if project.owner_id != request.user.pk:
        raise PermissionDenied
    form = ProjectForm(request.POST if request.method == "POST" else None, instance=project)
    if request.method != "POST" or not form.is_valid():
        return render(request, "projects/create-project.html", {"form": form, "is_edit": True})

    form.save()
    messages.success(request, "Изменения сохранены.")
    return redirect(project)


@login_required
@require_POST
@transaction.atomic
def complete_project(request, pk):
    project = get_object_or_404(Project.objects.select_for_update(), pk=pk)
    if project.owner_id != request.user.pk:
        raise PermissionDenied
    if project.status != Project.Status.CLOSED:
        project.status = Project.Status.CLOSED
        project.save(update_fields=["status"])
    return JsonResponse({"status": "ok", "project_status": project.status})


@login_required
@require_POST
@transaction.atomic
def toggle_participate(request, pk):
    project = get_object_or_404(Project.objects.select_for_update(), pk=pk)
    if project.owner_id == request.user.pk:
        raise PermissionDenied

    was_participant = project.participants.filter(pk=request.user.pk).exists()
    if not was_participant and project.status != Project.Status.OPEN:
        return JsonResponse(
            {"status": "error", "message": "Набор в проект закрыт."},
            status=HTTPStatus.CONFLICT,
        )

    if was_participant:
        project.participants.remove(request.user)
    else:
        project.participants.add(request.user)
    return JsonResponse(
        {
            "status": "ok",
            "participant": not was_participant,
            "participants_count": project.participants.count(),
            "project_status": project.status,
        }
    )


@login_required
@require_POST
@transaction.atomic
def toggle_favorite(request, pk):
    project = get_object_or_404(Project.objects.select_for_update(), pk=pk)
    favorites = request.user.favorites
    favorited = not favorites.filter(pk=pk).exists()
    if favorited:
        favorites.add(project)
    else:
        favorites.remove(project)
    return JsonResponse({"status": "ok", "favorited": favorited})
