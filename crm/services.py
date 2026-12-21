"""CRM biznes-mantig'i.

Barcha funksiyalar `user` qabul qiladi va faqat shu foydalanuvchi ma'lumoti bilan ishlaydi.
Ko'rsatkichlar Django ORM so'rovlari bilan hisoblanadi.
"""

from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, DecimalField, F, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce, Concat, TruncDate
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import (
    Call,
    Company,
    Contact,
    Conversation,
    Deal,
    File,
    Folder,
    Message,
    Profile,
    Stage,
    Task,
    TeamMember,
)
from .validators import file_extension, validate_upload

ZERO = Value(Decimal("0"), output_field=DecimalField(max_digits=14, decimal_places=2))
WEEKDAYS = ["Du", "Se", "Cho", "Pa", "Ju", "Sha", "Ya"]

DEFAULT_STAGES = [
    ("Yangi lid", 10, Stage.Kind.OPEN),
    ("Aloqa o‘rnatildi", 25, Stage.Kind.OPEN),
    ("Taklif yuborildi", 50, Stage.Kind.OPEN),
    ("Muzokara", 75, Stage.Kind.OPEN),
    ("Yutildi", 100, Stage.Kind.WON),
    ("Yutqazildi", 0, Stage.Kind.LOST),
]


# --- Umumiy yordamchilar -------------------------------------------------------


def owned(model, user, pk):
    """Foydalanuvchining yozuvi yoki 404 (birovniki mavjudligini ham bildirmaydi)."""
    return get_object_or_404(model.objects.for_user(user), pk=pk)


def percent(part, whole):
    return round(float(part) / float(whole) * 100) if whole else 0


def start_of_day(day):
    return timezone.make_aware(datetime.combine(day, time.min))


def day_range(day):
    return start_of_day(day), start_of_day(day + timedelta(days=1))


def quarter_dates(day):
    """Chorakning birinchi kuni va keyingi chorakning birinchi kuni."""
    first_month = (day.month - 1) // 3 * 3 + 1
    start = date(day.year, first_month, 1)
    end = date(day.year + 1, 1, 1) if first_month == 10 else date(day.year, first_month + 3, 1)
    return start, end


def search_filter(query, *fields):
    """Oddiy apostrof (') bilan yozilsa ham o‘/g‘ harfli yozuvlar topiladi."""
    condition = Q()
    for variant in {query, query.replace("'", "‘"), query.replace("'", "’")}:
        for field in fields:
            condition |= Q(**{f"{field}__icontains": variant})
    return condition


# --- Hisob va ish maydoni ------------------------------------------------------


@transaction.atomic
def ensure_workspace(user):
    Profile.objects.get_or_create(user=user)
    if not Stage.objects.for_user(user).exists():
        Stage.objects.bulk_create(
            Stage(owner=user, name=name, probability=probability, kind=kind, order=index)
            for index, (name, probability, kind) in enumerate(DEFAULT_STAGES)
        )
        TeamMember.objects.create(owner=user, name=user.get_full_name() or user.get_username(), role="Rahbar")


@transaction.atomic
def create_account(*, name, email, password):
    first_name, _, last_name = name.strip().partition(" ")
    user = get_user_model().objects.create_user(
        username=email, email=email, password=password, first_name=first_name, last_name=last_name
    )
    ensure_workspace(user)
    return user


@transaction.atomic
def update_profile(user, *, name, email, quarter_target):
    user.first_name, _, user.last_name = name.strip().partition(" ")
    # Email orqali kiriladi. Emailsiz ochilgan admin hisobining logini o'zgarmaydi.
    if user.username == user.email:
        user.username = email
    user.email = email
    user.save(update_fields=["first_name", "last_name", "email", "username"])
    Profile.objects.update_or_create(user=user, defaults={"quarter_target": quarter_target})


# --- Bosh sahifa ---------------------------------------------------------------


def won_total(user, start, end):
    return (
        Deal.objects.for_user(user)
        .filter(stage__kind=Stage.Kind.WON, closed_at__gte=start_of_day(start), closed_at__lt=start_of_day(end))
        .aggregate(total=Coalesce(Sum("amount"), ZERO), count=Count("pk"))
    )


def quarter_summary(user):
    today = timezone.localdate()
    start, end = quarter_dates(today)
    won = won_total(user, start, end)
    previous = won_total(user, quarter_dates(start - timedelta(days=1))[0], start)["total"]
    target = Profile.objects.get_or_create(user=user)[0].quarter_target
    forecast = (
        Deal.objects.for_user(user)
        .filter(stage__kind=Stage.Kind.OPEN, expected_close__lt=end)
        .aggregate(total=Coalesce(Sum(F("amount") * F("stage__probability") / Decimal(100)), ZERO))["total"]
    )
    reached = percent(won["total"], target)
    return {
        "number": (start.month - 1) // 3 + 1,
        "year": start.year,
        "total": won["total"],
        "deals": won["count"],
        "target": target,
        "percent": reached,
        "bar": min(reached, 100),
        "remaining": max(target - won["total"], Decimal(0)),
        "days_left": (end - today).days,
        "forecast": forecast,
        "change": percent(won["total"] - previous, previous) if previous else None,
    }


def pipeline_by_stage(user):
    stages = list(
        Stage.objects.for_user(user)
        .filter(kind=Stage.Kind.OPEN)
        .annotate(total=Coalesce(Sum("deals__amount"), ZERO), count=Count("deals"))
        .order_by("order")
    )
    highest = max((stage.total for stage in stages), default=0)
    for stage in stages:
        stage.height = percent(stage.total, highest)
    return {
        "stages": stages,
        "total": sum((stage.total for stage in stages), Decimal(0)),
        "count": sum(stage.count for stage in stages),
    }


def hot_leads(user, limit=4):
    return (
        Contact.objects.for_user(user)
        .filter(temperature=Contact.Temperature.HOT)
        .exclude(status=Contact.Status.INACTIVE)
        .select_related("company")
        .annotate(open_total=Coalesce(Sum("deals__amount", filter=Q(deals__stage__kind=Stage.Kind.OPEN)), ZERO))
        .order_by("-open_total", "first_name")[:limit]
    )


def team_ranking(user, limit=5):
    start, end = quarter_dates(timezone.localdate())
    won = Q(
        deals__stage__kind=Stage.Kind.WON,
        deals__closed_at__gte=start_of_day(start),
        deals__closed_at__lt=start_of_day(end),
    )
    members = list(
        TeamMember.objects.for_user(user)
        .annotate(total=Coalesce(Sum("deals__amount", filter=won), ZERO), won=Count("deals", filter=won))
        .order_by("-total", "name")[:limit]
    )
    best = members[0].total if members else 0
    for member in members:
        member.share = percent(member.total, best)
    return members


def follow_ups(user, limit=5):
    now = timezone.now()
    tasks = list(
        Task.objects.for_user(user)
        .filter(kind=Task.Kind.FOLLOW_UP, is_done=False)
        .select_related("contact")
        .order_by("due_at")[:limit]
    )
    for task in tasks:
        task.is_overdue = task.due_at < now
    return tasks


def today_progress(user):
    start, end = day_range(timezone.localdate())
    data = (
        Task.objects.for_user(user)
        .filter(due_at__gte=start, due_at__lt=end)
        .aggregate(total=Count("pk"), done=Count("pk", filter=Q(is_done=True)))
    )
    return {**data, "percent": percent(data["done"], data["total"])}


def agenda(user, day=None):
    """Tanlangan kunning vazifa va qo'ng'iroqlari hamda hafta tasmasi."""
    today = timezone.localdate()
    day = day or today
    start, end = day_range(day)
    now = timezone.now()
    items = []
    for task in Task.objects.for_user(user).filter(due_at__gte=start, due_at__lt=end).select_related("contact"):
        items.append({"at": task.due_at, "task": task, "late": not task.is_done and task.due_at < now})
    for call in Call.objects.for_user(user).filter(starts_at__gte=start, starts_at__lt=end).select_related("contact"):
        late = call.status == Call.Status.SCHEDULED and call.starts_at < now
        items.append({"at": call.starts_at, "call": call, "late": late})
    items.sort(key=lambda item: item["at"])

    monday = day - timedelta(days=day.weekday())
    week_start, week_end = start_of_day(monday), start_of_day(monday + timedelta(days=7))
    busy = set(
        Task.objects.for_user(user).filter(due_at__gte=week_start, due_at__lt=week_end)
        .annotate(day=TruncDate("due_at")).values_list("day", flat=True)
    ) | set(
        Call.objects.for_user(user).filter(starts_at__gte=week_start, starts_at__lt=week_end)
        .annotate(day=TruncDate("starts_at")).values_list("day", flat=True)
    )
    week = []
    for offset, label in enumerate(WEEKDAYS):
        current = monday + timedelta(days=offset)
        week.append({
            "date": current, "label": label, "busy": current in busy,
            "selected": current == day, "today": current == today,
        })
    return {
        "day": day, "is_today": day == today, "items": items, "week": week,
        "previous": monday - timedelta(days=7), "next": monday + timedelta(days=7),
    }


def set_task_done(task, done):
    task.is_done = done
    task.completed_at = timezone.now() if done else None
    task.save(update_fields=["is_done", "completed_at", "updated_at"])


# --- Bitimlar ------------------------------------------------------------------


def deal_board(user, query="", assignee_id=None):
    deals = Deal.objects.for_user(user).select_related("contact", "company", "assignee")
    if query:
        deals = deals.filter(
            search_filter(query, "title", "company__name", "contact__first_name", "contact__last_name")
        )
    if assignee_id:
        deals = deals.filter(assignee_id=assignee_id)
    today = timezone.localdate()
    columns = {stage.pk: {"stage": stage, "deals": [], "total": Decimal(0)} for stage in Stage.objects.for_user(user)}
    for deal in deals.order_by("position", "pk"):
        column = columns[deal.stage_id]
        deal.is_late = (
            column["stage"].kind == Stage.Kind.OPEN and deal.expected_close is not None and deal.expected_close < today
        )
        column["deals"].append(deal)
        column["total"] += deal.amount
    return list(columns.values())


def _apply_stage(deal, stage):
    """Bosqich turi o'zgarganda yopilgan vaqtni to'g'ri saqlaydi."""
    was_closed = deal.closed_at is not None and deal.stage_id == stage.pk
    deal.stage = stage
    if stage.kind == Stage.Kind.OPEN:
        deal.closed_at = None
    elif not was_closed:
        deal.closed_at = timezone.now()


@transaction.atomic
def save_deal(user, deal):
    """Formadan kelgan bitimni saqlaydi: kompaniya, yopilish vaqti va o'rnini to'ldiradi."""
    previous = Deal.objects.for_user(user).filter(pk=deal.pk).select_related("stage").first() if deal.pk else None
    stage = deal.stage
    deal.owner = user
    deal.company = deal.contact.company if deal.contact else None
    if previous is None or previous.stage_id != stage.pk:
        deal.closed_at = None
        _apply_stage(deal, stage)
        last = stage.deals.order_by("-position").values_list("position", flat=True).first()
        deal.position = 0 if last is None else last + 1
    deal.save()
    return deal


@transaction.atomic
def move_deal(user, deal_id, stage_id, before_id=None):
    """Bitimni bosqichga ko'chiradi: `before_id` kartasidan oldinga yoki ustun oxiriga."""
    deal = owned(Deal, user, deal_id)
    stage = owned(Stage, user, stage_id)
    column = list(stage.deals.exclude(pk=deal.pk).order_by("position", "pk"))
    index = next((i for i, item in enumerate(column) if item.pk == before_id), len(column))
    _apply_stage(deal, stage)
    column.insert(index, deal)
    for position, item in enumerate(column):
        item.position = position
    deal.save()
    Deal.objects.bulk_update([item for item in column if item.pk != deal.pk], ["position"])
    return deal


# --- Kontaktlar ----------------------------------------------------------------


def contact_list(user, query="", status="", temperature="", company_id=None):
    contacts = (
        Contact.objects.for_user(user)
        .select_related("company")
        .annotate(
            search_name=Concat("first_name", Value(" "), "last_name"),
            open_total=Coalesce(Sum("deals__amount", filter=Q(deals__stage__kind=Stage.Kind.OPEN)), ZERO),
        )
        .order_by("first_name", "last_name", "pk")
    )
    if query:
        contacts = contacts.filter(search_filter(query, "search_name", "email", "phone", "company__name"))
    if status in Contact.Status.values:
        contacts = contacts.filter(status=status)
    if temperature in Contact.Temperature.values:
        contacts = contacts.filter(temperature=temperature)
    if company_id:
        contacts = contacts.filter(company_id=company_id)
    return contacts


@transaction.atomic
def save_contact(user, contact, company_name):
    company_name = company_name.strip()
    company = None
    if company_name:
        company = Company.objects.for_user(user).filter(name__iexact=company_name).first()
        company = company or Company.objects.create(owner=user, name=company_name)
    contact.owner = user
    contact.company = company
    contact.save()
    contact.deals.update(company=company)
    return contact


# --- Fayllar -------------------------------------------------------------------

CATEGORY_BY_EXTENSION = {
    **dict.fromkeys(["png", "jpg", "jpeg", "webp", "gif"], File.Category.IMAGE),
    **dict.fromkeys(["xls", "xlsx", "csv"], File.Category.SHEET),
    "zip": File.Category.ARCHIVE,
}


def used_storage(user):
    return File.objects.for_user(user).aggregate(total=Coalesce(Sum("size"), 0))["total"]


def storage_summary(user):
    """Halqa diagramma: har bir toifaning umumiy joydagi ulushi (0-100)."""
    quota = settings.CRM_STORAGE_QUOTA_BYTES
    by_category = {
        row["category"]: row
        for row in File.objects.for_user(user).order_by().values("category").annotate(total=Sum("size"), count=Count("pk"))
    }
    segments, offset = [], 0.0
    for category in File.Category:
        row = by_category.get(category.value, {"total": 0, "count": 0})
        share = min(row["total"] / quota * 100, 100 - offset)
        segments.append({
            "key": category.value, "label": category.label, "size": row["total"], "count": row["count"],
            # SVG uchun nuqtali kasr: mahalliy formatlash (vergul) SVG'ni buzadi
            "dash": f"{share:.3f}", "offset": f"{-offset:.3f}",
        })
        offset += share
    used = sum(segment["size"] for segment in segments)
    return {"segments": segments, "used": used, "quota": quota, "free": max(quota - used, 0),
            "percent": percent(used, quota)}


def file_list(user, folder=None, query=""):
    files = File.objects.for_user(user).select_related("folder")
    if folder:
        files = files.filter(folder=folder)
    if query:
        files = files.filter(search_filter(query, "name"))
    return files


def folder_list(user):
    return Folder.objects.for_user(user).annotate(count=Count("files"), total=Coalesce(Sum("files__size"), 0))


@transaction.atomic
def store_file(user, upload, folder=None):
    validate_upload(upload)
    if used_storage(user) + upload.size > settings.CRM_STORAGE_QUOTA_BYTES:
        raise ValidationError("Xotirada joy yetarli emas. Avval keraksiz fayllarni o‘chiring.")
    extension = file_extension(upload.name)
    stem = upload.name.rsplit(".", 1)[0][:190]
    return File.objects.create(
        owner=user, folder=folder, upload=upload, name=f"{stem}.{extension}", size=upload.size,
        category=CATEGORY_BY_EXTENSION.get(extension, File.Category.DOCUMENT),
    )


# --- Qo'ng'iroqlar -------------------------------------------------------------


def upcoming_calls(user, limit=6):
    """Rejadagi qo'ng'iroqlar; vaqti o'tgani ham yopilmaguncha ro'yxatda turadi."""
    now = timezone.now()
    calls = list(
        Call.objects.for_user(user).filter(status=Call.Status.SCHEDULED)
        .select_related("contact__company").order_by("starts_at")[:limit]
    )
    for call in calls:
        call.is_late = call.starts_at < now
    return calls


def call_log(user, kind=""):
    calls = Call.objects.for_user(user).exclude(status=Call.Status.SCHEDULED).select_related("contact__company")
    if kind == "missed":
        calls = calls.filter(status=Call.Status.MISSED)
    elif kind in Call.Direction.values:
        calls = calls.filter(direction=kind, status=Call.Status.COMPLETED)
    return calls.order_by("-starts_at", "-pk")


def call_minutes(user, days=7):
    today = timezone.localdate()
    first = today - timedelta(days=days - 1)
    rows = dict(
        Call.objects.for_user(user)
        .filter(status=Call.Status.COMPLETED, starts_at__gte=start_of_day(first),
                starts_at__lt=start_of_day(today + timedelta(days=1)))
        .annotate(day=TruncDate("starts_at")).order_by().values("day")
        .annotate(total=Sum("duration_seconds")).values_list("day", "total")
    )
    highest = max(rows.values(), default=0)
    bars = []
    for offset in range(days):
        day = first + timedelta(days=offset)
        seconds = rows.get(day, 0)
        bars.append({"date": day, "label": WEEKDAYS[day.weekday()], "minutes": round(seconds / 60),
                     "height": percent(seconds, highest), "today": day == today})
    total = sum(rows.values())
    return {"bars": bars, "total": round(total / 60), "average": round(total / 60 / days)}


# --- Xabarlar ------------------------------------------------------------------


def conversation_list(user, query=""):
    last = Message.objects.filter(conversation=OuterRef("pk")).order_by("-pk")
    conversations = (
        Conversation.objects.for_user(user)
        .select_related("contact__company")
        .annotate(
            last_id=Coalesce(Subquery(last.values("pk")[:1]), 0),
            last_body=Subquery(last.values("body")[:1]),
            last_direction=Subquery(last.values("direction")[:1]),
            last_at=Coalesce(Subquery(last.values("created_at")[:1]), F("created_at")),
            unread=Count("messages", filter=Q(messages__direction=Message.Direction.IN, messages__is_read=False)),
            search_name=Concat("contact__first_name", Value(" "), "contact__last_name"),
        )
        .order_by("-last_at", "-pk")
    )
    if query:
        conversations = conversations.filter(search_filter(query, "search_name", "contact__company__name"))
    return conversations


def start_conversation(user, contact):
    if contact.owner_id != user.pk:
        raise ValidationError("Kontakt topilmadi.")
    return Conversation.objects.get_or_create(contact=contact, defaults={"owner": user})[0]


def send_message(conversation, body):
    body = body.strip()
    if not body:
        raise ValidationError("Xabar bo‘sh bo‘lmasin.")
    if len(body) > 4000:
        raise ValidationError("Xabar 4000 belgidan oshmasin.")
    return Message.objects.create(conversation=conversation, body=body, direction=Message.Direction.OUT, is_read=True)


def read_messages(conversation, after=0):
    """`after` dan keyingi xabarlar; kelganlarini o'qilgan deb belgilaydi."""
    messages = list(conversation.messages.filter(pk__gt=after).order_by("pk"))
    unread = [m.pk for m in messages if m.direction == Message.Direction.IN and not m.is_read]
    if unread:
        Message.objects.filter(pk__in=unread).update(is_read=True)
    return messages


def contact_details(user, contact):
    return {
        "deals": Deal.objects.for_user(user).filter(contact=contact).select_related("stage").order_by("-created_at")[:4],
        "tasks": Task.objects.for_user(user).filter(contact=contact, is_done=False).order_by("due_at")[:3],
        "next_call": Call.objects.for_user(user)
        .filter(contact=contact, status=Call.Status.SCHEDULED).order_by("starts_at").first(),
        "won_total": Deal.objects.for_user(user).filter(contact=contact, stage__kind=Stage.Kind.WON)
        .aggregate(total=Coalesce(Sum("amount"), ZERO))["total"],
    }


# --- Qidiruv va bildirishnomalar ------------------------------------------------


def global_search(user, query, limit=4):
    query = query.strip()
    if len(query) < 2:
        return None
    return {
        "contacts": contact_list(user, query)[:limit],
        "deals": Deal.objects.for_user(user).filter(search_filter(query, "title", "company__name"))
        .select_related("stage")[:limit],
        "files": file_list(user, query=query)[:limit],
    }


def _alerts(user):
    now = timezone.now()
    return {
        "overdue": Task.objects.for_user(user).filter(is_done=False, due_at__lt=now).order_by("-due_at"),
        "calls": Call.objects.for_user(user)
        .filter(status=Call.Status.SCHEDULED, starts_at__gte=now, starts_at__lt=now + timedelta(hours=24))
        .select_related("contact").order_by("starts_at"),
    }


def notifications(user, limit=5):
    alerts = _alerts(user)
    return {
        "overdue": alerts["overdue"][:limit],
        "calls": alerts["calls"][:limit],
        "conversations": conversation_list(user).filter(unread__gt=0)[:limit],
    }


def badge_counts(user):
    alerts = _alerts(user)
    unread = Message.objects.filter(
        conversation__owner=user, direction=Message.Direction.IN, is_read=False
    ).aggregate(messages=Count("pk"), conversations=Count("conversation", distinct=True))
    return {
        "unread_messages": unread["messages"],
        "notifications": alerts["overdue"].count() + alerts["calls"].count() + unread["conversations"],
    }
