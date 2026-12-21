"""View'lar uchun umumiy yordamchilar: sahifa, modal oyna, saqlash va o'chirish."""

import json

from django.contrib import messages
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import render


def render_page(request, template, context=None, active=""):
    """HTMX bilan ochilsa faqat ichki qism, aks holda to'liq sahifa qaytadi."""
    partial = request.htmx and request.headers.get("HX-Target") == "page"
    base = "partials/page.html" if partial else "base.html"
    return render(request, template, {**(context or {}), "base_template": base, "active": active})


def render_modal(request, template, context, status=200):
    base = "partials/modal.html" if request.htmx else "partials/modal_page.html"
    return render(request, template, {**context, "base_template": base}, status=status)


def done(request, message, fallback):
    """Saqlangach: HTMX'da xabar chiqadi va sahifa yangilanadi; oddiy formada redirect."""
    if request.htmx:
        return HttpResponse(status=204, headers={"HX-Trigger": json.dumps({"crm:saved": {"message": message}})})
    messages.success(request, message)
    return HttpResponseRedirect(fallback)


def handle_form(request, form, *, title, save, message, fallback, submit="Saqlash", delete_url=None):
    if request.method == "POST" and form.is_valid():
        save(form)
        return done(request, message, fallback)
    status = 422 if form.is_bound else 200
    context = {"form": form, "title": title, "submit": submit, "delete_url": delete_url, "cancel_url": fallback}
    return render_modal(request, "modals/form.html", context, status)


def handle_delete(request, instance, *, title, text, message, fallback):
    if request.method == "POST":
        instance.delete()
        return done(request, message, fallback)
    return render_modal(request, "modals/confirm.html", {"title": title, "text": text, "cancel_url": fallback})


def parse_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def save_owned(form):
    form.instance.owner = form.owner
    return form.save()
