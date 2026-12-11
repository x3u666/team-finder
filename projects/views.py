from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Value
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from .forms import ProjectForm
from .models import Project


def render_project_catalog(request, projects, template_name):
    projects = (
        projects.select_related("owner")
        .annotate(_participant_count=Count("participants"))
        .order_by("-created_at", "-pk")
    )
    page_obj = Paginator(projects, 12).get_page(request.GET.get("page"))
    return render(
        request,
        template_name,
        {"projects": page_obj.object_list, "page_obj": page_obj, "query_prefix": ""},
    )


def annotate_favorites(projects, user):
    if settings.TASK_VERSION == "1" and user.is_authenticated:
        favorites = user.favorites.filter(pk=OuterRef("pk"))
        return projects.annotate(is_favorited=Exists(favorites))
    return projects


@require_safe
@ensure_csrf_cookie
def project_list(request):
    projects = annotate_favorites(Project.objects.all(), request.user)
    return render_project_catalog(request, projects, "projects/project_list.html")


@require_safe
@login_required
@ensure_csrf_cookie
def project_favorites(request):
    if settings.TASK_VERSION != "1":
        raise Http404
    projects = request.user.favorites.annotate(is_favorited=Value(True))
    return render_project_catalog(request, projects, "projects/favorite_projects.html")


@require_safe
@ensure_csrf_cookie
def project_detail(request, pk):
    projects = annotate_favorites(
        Project.objects.select_related("owner").prefetch_related("participants"), request.user
    )
    project = get_object_or_404(projects, pk=pk)
    user = request.user
    is_participant = user.is_authenticated and user in project.participants.all()
    can_manage_project = user.pk == project.owner_id
    can_participate = (
        user.is_authenticated
        and not can_manage_project
        and (project.status == Project.Status.OPEN or is_participant)
    )
    context = {
        "project": project,
        "is_participant": is_participant,
        "can_manage_project": can_manage_project,
        "can_participate": can_participate,
    }
    return render(request, "projects/project-details.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def project_create(request):
    form = ProjectForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            project = form.save(commit=False)
            project.owner = request.user
            project.save()
            project.participants.add(request.user)
        return redirect("project_detail", pk=project.pk)
    return render(request, "projects/create-project.html", {"form": form, "is_edit": False})


@login_required
@require_http_methods(["GET", "POST"])
def project_edit(request, pk):
    if request.method == "POST":
        with transaction.atomic():
            project = get_object_or_404(Project.objects.select_for_update(), pk=pk)
            if project.owner_id != request.user.pk:
                raise PermissionDenied
            form = ProjectForm(request.POST, instance=project)
            if form.is_valid():
                form.save()
                return redirect("project_detail", pk=pk)
    else:
        project = get_object_or_404(Project, pk=pk)
        if project.owner_id != request.user.pk:
            raise PermissionDenied
        form = ProjectForm(instance=project)
    return render(request, "projects/create-project.html", {"form": form, "is_edit": True})


@require_POST
@transaction.atomic
def project_complete(request, pk):
    if not request.user.is_authenticated:
        return JsonResponse({"status": "error", "message": "Войдите в аккаунт."}, status=403)
    project = get_object_or_404(Project.objects.select_for_update(), pk=pk)
    if project.owner_id != request.user.pk:
        return JsonResponse({"status": "error", "message": "Действие доступно автору."}, status=403)
    if project.status != Project.Status.OPEN:
        return JsonResponse({"status": "error", "message": "Проект уже завершён."}, status=409)
    project.status = Project.Status.CLOSED
    project.save(update_fields=["status"])
    return JsonResponse({"status": "ok", "project_status": project.status})


@require_POST
@transaction.atomic
def project_toggle_participate(request, pk):
    if not request.user.is_authenticated:
        return JsonResponse({"status": "error", "message": "Войдите в аккаунт."}, status=403)
    project = get_object_or_404(Project.objects.select_for_update(), pk=pk)
    if project.owner_id == request.user.pk:
        return JsonResponse(
            {"status": "error", "message": "Автор всегда участвует в проекте."}, status=403
        )
    was_participant = project.participants.filter(pk=request.user.pk).exists()
    if not was_participant and project.status != Project.Status.OPEN:
        return JsonResponse(
            {"status": "error", "message": "Набор участников завершён."}, status=409
        )

    if was_participant:
        project.participants.remove(request.user)
    else:
        project.participants.add(request.user)
    return JsonResponse({
        "status": "ok",
        "participant": not was_participant,
        "participant_count": project.participants.count(),
        "project_status": project.status,
    })


@require_POST
@transaction.atomic
def project_toggle_favorite(request, pk):
    if settings.TASK_VERSION != "1":
        raise Http404
    if not request.user.is_authenticated:
        login_url = reverse("users:login", query={"next": reverse("project_detail", args=[pk])})
        return JsonResponse({"status": "error", "login_url": login_url}, status=403)

    project = get_object_or_404(Project.objects.select_for_update(), pk=pk)
    favorites = request.user.favorites
    was_favorite = favorites.filter(pk=pk).exists()
    if was_favorite:
        favorites.remove(project)
    else:
        favorites.add(project)
    return JsonResponse({"status": "ok", "favorited": not was_favorite})
