from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from crm import services
from crm.forms import DealForm
from crm.models import Contact, Deal, Stage, TeamMember

from .base import handle_delete, handle_form, parse_int, render_page


def _board(request, params):
    query, assignee = params.get("q", "").strip(), parse_int(params.get("assignee"))
    return {"columns": services.deal_board(request.user, query, assignee), "q": query, "assignee": assignee}


@require_GET
def deal_list(request):
    context = _board(request, request.GET)
    if request.htmx and request.headers.get("HX-Target") == "board":
        return render(request, "deals/_board.html", context)
    context["team"] = TeamMember.objects.for_user(request.user)
    return render_page(request, "deals/list.html", context, "deals")


@require_POST
def deal_move(request, pk):
    services.move_deal(request.user, pk, parse_int(request.POST.get("stage")), parse_int(request.POST.get("before")))
    return render(request, "deals/_board.html", _board(request, request.POST))


def deal_edit(request, pk=None):
    deal = services.owned(Deal, request.user, pk) if pk else None
    initial = {}
    if stage := parse_int(request.GET.get("stage")):
        initial["stage"] = services.owned(Stage, request.user, stage)
    if contact := parse_int(request.GET.get("contact")):
        initial["contact"] = services.owned(Contact, request.user, contact)
    form = DealForm(request.POST or None, instance=deal, owner=request.user, initial=initial)
    return handle_form(
        request, form, title="Bitimni tahrirlash" if deal else "Yangi bitim",
        save=lambda form: services.save_deal(request.user, form.save(commit=False)),
        message="Bitim saqlandi", fallback=reverse("deals"),
        delete_url=reverse("deal_delete", args=[pk]) if deal else None,
    )


def deal_delete(request, pk):
    deal = services.owned(Deal, request.user, pk)
    return handle_delete(
        request, deal, title="Bitimni o‘chirish", text=f"“{deal.title}” butunlay o‘chiriladi.",
        message="Bitim o‘chirildi", fallback=reverse("deals"),
    )
