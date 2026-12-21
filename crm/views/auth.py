import json

from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_not_required
from django.http import HttpResponse
from django.shortcuts import redirect, render, resolve_url
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST

from crm import services
from crm.forms import LoginForm, PasswordForm, ProfileForm, SignupForm, TeamMemberForm
from crm.models import Profile, TeamMember

from .base import done, handle_delete, handle_form, render_page, save_owned


def _next_url(request):
    url = request.POST.get("next") or request.GET.get("next") or ""
    safe = url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()}, require_https=request.is_secure())
    return url if safe else resolve_url("overview")


def _auth_page(request, form, mode):
    context = {"form": form, "mode": mode, "next": _next_url(request)}
    template = "auth/_form.html" if request.htmx else "auth/page.html"
    return render(request, template, context, status=422 if form.is_bound else 200)


def _signed_in(request, user):
    login(request, user)
    url = _next_url(request)
    if request.htmx:  # JS avval galochka animatsiyasini ko'rsatadi, keyin sahifani ochadi
        return HttpResponse(status=204, headers={"HX-Trigger": json.dumps({"auth:success": {"url": url}})})
    return redirect(url)


@login_not_required
@sensitive_post_parameters("password")
@require_http_methods(["GET", "POST"])
def signup(request):
    if request.user.is_authenticated:
        return redirect("overview")
    form = SignupForm(request.POST or None)
    if form.is_valid():
        return _signed_in(request, services.create_account(**form.cleaned_data))
    return _auth_page(request, form, "signup")


@login_not_required
@sensitive_post_parameters("password")
@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect(_next_url(request))
    form = LoginForm(request, data=request.POST or None)
    if form.is_valid():
        return _signed_in(request, form.get_user())
    return _auth_page(request, form, "login")


@require_POST
def logout_view(request):
    logout(request)
    return redirect("login")


@require_http_methods(["GET", "POST"])
def settings_view(request):
    user = request.user
    profile, _ = Profile.objects.get_or_create(user=user)
    initial = {"name": user.get_full_name(), "email": user.email, "quarter_target": profile.quarter_target}
    form = ProfileForm(request.POST or None, user=user, initial=initial)
    if form.is_valid():
        services.update_profile(user, **form.cleaned_data)
        return done(request, "Sozlamalar saqlandi", reverse("settings"))
    context = {
        "form": form,
        "team": TeamMember.objects.for_user(user),
    }
    response = render_page(request, "settings.html", context, "settings")
    response.status_code = 422 if form.is_bound else 200
    return response


@sensitive_post_parameters("old_password", "new_password")
def password_change(request):
    def save(form):
        request.user.set_password(form.cleaned_data["new_password"])
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)

    return handle_form(
        request, PasswordForm(request.POST or None, user=request.user), title="Parolni almashtirish",
        save=save, message="Parol almashtirildi", fallback=reverse("settings"),
    )


def team_edit(request, pk=None):
    member = services.owned(TeamMember, request.user, pk) if pk else None
    return handle_form(
        request, TeamMemberForm(request.POST or None, instance=member, owner=request.user),
        title="Jamoa a’zosini tahrirlash" if member else "Yangi jamoa a’zosi",
        save=save_owned, message="Jamoa a’zosi saqlandi", fallback=reverse("settings"),
        delete_url=reverse("team_delete", args=[pk]) if member else None,
    )


def team_delete(request, pk):
    member = services.owned(TeamMember, request.user, pk)
    return handle_delete(
        request, member, title="Jamoa a’zosini o‘chirish",
        text=f"{member.name} jamoadan o‘chiriladi. Bitimlari saqlanib qoladi, lekin mas’ulsiz bo‘ladi.",
        message="Jamoa a’zosi o‘chirildi", fallback=reverse("settings"),
    )
