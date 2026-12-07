from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
    require_safe,
)

from .forms import ProjectForm
from .models import Project


def projects_for(user):
    projects = Project.objects.select_related("owner").prefetch_related("participants")
    if user.is_authenticated:
        projects = projects.annotate(
            is_favorite=Exists(user.favorites.filter(pk=OuterRef("pk"))),
        )
    return projects


@require_safe
def project_list(request):
    projects = projects_for(request.user).filter(status=Project.Status.OPEN)
    page = Paginator(projects, 12).get_page(request.GET.get("page"))
    return render(
        request, "projects/project_list.html", {"projects": page.object_list, "page_obj": page}
    )


@require_safe
def project_details(request, pk):
    project = get_object_or_404(projects_for(request.user), pk=pk)
    is_participant = request.user.is_authenticated and request.user in project.participants.all()
    return render(
        request,
        "projects/project-details.html",
        {"project": project, "is_participant": is_participant},
    )


@login_required
@require_safe
def favorite_projects(request):
    projects = projects_for(request.user).filter(interested_users=request.user)
    return render(request, "projects/favorite_projects.html", {"projects": projects})


@login_required
@require_http_methods(["GET", "POST"])
def create_project(request):
    form = ProjectForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            project = form.save(commit=False)
            project.owner = request.user
            project.save()
            project.participants.add(request.user)
        messages.success(request, "Проект опубликован.")
        return redirect(project)
    return render(request, "projects/create-project.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def edit_project(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if project.owner_id != request.user.pk:
        raise PermissionDenied
    form = ProjectForm(request.POST if request.method == "POST" else None, instance=project)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Изменения сохранены.")
        return redirect(project)
    return render(request, "projects/create-project.html", {"form": form, "is_edit": True})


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
    if project.participants.filter(pk=request.user.pk).exists():
        project.participants.remove(request.user)
        is_participant = False
    elif project.status == Project.Status.OPEN:
        project.participants.add(request.user)
        is_participant = True
    else:
        return JsonResponse({"status": "error", "message": "Набор в проект закрыт."}, status=409)
    return JsonResponse(
        {
            "status": "ok",
            "participant": is_participant,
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
