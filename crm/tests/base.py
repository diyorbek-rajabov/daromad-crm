import shutil
import tempfile
from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from crm import services
from crm.models import Contact, Deal, Stage

PASSWORD = "Qizil-Olma77"


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class CrmTestCase(TestCase):
    """Ikki foydalanuvchi: ma'lumotlar ajratilganini tekshirish uchun."""

    @classmethod
    def setUpClass(cls):
        cls._media = tempfile.mkdtemp()
        cls._override = override_settings(MEDIA_ROOT=cls._media)
        cls._override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._override.disable()
        shutil.rmtree(cls._media, ignore_errors=True)

    @classmethod
    def setUpTestData(cls):
        cls.user = services.create_account(name="Lola Egasi", email="lola@example.com", password=PASSWORD)
        cls.other = services.create_account(name="Begona Odam", email="begona@example.com", password=PASSWORD)
        cls.contact = Contact.objects.create(owner=cls.user, first_name="Jasur", last_name="To‘xtayev")
        cls.foreign_contact = Contact.objects.create(owner=cls.other, first_name="Begona", last_name="Mijoz")
        cls.now = timezone.now()

    def setUp(self):
        self.client.force_login(self.user)

    def stage(self, name="Yangi lid", user=None):
        return Stage.objects.get(owner=user or self.user, name=name)

    def deal(self, amount=1000, stage="Yangi lid", user=None, **fields):
        user = user or self.user
        fields.setdefault("closed_at", self.now if stage in ("Yutildi", "Yutqazildi") else None)
        fields.setdefault("title", f"Bitim {amount}")
        return Deal.objects.create(owner=user, amount=amount, stage=self.stage(stage, user), **fields)

    def ago(self, **delta):
        return self.now - timedelta(**delta)
