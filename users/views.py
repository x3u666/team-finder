from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.paginator import Paginator
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST, require_http_methods, require_safe

from .forms import ProfileEditForm, UserLoginForm, UserRegistrationForm
from .models import User


PARTICIPANT_FILTERS = {
    "owners-of-favorite-projects": "owned_projects__interested_users",
    "owners-of-participating-projects": "owned_projects__participants",
    "interested-in-my-projects": "favorites__owner",
    "participants-of-my-projects": "participated_projects__owner",
}


@sensitive_post_parameters("password")
@require_http_methods(["GET", "POST"])
def register(request):
    form = UserRegistrationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("users:login")
    return render(request, "users/register.html", {"form": form})


@sensitive_post_parameters("password")
@require_http_methods(["GET", "POST"])
def login_view(request):
    next_url = request.POST.get("next", request.GET.get("next", ""))
    if not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        next_url = ""

    form = UserLoginForm(
        request.POST if request.method == "POST" else None,
        request=request,
    )
    if request.method == "POST" and form.is_valid():
        login(request, form.user)
        return HttpResponseRedirect(next_url or reverse("project_list"))
    return render(request, "users/login.html", {"form": form, "next": next_url})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("project_list")


@require_safe
def profile(request, pk):
    users = User.objects.prefetch_related("owned_projects__participants")
    user = get_object_or_404(users, pk=pk)
    return render(request, "users/user-details.html", {"user": user})


@login_required
@require_http_methods(["GET", "POST"])
def edit_profile(request):
    user = request.user
    if request.method == "POST":
        form = ProfileEditForm(request.POST, request.FILES, instance=user)
        if form.is_valid():
            form.save()
            return redirect("users:profile", pk=user.pk)
    else:
        form = ProfileEditForm(instance=user)
    return render(request, "users/edit_profile.html", {"user": user, "form": form})


@sensitive_post_parameters("old_password", "new_password1", "new_password2")
@login_required
@require_http_methods(["GET", "POST"])
def change_password(request):
    form = PasswordChangeForm(
        request.user, request.POST if request.method == "POST" else None
    )
    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        return redirect("users:profile", pk=user.pk)
    return render(request, "users/change_password.html", {"form": form})


@require_safe
def participant_list(request):
    participants = User.objects.order_by("-pk")
    active_filter = ""
    if settings.TASK_VERSION == "1" and request.user.is_authenticated:
        active_filter = request.GET.get("filter", "")
    relation = PARTICIPANT_FILTERS.get(active_filter)
    if relation:
        participants = participants.filter(**{relation: request.user}).distinct()
        if active_filter in ("owners-of-participating-projects", "participants-of-my-projects"):
            participants = participants.exclude(pk=request.user.pk)
    else:
        active_filter = ""

    page_obj = Paginator(participants, 12).get_page(request.GET.get("page"))
    context = {
        "participants": participants,
        "page_obj": page_obj,
        "active_filter": active_filter,
        "query_prefix": urlencode({"filter": active_filter}) + "&" if active_filter else "",
    }
    return render(request, "users/participants.html", context)
