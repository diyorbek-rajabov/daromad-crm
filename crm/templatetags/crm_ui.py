"""Interfeys uchun shablon teglari va filtrlari (barcha shablonlarda avtomatik yuklangan)."""

from decimal import Decimal

from django import template
from django.utils import timezone
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from crm.icons import ICONS

register = template.Library()

MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul",
          "avgust", "sentabr", "oktabr", "noyabr", "dekabr"]
WEEKDAYS = ["dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba", "yakshanba"]


@register.simple_tag
def icon(name, css="size-5"):
    return format_html(
        '<svg class="{} shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{}</svg>',
        css, mark_safe(ICONS[name]),
    )


def _number(value):
    value = Decimal(value or 0)
    return f"{value:,.0f}" if value == value.to_integral_value() else f"{value:,.2f}"


@register.filter
def usd(value):
    return f"${_number(value)}"


@register.filter
def usd_short(value):
    """Diagrammalar uchun qisqa ko'rinish: $12.4K"""
    value = float(value or 0)
    for limit, suffix in ((1_000_000, "M"), (1_000, "K")):
        if value >= limit:
            return f"${value / limit:.1f}".removesuffix(".0") + suffix
    return f"${value:.0f}"


@register.simple_tag
def count(value, prefix="", suffix=""):
    """0 dan sanab chiqadigan son. JavaScript bo'lmasa ham to'g'ri qiymat ko'rinadi."""
    value = Decimal(value or 0)
    return format_html(
        '<span data-count="{}" data-prefix="{}" data-suffix="{}">{}{}{}</span>',
        str(value), prefix, suffix, prefix, _number(value), suffix,
    )


@register.filter
def filesize(value):
    size = float(value or 0)
    for unit in ("B", "KB", "MB"):
        if size < 1024:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


@register.filter
def duration(seconds):
    minutes, seconds = divmod(int(seconds or 0), 60)
    return f"{minutes}:{seconds:02d}"


def _local(value):
    return timezone.localtime(value) if hasattr(value, "hour") else value


@register.filter
def day(value):
    """21-dekabr (boshqa yil bo'lsa yili bilan)."""
    if not value:
        return ""
    value = _local(value)
    text = f"{value.day}-{MONTHS[value.month - 1]}"
    return text if value.year == timezone.localdate().year else f"{text}, {value.year}"


@register.filter
def full_day(value):
    return f"{WEEKDAYS[value.weekday()]}, {day(value)}".capitalize()


@register.filter
def clock(value):
    return _local(value).strftime("%H:%M") if value else ""


@register.filter
def when(value):
    """Bugun 14:30 / Ertaga 09:00 / 3-yanvar 10:00"""
    if not value:
        return ""
    local = _local(value)
    delta = (local.date() - timezone.localdate()).days
    label = {0: "Bugun", 1: "Ertaga", -1: "Kecha"}.get(delta) or day(value)
    return f"{label}, {local:%H:%M}"


@register.filter
def initials(name):
    parts = str(name).split()
    return "".join(part[0] for part in parts[:2]).upper() or "?"


@register.filter
def tone(value):
    """Avatar rangi: bitta odam har doim bir xil rangda (1-5)."""
    return sum(ord(char) for char in str(value)) % 5 + 1


@register.filter
def field_kind(bound_field):
    return bound_field.field.widget.__class__.__name__.lower()


@register.simple_tag(takes_context=True)
def query(context, **changes):
    """Joriy URL parametrlarini saqlab, ayrimlarini almashtiradi (filtr va sahifalash)."""
    params = context["request"].GET.copy()
    for key, value in changes.items():
        if value in (None, ""):
            params.pop(key, None)
        else:
            params[key] = value
    return "?" + params.urlencode()
