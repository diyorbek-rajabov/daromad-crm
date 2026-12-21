from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from crm import services
from crm.forms import ConversationForm
from crm.models import Contact, Conversation

from .base import parse_int, render_modal, render_page


def _open(request, conversation):
    """Suhbatni ochadi: ichki navigatsiya HTMX orqali, oddiy formada redirect."""
    url = reverse("conversation", args=[conversation.pk])
    if request.htmx:
        return HttpResponse(status=204, headers={"HX-Trigger": f'{{"crm:open": {{"url": "{url}"}}}}'})
    return redirect(url)


@require_GET
def conversation_view(request, pk=None):
    user = request.user
    conversation = services.owned(Conversation, user, pk) if pk else None
    query = request.GET.get("q", "").strip()
    context = {"conversation": conversation, "q": query}
    if conversation:
        history = services.read_messages(conversation)
        context |= {
            "history": history,
            "last_id": history[-1].pk if history else 0,
            "details": services.contact_details(user, conversation.contact),
        }
    context["conversations"] = services.conversation_list(user, query)
    # Keng ekranda bo'sh panel birinchi suhbatni o'zi ochadi. Telefonda panel yashirin,
    # shu sababli foydalanuvchi ko'rmagan xabar "o'qilgan" bo'lib qolmaydi.
    context["first"] = context["conversations"].first() if not conversation and not query else None
    return render_page(request, "messaging/page.html", context, "messages")


@require_GET
def conversation_items(request):
    """Suhbatlar ro'yxati: qidiruv va polling uchun."""
    context = {
        "conversations": services.conversation_list(request.user, request.GET.get("q", "").strip()),
        "current_id": parse_int(request.GET.get("current")),
    }
    return render(request, "messaging/_conversations.html", context)


def _new_messages(request, conversation, params):
    after = parse_int(params.get("after")) or 0
    fresh = services.read_messages(conversation, after)
    context = {"conversation": conversation, "history": fresh, "last_id": fresh[-1].pk if fresh else after}
    return render(request, "messaging/_new_messages.html", context)


@require_GET
def message_poll(request, pk):
    return _new_messages(request, services.owned(Conversation, request.user, pk), request.GET)


@require_POST
def message_send(request, pk):
    conversation = services.owned(Conversation, request.user, pk)
    try:
        services.send_message(conversation, request.POST.get("body", ""))
    except ValidationError as error:
        return HttpResponse(" ".join(error.messages), status=400, content_type="text/plain; charset=utf-8")
    if not request.htmx:
        return redirect("conversation", pk=pk)
    return _new_messages(request, conversation, request.POST)


def conversation_new(request):
    form = ConversationForm(request.POST or None, owner=request.user)
    if form.is_valid():
        return _open(request, services.start_conversation(request.user, form.cleaned_data["contact"]))
    context = {"form": form, "title": "Yangi suhbat", "submit": "Suhbatni ochish", "cancel_url": reverse("messages")}
    return render_modal(request, "modals/form.html", context, 422 if form.is_bound else 200)


@require_POST
def contact_message(request, pk):
    return _open(request, services.start_conversation(request.user, services.owned(Contact, request.user, pk)))
