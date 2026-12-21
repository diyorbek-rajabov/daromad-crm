from . import services

NAVIGATION = [
    ("overview", "home", "Bosh sahifa"),
    ("deals", "deals", "Bitimlar"),
    ("contacts", "contacts", "Kontaktlar"),
    ("files", "files", "Fayllar"),
    ("calls", "calls", "Qo‘ng‘iroqlar"),
    ("messages", "messages", "Xabarlar"),
]


def shell(request):
    user = getattr(request, "user", None)
    # Yon panel faqat to'liq sahifada chiziladi; HTMX bo'laklarida ortiqcha so'rov qilinmaydi.
    if not user or not user.is_authenticated or getattr(request, "htmx", False):
        return {}
    if request.path.startswith("/admin/"):
        return {}
    return {"navigation": NAVIGATION, "badges": services.badge_counts(user)}
