from django.core.paginator import Paginator
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET

from crm import services
from crm.forms import ContactForm
from crm.models import Company, Contact

from .base import handle_delete, handle_form, parse_int, render_page

PAGE_SIZE = 10


@require_GET
def contact_list(request):
    filters = {
        "query": request.GET.get("q", "").strip(),
        "status": request.GET.get("status", ""),
        "temperature": request.GET.get("temperature", ""),
        "company_id": parse_int(request.GET.get("company")),
    }
    page = Paginator(services.contact_list(request.user, **filters), PAGE_SIZE).get_page(request.GET.get("page"))
    context = {
        "page": page, "filters": filters, "has_filters": any(filters.values()),
        "statuses": Contact.Status.choices, "temperatures": Contact.Temperature.choices,
        "companies": Company.objects.for_user(request.user),
    }
    if request.htmx and request.headers.get("HX-Target") == "contact-results":
        return render(request, "contacts/_results.html", context)
    return render_page(request, "contacts/list.html", context, "contacts")


def contact_edit(request, pk=None):
    contact = services.owned(Contact, request.user, pk) if pk else None
    form = ContactForm(request.POST or None, instance=contact, owner=request.user)
    return handle_form(
        request, form, title="Kontaktni tahrirlash" if contact else "Yangi kontakt",
        save=lambda form: services.save_contact(
            request.user, form.save(commit=False), form.cleaned_data["company_name"]
        ),
        message="Kontakt saqlandi", fallback=reverse("contacts"),
        delete_url=reverse("contact_delete", args=[pk]) if contact else None,
    )


def contact_delete(request, pk):
    contact = services.owned(Contact, request.user, pk)
    return handle_delete(
        request, contact, title="Kontaktni o‘chirish",
        text=f"{contact.full_name} va uning qo‘ng‘iroqlari hamda suhbati o‘chiriladi. Bitimlari saqlanib qoladi.",
        message="Kontakt o‘chirildi", fallback=reverse("contacts"),
    )
