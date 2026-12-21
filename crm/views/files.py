import json

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from crm import services
from crm.forms import FolderForm
from crm.models import File, Folder

from .base import done, handle_delete, handle_form, parse_int, render_page, save_owned


@require_GET
def file_list(request):
    user = request.user
    folder_id = parse_int(request.GET.get("folder"))
    folder = services.owned(Folder, user, folder_id) if folder_id else None
    query = request.GET.get("q", "").strip()
    context = {
        "page": Paginator(services.file_list(user, folder, query), 10).get_page(request.GET.get("page")),
        "folder": folder, "q": query,
    }
    if request.htmx and request.headers.get("HX-Target") == "file-results":
        return render(request, "files/_results.html", context)
    context |= {"storage": services.storage_summary(user), "folders": services.folder_list(user)}
    return render_page(request, "files/list.html", context, "files")


@require_POST
def file_upload(request):
    folder_id = parse_int(request.POST.get("folder"))
    folder = services.owned(Folder, request.user, folder_id) if folder_id else None
    errors, saved = [], 0
    for upload in request.FILES.getlist("upload"):
        try:
            services.store_file(request.user, upload, folder)
            saved += 1
        except ValidationError as error:
            errors.append(f"{upload.name}: {' '.join(error.messages)}")
    if not saved and not errors:
        errors.append("Fayl tanlanmagan.")
    if not errors:
        return done(request, f"{saved} ta fayl yuklandi", reverse("files"))
    return _upload_failed(request, saved, " ".join(errors))


def _upload_failed(request, saved, text):
    if not request.htmx:
        messages.error(request, text)
        return redirect("files")
    events = {"crm:error": {"message": text}}
    if saved:  # bir qismi yuklangan bo'lsa ham sahifa yangilansin
        events["crm:saved"] = {"message": f"{saved} ta fayl yuklandi"}
    return HttpResponse(status=422, headers={"HX-Trigger": json.dumps(events)})


@require_GET
def file_download(request, pk):
    item = services.owned(File, request.user, pk)
    try:
        handle = item.upload.open("rb")
    except FileNotFoundError as error:
        raise Http404("Fayl diskda topilmadi") from error
    # Har doim yuklab olinadi: yuklangan mazmun brauzerda sahifa sifatida ochilmaydi.
    return FileResponse(handle, as_attachment=True, filename=item.name)


def file_delete(request, pk):
    item = services.owned(File, request.user, pk)
    return handle_delete(
        request, item, title="Faylni o‘chirish", text=f"“{item.name}” diskdan ham butunlay o‘chiriladi.",
        message="Fayl o‘chirildi", fallback=reverse("files"),
    )


def folder_edit(request, pk=None):
    folder = services.owned(Folder, request.user, pk) if pk else None
    return handle_form(
        request, FolderForm(request.POST or None, instance=folder, owner=request.user),
        title="Papkani tahrirlash" if folder else "Yangi papka",
        save=save_owned, message="Papka saqlandi", fallback=reverse("files"),
        delete_url=reverse("folder_delete", args=[pk]) if folder else None,
    )


def folder_delete(request, pk):
    folder = services.owned(Folder, request.user, pk)
    return handle_delete(
        request, folder, title="Papkani o‘chirish",
        text=f"“{folder.name}” o‘chiriladi. Ichidagi fayllar saqlanib qoladi, papkasiz bo‘ladi.",
        message="Papka o‘chirildi", fallback=reverse("files"),
    )
