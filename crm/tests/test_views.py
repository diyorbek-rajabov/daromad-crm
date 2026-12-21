import json
from io import StringIO

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.test import override_settings
from django.urls import reverse

from crm import services
from crm.models import Call, Contact, Deal, File, Folder, Message, Task

from .base import PASSWORD, CrmTestCase

HTMX = {"HX-Request": "true"}


class AuthTests(CrmTestCase):
    def setUp(self):
        pass

    def signup(self, password, email="yangi@example.com", **extra):
        return self.client.post(reverse("signup"), {"name": "Yangi Odam", "email": email, "password": password}, **extra)

    def test_signup_creates_workspace_and_logs_in(self):
        self.assertRedirects(self.signup(PASSWORD, "Yangi@Example.com"), "/")
        user = User.objects.get(username="yangi@example.com")
        self.assertEqual((user.first_name, len(services.deal_board(user))), ("Yangi", 6))

    def test_weak_passwords_are_rejected_on_server(self):
        for password in ("abc", "abcdefgh", "ABCDEFG1", "Password1", "Yangi123"):
            with self.subTest(password):
                self.assertEqual(self.signup(password).status_code, 422)
        self.assertFalse(User.objects.filter(username="yangi@example.com").exists())

    def test_duplicate_email(self):
        self.assertContains(self.signup(PASSWORD, "LOLA@example.com"), "hisob ochilgan", status_code=422)

    def test_htmx_success_triggers_animation(self):
        response = self.signup(PASSWORD, headers=HTMX)
        self.assertEqual(json.loads(response["HX-Trigger"]), {"auth:success": {"url": "/"}})

    def test_login_logout_and_safe_next(self):
        data = {"username": "Lola@example.com", "password": PASSWORD}
        self.assertRedirects(self.client.post("/login/", {**data, "next": "/deals/"}), "/deals/")
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("logout")), "/login/")
        self.assertRedirects(self.client.post("/login/", {**data, "next": "https://yomon.example/"}), "/")

    def test_wrong_password(self):
        response = self.client.post("/login/", {"username": "lola@example.com", "password": "x"})
        self.assertContains(response, "Email yoki parol noto‘g‘ri", status_code=422)


class PageTests(CrmTestCase):
    def test_pages_render_full_and_partial(self):
        for name in ("overview", "deals", "contacts", "files", "calls", "messages", "settings"):
            with self.subTest(name):
                self.assertContains(self.client.get(reverse(name)), "<!doctype html>")
                partial = self.client.get(reverse(name), headers={**HTMX, "HX-Target": "page"})
                self.assertNotContains(partial, "<!doctype html>")
                self.assertContains(partial, f'data-active="{name}"')
                restore = self.client.get(reverse(name), headers={**HTMX, "HX-History-Restore-Request": "true"})
                self.assertContains(restore, "<!doctype html>")

    def test_overview_numbers_come_from_database(self):
        self.deal(4321, "Yutildi")
        self.assertContains(self.client.get("/"), 'data-count="4321"')

    def test_security_headers(self):
        response = self.client.get("/")
        self.assertIn("script-src 'self'", response["Content-Security-Policy"])
        self.assertIn("no-store", response["Cache-Control"])

    def test_bad_parameters_do_not_crash(self):
        for url in ("/?day=xato", "/agenda/?day=9999-12-31", "/agenda/?day=0001-01-01", "/contacts/?page=99&company=x&status=zz",
                    "/deals/?assignee=abc", "/calls/?kind=zz&page=-1", "/files/?folder=abc"):
            with self.subTest(url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_settings_update(self):
        data = {"name": "Lola Yangi", "email": "lola2@example.com", "quarter_target": "55000"}
        self.assertRedirects(self.client.post("/settings/", data), "/settings/")
        self.user.refresh_from_db()
        self.assertEqual((self.user.username, self.user.profile.quarter_target), ("lola2@example.com", 55000))

    def test_password_change_keeps_session(self):
        url = reverse("password_change")
        self.assertEqual(self.client.post(url, {"old_password": "x", "new_password": "zaif"}).status_code, 422)
        self.client.post(url, {"old_password": PASSWORD, "new_password": "Yashil-Nok88"})
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Yashil-Nok88"))
        self.assertEqual(self.client.get("/").status_code, 200)


class CrudTests(CrmTestCase):
    def test_contact_crud(self):
        data = {"first_name": "Zilola", "email": "z@example.com", "company_name": "Lola", "status": "lead", "temperature": "hot"}
        response = self.client.post(reverse("contact_new"), data, headers=HTMX)
        self.assertIn("crm:saved", json.loads(response["HX-Trigger"]))
        contact = Contact.objects.get(first_name="Zilola")
        self.assertEqual((contact.owner, contact.company.name), (self.user, "Lola"))
        self.client.post(reverse("contact_edit", args=[contact.pk]), {**data, "first_name": "Zilola2", "company_name": ""})
        contact.refresh_from_db()
        self.assertEqual((contact.first_name, contact.company), ("Zilola2", None))
        self.assertEqual(self.client.get(reverse("contact_delete", args=[contact.pk])).status_code, 200)
        self.assertTrue(Contact.objects.filter(pk=contact.pk).exists())  # GET o'chirmaydi
        self.client.post(reverse("contact_delete", args=[contact.pk]))
        self.assertFalse(Contact.objects.filter(pk=contact.pk).exists())

    def test_contact_filter_and_pagination(self):
        Contact.objects.bulk_create(Contact(owner=self.user, first_name=f"K{i:02}", status="customer") for i in range(12))
        page = self.client.get("/contacts/?status=customer&page=2").context["page"]
        self.assertEqual((page.paginator.count, len(page)), (12, 2))
        results = self.client.get("/contacts/?q=K03", headers={**HTMX, "HX-Target": "contact-results"})
        self.assertContains(results, "K03")
        self.assertNotContains(results, "<form")

    def test_deal_create_edit_and_move(self):
        data = {"title": "Yangi", "amount": "1500.50", "stage": self.stage().pk, "contact": self.contact.pk}
        self.client.post(reverse("deal_new"), data)
        deal = Deal.objects.get(title="Yangi")
        won = self.stage("Yutildi")
        response = self.client.post(reverse("deal_move", args=[deal.pk]), {"stage": won.pk, "before": ""})
        self.assertContains(response, "$1,500.50")
        deal.refresh_from_db()
        self.assertEqual((deal.stage, deal.closed_at is not None), (won, True))
        self.client.post(reverse("deal_edit", args=[deal.pk]), data)
        deal.refresh_from_db()
        self.assertIsNone(deal.closed_at)
        self.assertEqual(self.client.post(reverse("deal_new"), {**data, "amount": "-1"}).status_code, 422)

    def test_task_toggle(self):
        task = Task.objects.create(owner=self.user, title="A", due_at=self.now)
        self.client.post(reverse("task_toggle", args=[task.pk]))
        task.refresh_from_db()
        self.assertTrue(task.is_done)

    def test_call_requires_duration_only_when_completed(self):
        data = {"contact": self.contact.pk, "direction": "out", "status": "completed", "starts_at": "2026-05-05T10:00"}
        self.assertEqual(self.client.post(reverse("call_new"), data).status_code, 422)
        self.client.post(reverse("call_new"), {**data, "duration_minutes": "2.5"})
        self.assertEqual(Call.objects.get().duration_seconds, 150)
        self.client.post(reverse("call_edit", args=[Call.objects.get().pk]), {**data, "status": "missed", "duration_minutes": "5"})
        self.assertEqual(Call.objects.get().duration_seconds, 0)


class FileViewTests(CrmTestCase):
    def test_upload_download_delete(self):
        folder = Folder.objects.create(owner=self.user, name="Hujjatlar")
        upload = SimpleUploadedFile("../../ish rejasi.txt", b"salom")
        self.client.post(reverse("file_upload"), {"folder": folder.pk, "upload": upload})
        item = File.objects.get()
        self.assertEqual((item.name, item.folder), ("ish rejasi.txt", folder))
        response = self.client.get(reverse("file_download", args=[item.pk]))
        self.assertEqual(b"".join(response.streaming_content), b"salom")
        self.assertIn("attachment", response["Content-Disposition"])
        self.client.post(reverse("folder_delete", args=[folder.pk]))
        item.refresh_from_db()
        self.assertIsNone(item.folder)  # papka o'chsa ham fayl qoladi
        self.client.post(reverse("file_delete", args=[item.pk]))
        self.assertFalse(File.objects.exists())

    def test_partial_upload_reports_errors(self):
        files = [SimpleUploadedFile("ok.txt", b"x"), SimpleUploadedFile("yomon.exe", b"x")]
        response = self.client.post(reverse("file_upload"), {"upload": files}, headers=HTMX)
        self.assertEqual(set(json.loads(response["HX-Trigger"])), {"crm:error", "crm:saved"})
        self.assertEqual(File.objects.count(), 1)


class MessagingTests(CrmTestCase):
    def setUp(self):
        super().setUp()
        self.conversation = services.start_conversation(self.user, self.contact)

    def test_send_and_poll(self):
        url = reverse("message_send", args=[self.conversation.pk])
        response = self.client.post(url, {"body": "<script>1</script>", "after": 0}, headers=HTMX)
        self.assertContains(response, "&lt;script&gt;")
        last = Message.objects.get()
        Message.objects.create(conversation=self.conversation, direction="in", body="Javob")
        poll = self.client.get(reverse("message_poll", args=[self.conversation.pk]), {"after": last.pk})
        self.assertContains(poll, "Javob")
        self.assertNotContains(poll, "script&gt;")
        self.assertTrue(Message.objects.get(body="Javob").is_read)
        self.assertEqual(self.client.post(url, {"body": " "}, headers=HTMX).status_code, 400)

    def test_list_page_does_not_mark_as_read(self):
        Message.objects.create(conversation=self.conversation, direction="in", body="Yangi")
        self.client.get("/messages/")
        self.assertFalse(Message.objects.get().is_read)
        self.client.get(reverse("conversation", args=[self.conversation.pk]))
        self.assertTrue(Message.objects.get().is_read)


class SeedTests(CrmTestCase):
    def seed(self, **options):
        call_command("seed_demo", password=PASSWORD, stdout=StringIO(), **options)

    def test_seed_and_reset(self):
        self.seed()
        user = User.objects.get(username="demo@crm.uz")
        self.assertGreater(services.quarter_summary(user)["total"], 0)
        self.client.force_login(user)
        for url in ("/", "/deals/", "/contacts/", "/files/", "/calls/", "/messages/"):
            self.assertEqual(self.client.get(url).status_code, 200)
        with self.assertRaises(CommandError):
            self.seed()
        self.seed(reset=True)
        self.assertEqual(Contact.objects.for_user(self.user).count(), 1)  # boshqa foydalanuvchiga tegmaydi

    @override_settings(DEBUG=False)
    def test_default_password_refused_in_production(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo", stdout=StringIO())
