from django.urls import reverse


class HtmxMiddleware:
    """request.htmx bayrog'ini qo'yadi va shaxsiy sahifalarni keshlamaydi."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        headers = request.headers
        request.htmx = (
            headers.get("HX-Request") == "true" and headers.get("HX-History-Restore-Request") != "true"
        )
        response = self.get_response(request)
        response.headers.setdefault("Cache-Control", "private, no-store")
        # Sessiya tugagan bo'lsa, HTMX login sahifasini karta ichiga qo'ymasin.
        if request.htmx and response.status_code == 302 and not request.user.is_authenticated:
            del response.headers["Location"]
            response.status_code = 204
            response.headers["HX-Redirect"] = reverse("login")
        return response
