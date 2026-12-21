from django.core.paginator import Paginator
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET

from crm import services
from crm.forms import CallForm
from crm.models import Call, Contact

from .base import handle_delete, handle_form, parse_int, render_page, save_owned

LOG_FILTERS = [("", "Hammasi"), ("in", "Kiruvchi"), ("out", "Chiquvchi"), ("missed", "Javobsiz")]


@require_GET
def call_list(request):
    kind = request.GET.get("kind", "")
    context = {
        "page": Paginator(services.call_log(request.user, kind), 8).get_page(request.GET.get("page")),
        "kind": kind, "log_filters": LOG_FILTERS,
    }
    if request.htmx and request.headers.get("HX-Target") == "call-log":
        return render(request, "calls/_log.html", context)
    context |= {"upcoming": services.upcoming_calls(request.user), "minutes": services.call_minutes(request.user)}
    return render_page(request, "calls/list.html", context, "calls")


def call_edit(request, pk=None):
    call = services.owned(Call, request.user, pk) if pk else None
    initial = {}
    if status := request.GET.get("status"):
        if status in Call.Status.values:
            initial["status"] = status
    if contact := parse_int(request.GET.get("contact")):
        initial["contact"] = services.owned(Contact, request.user, contact)
    form = CallForm(request.POST or None, instance=call, owner=request.user, initial=initial)
    return handle_form(
        request, form, title="Qo‘ng‘iroqni tahrirlash" if call else "Yangi qo‘ng‘iroq",
        save=save_owned, message="Qo‘ng‘iroq saqlandi", fallback=reverse("calls"),
        delete_url=reverse("call_delete", args=[pk]) if call else None,
    )


def call_delete(request, pk):
    call = services.owned(Call, request.user, pk)
    return handle_delete(
        request, call, title="Qo‘ng‘iroqni o‘chirish", text=f"{call.contact} bilan qo‘ng‘iroq yozuvi o‘chiriladi.",
        message="Qo‘ng‘iroq o‘chirildi", fallback=reverse("calls"),
    )
