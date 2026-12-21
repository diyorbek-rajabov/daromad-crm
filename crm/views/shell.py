"""Yuqori panel: umumiy qidiruv, bildirishnomalar va nishonlar."""

from django.shortcuts import render
from django.views.decorators.http import require_GET

from crm import services


@require_GET
def search(request):
    query = request.GET.get("q", "")
    return render(request, "partials/search.html", {"results": services.global_search(request.user, query), "q": query})


@require_GET
def notifications(request):
    return render(request, "partials/notifications.html", services.notifications(request.user))


@require_GET
def badges(request):
    return render(request, "partials/badges.html", {"badges": services.badge_counts(request.user)})
