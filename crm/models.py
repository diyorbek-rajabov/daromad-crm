import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models.functions import Lower
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone


class OwnedQuerySet(models.QuerySet):
    def for_user(self, user):
        return self.filter(owner=user)


class OwnedModel(models.Model):
    """Har bir yozuv bitta foydalanuvchiga tegishli."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+", verbose_name="egasi"
    )
    created_at = models.DateTimeField("yaratilgan", default=timezone.now, editable=False)
    updated_at = models.DateTimeField("yangilangan", auto_now=True)

    objects = OwnedQuerySet.as_manager()

    class Meta:
        abstract = True


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    quarter_target = models.DecimalField(
        "choraklik maqsad (USD)", max_digits=12, decimal_places=2, default=100000,
        validators=[MinValueValidator(1)],
    )

    class Meta:
        verbose_name = "profil"
        verbose_name_plural = "profillar"

    def __str__(self):
        return f"Profil: {self.user}"


class TeamMember(OwnedModel):
    name = models.CharField("ism", max_length=120)
    role = models.CharField("lavozim", max_length=120, blank=True)

    class Meta:
        verbose_name = "jamoa a’zosi"
        verbose_name_plural = "jamoa a’zolari"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Company(OwnedModel):
    name = models.CharField("nomi", max_length=160)
    industry = models.CharField("soha", max_length=120, blank=True)
    website = models.URLField("sayt", blank=True)
    city = models.CharField("shahar", max_length=80, blank=True)

    class Meta:
        verbose_name = "kompaniya"
        verbose_name_plural = "kompaniyalar"
        ordering = ["name"]
        constraints = [models.UniqueConstraint("owner", Lower("name"), name="company_owner_name_uniq")]

    def __str__(self):
        return self.name


class Contact(OwnedModel):
    class Status(models.TextChoices):
        LEAD = "lead", "Lid"
        CUSTOMER = "customer", "Mijoz"
        INACTIVE = "inactive", "Nofaol"

    class Temperature(models.TextChoices):
        COLD = "cold", "Sovuq"
        WARM = "warm", "Iliq"
        HOT = "hot", "Issiq"

    first_name = models.CharField("ism", max_length=80)
    last_name = models.CharField("familiya", max_length=80, blank=True)
    email = models.EmailField("email", blank=True)
    phone = models.CharField("telefon", max_length=32, blank=True)
    position = models.CharField("lavozim", max_length=120, blank=True)
    company = models.ForeignKey(
        Company, on_delete=models.SET_NULL, null=True, blank=True, related_name="contacts", verbose_name="kompaniya"
    )
    status = models.CharField("status", max_length=12, choices=Status, default=Status.LEAD)
    temperature = models.CharField("qiziqish", max_length=8, choices=Temperature, default=Temperature.WARM)

    class Meta:
        verbose_name = "kontakt"
        verbose_name_plural = "kontaktlar"
        ordering = ["first_name", "last_name", "pk"]
        indexes = [models.Index(fields=["owner", "status"]), models.Index(fields=["owner", "temperature"])]

    def __str__(self):
        return self.full_name

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()


class Stage(OwnedModel):
    class Kind(models.TextChoices):
        OPEN = "open", "Ochiq"
        WON = "won", "Yutilgan"
        LOST = "lost", "Yutqazilgan"

    name = models.CharField("nomi", max_length=60)
    order = models.PositiveSmallIntegerField("tartib", default=0)
    probability = models.PositiveSmallIntegerField("ehtimollik, %", default=0, validators=[MaxValueValidator(100)])
    kind = models.CharField("turi", max_length=6, choices=Kind, default=Kind.OPEN)

    class Meta:
        verbose_name = "bosqich"
        verbose_name_plural = "bosqichlar"
        ordering = ["order", "pk"]
        constraints = [models.UniqueConstraint(fields=["owner", "name"], name="stage_owner_name_uniq")]

    def __str__(self):
        return self.name


class Deal(OwnedModel):
    title = models.CharField("nomi", max_length=160)
    amount = models.DecimalField(
        "summa (USD)", max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    stage = models.ForeignKey(Stage, on_delete=models.PROTECT, related_name="deals", verbose_name="bosqich")
    contact = models.ForeignKey(
        Contact, on_delete=models.SET_NULL, null=True, blank=True, related_name="deals", verbose_name="kontakt"
    )
    company = models.ForeignKey(
        Company, on_delete=models.SET_NULL, null=True, blank=True, related_name="deals", verbose_name="kompaniya"
    )
    assignee = models.ForeignKey(
        TeamMember, on_delete=models.SET_NULL, null=True, blank=True, related_name="deals", verbose_name="mas’ul"
    )
    expected_close = models.DateField("kutilayotgan yopilish", null=True, blank=True)
    closed_at = models.DateTimeField("yopilgan vaqti", null=True, blank=True)
    position = models.PositiveIntegerField("ustundagi o‘rni", default=0)

    class Meta:
        verbose_name = "bitim"
        verbose_name_plural = "bitimlar"
        ordering = ["position", "-created_at"]
        indexes = [models.Index(fields=["owner", "stage", "position"]), models.Index(fields=["owner", "closed_at"])]

    def __str__(self):
        return self.title


class Task(OwnedModel):
    class Kind(models.TextChoices):
        TASK = "task", "Vazifa"
        MEETING = "meeting", "Uchrashuv"
        FOLLOW_UP = "follow_up", "Qayta aloqa"

    title = models.CharField("nomi", max_length=200)
    kind = models.CharField("turi", max_length=10, choices=Kind, default=Kind.TASK)
    contact = models.ForeignKey(
        Contact, on_delete=models.SET_NULL, null=True, blank=True, related_name="tasks", verbose_name="kontakt"
    )
    due_at = models.DateTimeField("muddat")
    is_done = models.BooleanField("bajarilgan", default=False)
    completed_at = models.DateTimeField("bajarilgan vaqti", null=True, blank=True)

    class Meta:
        verbose_name = "vazifa"
        verbose_name_plural = "vazifalar"
        ordering = ["due_at"]
        indexes = [models.Index(fields=["owner", "is_done", "due_at"])]

    def __str__(self):
        return self.title


class Call(OwnedModel):
    class Direction(models.TextChoices):
        OUTGOING = "out", "Chiquvchi"
        INCOMING = "in", "Kiruvchi"

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Rejalashtirilgan"
        COMPLETED = "completed", "Bo‘lib o‘tgan"
        MISSED = "missed", "Javobsiz"

    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name="calls", verbose_name="kontakt")
    direction = models.CharField("yo‘nalish", max_length=3, choices=Direction, default=Direction.OUTGOING)
    status = models.CharField("holat", max_length=10, choices=Status, default=Status.SCHEDULED)
    starts_at = models.DateTimeField("vaqti")
    duration_seconds = models.PositiveIntegerField("davomiyligi, soniya", default=0)
    note = models.CharField("izoh", max_length=240, blank=True)

    class Meta:
        verbose_name = "qo‘ng‘iroq"
        verbose_name_plural = "qo‘ng‘iroqlar"
        ordering = ["-starts_at"]
        indexes = [models.Index(fields=["owner", "status", "starts_at"])]

    def __str__(self):
        return f"{self.contact} ({self.get_status_display()})"


class Conversation(OwnedModel):
    contact = models.OneToOneField(
        Contact, on_delete=models.CASCADE, related_name="conversation", verbose_name="kontakt"
    )

    class Meta:
        verbose_name = "suhbat"
        verbose_name_plural = "suhbatlar"

    def __str__(self):
        return f"Suhbat: {self.contact}"


class Message(models.Model):
    class Direction(models.TextChoices):
        OUT = "out", "Yuborilgan"
        IN = "in", "Kelgan"

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages", verbose_name="suhbat"
    )
    direction = models.CharField("yo‘nalish", max_length=3, choices=Direction, default=Direction.OUT)
    body = models.TextField("matn", max_length=4000)
    is_read = models.BooleanField("o‘qilgan", default=False)
    created_at = models.DateTimeField("vaqti", default=timezone.now)

    class Meta:
        verbose_name = "xabar"
        verbose_name_plural = "xabarlar"
        ordering = ["pk"]
        indexes = [models.Index(fields=["conversation", "direction", "is_read"])]

    def __str__(self):
        return self.body[:50]


class Folder(OwnedModel):
    name = models.CharField("nomi", max_length=80)

    class Meta:
        verbose_name = "papka"
        verbose_name_plural = "papkalar"
        ordering = ["name"]
        constraints = [models.UniqueConstraint("owner", Lower("name"), name="folder_owner_name_uniq")]

    def __str__(self):
        return self.name


def upload_path(instance, filename):
    """Diskdagi nom tasodifiy: foydalanuvchi bergan nom yo'lga ta'sir qilmaydi."""
    from .validators import file_extension

    return f"uploads/{instance.owner_id}/{uuid.uuid4().hex}.{file_extension(filename)}"


class File(OwnedModel):
    class Category(models.TextChoices):
        DOCUMENT = "document", "Hujjatlar"
        IMAGE = "image", "Rasmlar"
        SHEET = "sheet", "Jadvallar"
        ARCHIVE = "archive", "Arxivlar"

    folder = models.ForeignKey(
        Folder, on_delete=models.SET_NULL, null=True, blank=True, related_name="files", verbose_name="papka"
    )
    upload = models.FileField("fayl", upload_to=upload_path)
    name = models.CharField("nomi", max_length=200)
    size = models.PositiveBigIntegerField("hajmi, bayt", default=0)
    category = models.CharField("toifa", max_length=10, choices=Category, default=Category.DOCUMENT)

    class Meta:
        verbose_name = "fayl"
        verbose_name_plural = "fayllar"
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return self.name


@receiver(post_delete, sender=File)
def remove_file_from_disk(sender, instance, **kwargs):
    """Fayl diskdan faqat tranzaksiya muvaffaqiyatli tugagach o'chiriladi."""
    if instance.upload:
        storage, name = instance.upload.storage, instance.upload.name
        transaction.on_commit(lambda: storage.delete(name))
