from datetime import date

from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from crm import services
from crm.forms import TaskForm
from crm.models import Task

from .base import done, handle_delete, handle_form, render_page, save_owned


def _selected_day(request):
    try:
        day = date.fromisoformat(request.GET.get("day", ""))
    except ValueError:
        return None
    return day if 2000 <= day.year <= 2100 else None


@require_GET
def overview(request):
    user = request.user
    context = {
        "progress": services.today_progress(user),
        "quarter": services.quarter_summary(user),
        "pipeline": services.pipeline_by_stage(user),
        "hot_leads": services.hot_leads(user),
        "agenda": services.agenda(user, _selected_day(request)),
        "ranking": services.team_ranking(user),
        "follow_ups": services.follow_ups(user),
        "today": timezone.localdate(),
    }
    return render_page(request, "overview.html", context, "overview")


@require_GET
def agenda(request):
    return render(request, "partials/agenda.html", {"agenda": services.agenda(request.user, _selected_day(request))})


def task_edit(request, pk=None):
    task = services.owned(Task, request.user, pk) if pk else None
    kind = request.GET.get("kind")
    initial = {"kind": kind} if kind in Task.Kind.values else {}
    return handle_form(
        request, TaskForm(request.POST or None, instance=task, owner=request.user, initial=initial),
        title="Vazifani tahrirlash" if task else "Yangi vazifa",
        save=save_owned, message="Vazifa saqlandi", fallback=reverse("overview"),
        delete_url=reverse("task_delete", args=[pk]) if task else None,
    )


def task_delete(request, pk):
    task = services.owned(Task, request.user, pk)
    return handle_delete(
        request, task, title="Vazifani o‘chirish", text=f"“{task.title}” butunlay o‘chiriladi.",
        message="Vazifa o‘chirildi", fallback=reverse("overview"),
    )


@require_POST
def task_toggle(request, pk):
    task = services.owned(Task, request.user, pk)
    services.set_task_done(task, not task.is_done)
    return done(request, "Vazifa bajarildi" if task.is_done else "Vazifa qayta ochildi", reverse("overview"))
