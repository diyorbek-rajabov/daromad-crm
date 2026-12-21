from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import URLPattern, reverse

from crm import services, urls
from crm.models import Call, Contact, Deal, Folder, Message, Task, TeamMember

from .base import CrmTestCase

PUBLIC = {"login", "signup"}


class LoginRequiredTests(CrmTestCase):
    def test_every_url_except_auth_requires_login(self):
        self.client.logout()
        checked = 0
        for pattern in urls.urlpatterns:
            assert isinstance(pattern, URLPattern)
            if pattern.name in PUBLIC:
                continue
            args = [1] if "<int:pk>" in str(pattern.pattern) else []
            url = reverse(pattern.name, args=args)
            for method in (self.client.get, self.client.post):
                with self.subTest(url=url, method=method.__name__):
                    response = method(url)
                    self.assertEqual(response.status_code, 302)
                    self.assertTrue(response.url.startswith("/login/"))
            checked += 1
        self.assertGreater(checked, 30)

    def test_auth_pages_are_open(self):
        self.client.logout()
        for name in PUBLIC:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_expired_session_redirects_whole_page_in_htmx(self):
        self.client.logout()
        response = self.client.get("/badges/", headers={"HX-Request": "true"})
        self.assertEqual((response.status_code, response["HX-Redirect"]), (204, "/login/"))

    def test_csrf_is_enforced(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(reverse("deal_new"), {"title": "x"}).status_code, 403)


class OwnershipTests(CrmTestCase):
    """Begona yozuvga har qanday murojaat 404 qaytaradi va uni o'zgartirmaydi."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        other = cls.other
        conversation = services.start_conversation(other, cls.foreign_contact)
        Message.objects.create(conversation=conversation, direction="in", body="Maxfiy matn")
        folder = Folder.objects.create(owner=other, name="Maxfiy")
        file = services.store_file(other, SimpleUploadedFile("maxfiy.txt", b"sir"), folder)
        cls.objects = {
            "deal": Deal.objects.create(owner=other, title="Maxfiy bitim", stage=other_stage(other)),
            "contact": cls.foreign_contact,
            "task": Task.objects.create(owner=other, title="Maxfiy vazifa", due_at=cls.now),
            "call": Call.objects.create(owner=other, contact=cls.foreign_contact, starts_at=cls.now),
            "folder": folder, "file": file, "team": TeamMember.objects.get(owner=other),
            "conversation": conversation, "message": conversation,
        }

    def test_foreign_objects_return_404(self):
        checked = 0
        for pattern in urls.urlpatterns:
            if "<int:pk>" not in str(pattern.pattern):
                continue
            instance = self.objects[pattern.name.split("_")[0]]
            url = reverse(pattern.name, args=[instance.pk])
            for method in ("get", "post"):
                response = getattr(self.client, method)(url)
                with self.subTest(url=url, method=method):
                    self.assertIn(response.status_code, (404, 405))
            checked += 1
            self.assertTrue(type(instance).objects.filter(pk=instance.pk).exists())
        self.assertGreaterEqual(checked, 18)

    def test_foreign_data_never_appears_on_pages(self):
        for url in ("/", "/deals/", "/contacts/", "/files/", "/calls/", "/messages/", "/messages/list/",
                    "/settings/", "/notifications/", "/search/?q=maxfiy", "/search/?q=begona", "/deals/new/", "/calls/new/"):
            response = self.client.get(url)
            with self.subTest(url):
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "Begona Mijoz")
                self.assertNotContains(response, "Maxfiy bitim")
                self.assertNotContains(response, "maxfiy.txt")

    def test_forms_reject_foreign_relations(self):
        response = self.client.post(reverse("deal_new"), {
            "title": "X", "amount": 1, "stage": self.objects["deal"].stage_id, "contact": self.foreign_contact.pk})
        self.assertEqual(response.status_code, 422)
        self.assertEqual({"stage", "contact"}, set(response.context["form"].errors))

    def test_cannot_move_own_deal_to_foreign_stage_or_folder(self):
        deal = self.deal()
        url = reverse("deal_move", args=[deal.pk])
        self.assertEqual(self.client.post(url, {"stage": self.objects["deal"].stage_id}).status_code, 404)
        upload = SimpleUploadedFile("a.txt", b"x")
        response = self.client.post(reverse("file_upload"), {"folder": self.objects["folder"].pk, "upload": upload})
        self.assertEqual(response.status_code, 404)

    def test_contact_count_unchanged(self):
        self.client.post(reverse("contact_delete", args=[self.foreign_contact.pk]))
        self.assertEqual(Contact.objects.count(), 2)


def other_stage(user):
    from crm.models import Stage

    return Stage.objects.filter(owner=user).first()
