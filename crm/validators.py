"""Parol va yuklanadigan fayllar uchun server tekshiruvlari."""

from pathlib import Path

from django.conf import settings
from django.contrib.auth.password_validation import (
    CommonPasswordValidator,
    UserAttributeSimilarityValidator,
)
from django.core.exceptions import ValidationError


class StrongPasswordValidator:
    """static/js/password.js dagi qoidalar bilan bir xil bo'lishi shart."""

    min_length = 8

    def validate(self, password, user=None):
        missing = []
        if len(password) < self.min_length:
            missing.append(f"kamida {self.min_length} ta belgi")
        if not any(c.islower() for c in password):
            missing.append("kichik harf")
        if not any(c.isupper() for c in password):
            missing.append("katta harf")
        if not any(c.isdigit() for c in password):
            missing.append("raqam")
        if missing:
            raise ValidationError("Parolda yetishmayapti: " + ", ".join(missing) + ".", code="password_weak")

    def get_help_text(self):
        return "Kamida 8 ta belgi, katta va kichik harf hamda raqam."


class UzCommonPasswordValidator(CommonPasswordValidator):
    def get_error_message(self):
        return "Bu parol juda keng tarqalgan. Boshqasini tanlang."

    def get_help_text(self):
        return "Keng tarqalgan parollardan foydalanmang."


class UzSimilarityValidator(UserAttributeSimilarityValidator):
    def get_error_message(self):
        return "Parol ismingiz yoki emailingizga juda o‘xshash."

    def get_help_text(self):
        return "Parol shaxsiy ma’lumotlaringizga o‘xshamasin."


ZIP = (b"PK\x03\x04", b"PK\x05\x06")
OLE = (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",)
SIGNATURES = {
    "pdf": (b"%PDF-",),
    "png": (b"\x89PNG\r\n\x1a\n",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
    "gif": (b"GIF87a", b"GIF89a"),
    "webp": (b"RIFF",),
    "zip": ZIP, "docx": ZIP, "xlsx": ZIP, "pptx": ZIP,
    "doc": OLE, "xls": OLE, "ppt": OLE,
}


def file_extension(name):
    return Path(name).suffix.lower().lstrip(".")


def validate_upload(upload):
    """Hajm, kengaytma va fayl boshidagi imzoni tekshiradi."""
    limit = settings.CRM_MAX_UPLOAD_BYTES
    if upload.size > limit:
        raise ValidationError(f"Fayl juda katta. Eng ko‘pi {limit // (1024 * 1024)} MB.")
    ext = file_extension(upload.name)
    if ext not in settings.CRM_ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(settings.CRM_ALLOWED_EXTENSIONS))
        raise ValidationError(f"Bu fayl turi mumkin emas. Ruxsat etilganlar: {allowed}.")
    upload.seek(0)
    head = upload.read(4096)
    upload.seek(0)
    signatures = SIGNATURES.get(ext)
    if signatures and not head.startswith(signatures):
        raise ValidationError("Fayl mazmuni uning kengaytmasiga mos emas.")
    if not signatures and b"\x00" in head:  # txt, csv
        raise ValidationError("Matn fayli ikkilik ma’lumot saqlamasligi kerak.")
