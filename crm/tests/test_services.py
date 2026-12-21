from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone

from crm import services
from crm.models import Call, Company, Contact, File, Message, Task, TeamMember

from .base import CrmTestCase


class QuarterTests(CrmTestCase):
    def test_quarter_dates_cover_year_end(self):
        self.assertEqual(services.quarter_dates(date(2026, 12, 31)), (date(2026, 10, 1), date(2027, 1, 1)))
        self.assertEqual(services.quarter_dates(date(2026, 1, 1)), (date(2026, 1, 1), date(2026, 4, 1)))

    def test_summary_counts_only_own_won_deals_of_this_quarter(self):
        self.user.profile.quarter_target = 10000
        self.user.profile.save()
        self.deal(4000, "Yutildi")
        self.deal(9999, "Yutqazildi")
        self.deal(7777, "Yutildi", user=self.other)
        start, _ = services.quarter_dates(timezone.localdate())
        self.deal(2000, "Yutildi", closed_at=services.start_of_day(start) - timedelta(seconds=1))
        self.deal(1000, "Taklif yuborildi", expected_close=timezone.localdate())
        summary = services.quarter_summary(self.user)
        self.assertEqual((summary["total"], summary["percent"], summary["remaining"]), (4000, 40, 6000))
        self.assertEqual(summary["change"], 100)  # 2000 -> 4000
        self.assertEqual(summary["forecast"], Decimal(500))  # 1000 ning 50 foizi

    def test_quarter_edge_uses_tashkent_time(self):
        zone = ZoneInfo("Asia/Tashkent")
        self.deal(300, "Yutildi", closed_at=datetime(2026, 10, 1, 0, 30, tzinfo=zone))  # UTC: 30-sentabr
        self.assertEqual(services.won_total(self.user, date(2026, 10, 1), date(2027, 1, 1))["total"], 300)

    def test_empty_account_has_no_division_errors(self):
        summary = services.quarter_summary(self.user)
        self.assertEqual((summary["total"], summary["percent"], summary["change"]), (0, 0, None))
        self.assertEqual(services.today_progress(self.user)["percent"], 0)
        self.assertEqual(services.call_minutes(self.user)["total"], 0)


class DashboardTests(CrmTestCase):
    def test_pipeline_heights_relative_to_largest(self):
        self.deal(1000)
        self.deal(500, "Muzokara")
        pipeline = services.pipeline_by_stage(self.user)
        heights = {stage.name: stage.height for stage in pipeline["stages"]}
        self.assertEqual((heights["Yangi lid"], heights["Muzokara"], pipeline["total"]), (100, 50, 1500))
        self.assertNotIn("Yutildi", heights)

    def test_team_ranking_orders_by_won_total(self):
        first = TeamMember.objects.create(owner=self.user, name="Birinchi")
        self.deal(500, "Yutildi", assignee=first)
        self.deal(90000, "Yangi lid", assignee=TeamMember.objects.get(owner=self.user, role="Rahbar"))
        ranking = services.team_ranking(self.user)
        self.assertEqual((ranking[0], ranking[0].total, ranking[1].total), (first, 500, 0))

    def test_agenda_merges_tasks_and_calls_by_time(self):
        start = services.start_of_day(timezone.localdate())
        Task.objects.create(owner=self.user, title="Kech", due_at=start + timedelta(hours=20))
        Call.objects.create(owner=self.user, contact=self.contact, starts_at=start + timedelta(hours=8))
        Task.objects.create(owner=self.other, title="Begona", due_at=start + timedelta(hours=9))
        agenda = services.agenda(self.user)
        self.assertEqual([next(k for k in ("task", "call") if k in item) for item in agenda["items"]], ["call", "task"])
        self.assertEqual(sum(day["busy"] for day in agenda["week"]), 1)

    def test_progress_and_toggle(self):
        noon = services.start_of_day(timezone.localdate()) + timedelta(hours=12)
        task = Task.objects.create(owner=self.user, title="A", due_at=noon)
        Task.objects.create(owner=self.user, title="B", due_at=noon)
        services.set_task_done(task, True)
        self.assertEqual(services.today_progress(self.user), {"total": 2, "done": 1, "percent": 50})
        self.assertIsNotNone(task.completed_at)

    def test_call_minutes_ignores_missed(self):
        Call.objects.create(owner=self.user, contact=self.contact, status="completed", starts_at=self.now, duration_seconds=600)
        Call.objects.create(owner=self.user, contact=self.contact, status="missed", starts_at=self.now, duration_seconds=600)
        minutes = services.call_minutes(self.user)
        self.assertEqual((minutes["total"], minutes["bars"][-1]["minutes"], len(minutes["bars"])), (10, 10, 7))


class DealTests(CrmTestCase):
    def test_move_sets_and_clears_closed_at(self):
        deal = self.deal()
        deal = services.move_deal(self.user, deal.pk, self.stage("Yutildi").pk)
        self.assertIsNotNone(deal.closed_at)
        deal = services.move_deal(self.user, deal.pk, self.stage("Muzokara").pk)
        self.assertIsNone(deal.closed_at)

    def test_reorder_in_won_column_keeps_close_date(self):
        old = self.ago(days=20)
        first, second = self.deal(1, "Yutildi", closed_at=old, position=0), self.deal(2, "Yutildi", position=1)
        services.move_deal(self.user, second.pk, second.stage_id, before_id=first.pk)
        services.move_deal(self.user, first.pk, first.stage_id)
        first.refresh_from_db()
        self.assertEqual(first.closed_at, old)

    def test_move_before_card(self):
        a, b, c = (self.deal(i, "Muzokara", position=i) for i in range(3))
        moved = self.deal(9)
        services.move_deal(self.user, moved.pk, b.stage_id, before_id=b.pk)
        column = next(x for x in services.deal_board(self.user) if x["stage"].name == "Muzokara")
        self.assertEqual([deal.pk for deal in column["deals"]], [a.pk, moved.pk, b.pk, c.pk])
        self.assertEqual(column["total"], 12)

    def test_save_contact_reuses_company(self):
        Company.objects.create(owner=self.user, name="Registon")
        Company.objects.create(owner=self.other, name="Humo")
        services.save_contact(self.user, self.contact, " registon ")
        self.assertEqual(self.contact.company.name, "Registon")
        services.save_contact(self.user, self.contact, "Humo")
        self.assertEqual(self.contact.company.owner, self.user)

    def test_search_accepts_plain_apostrophe(self):
        self.assertEqual(list(services.contact_list(self.user, "jasur to'x")), [self.contact])


class FileTests(CrmTestCase):
    def upload(self, name="a.txt", data=b"salom"):
        return services.store_file(self.user, SimpleUploadedFile(name, data))

    def test_store_and_summary(self):
        self.upload("rasm.PNG", b"\x89PNG\r\n\x1a\n" + b"0" * 92)
        summary = services.storage_summary(self.user)
        self.assertEqual(summary["used"], 100)
        self.assertEqual({s["key"]: s["count"] for s in summary["segments"]}["image"], 1)

    def test_rejects_bad_files(self):
        for name, data in [("virus.exe", b"x"), ("page.html", b"<script>"), ("fake.pdf", b"<html>"),
                           ("bin.txt", b"a\x00b"), ("noext", b"x")]:
            with self.subTest(name), self.assertRaises(ValidationError):
                self.upload(name, data)
        self.assertFalse(File.objects.exists())

    @override_settings(CRM_MAX_UPLOAD_BYTES=4)
    def test_rejects_large_file(self):
        with self.assertRaises(ValidationError):
            self.upload()

    @override_settings(CRM_STORAGE_QUOTA_BYTES=8)
    def test_rejects_over_quota(self):
        self.upload()
        with self.assertRaises(ValidationError):
            self.upload("b.txt")

    def test_delete_removes_from_disk(self):
        item = self.upload()
        storage, name = item.upload.storage, item.upload.name
        self.assertTrue(storage.exists(name))
        with self.captureOnCommitCallbacks(execute=True):
            item.delete()
        self.assertFalse(storage.exists(name))


class MessageTests(CrmTestCase):
    def test_read_marks_only_incoming(self):
        conversation = services.start_conversation(self.user, self.contact)
        Message.objects.create(conversation=conversation, direction="in", body="Salom")
        self.assertEqual(services.badge_counts(self.user)["unread_messages"], 1)
        self.assertEqual(services.conversation_list(self.user)[0].unread, 1)
        self.assertEqual(len(services.read_messages(conversation)), 1)
        self.assertEqual(services.badge_counts(self.user)["unread_messages"], 0)

    def test_send_rejects_empty(self):
        conversation = services.start_conversation(self.user, self.contact)
        with self.assertRaises(ValidationError):
            services.send_message(conversation, "   ")
        with self.assertRaises(ValidationError):
            services.send_message(conversation, "x" * 4001)

    def test_cannot_start_with_foreign_contact(self):
        with self.assertRaises(ValidationError):
            services.start_conversation(self.user, self.foreign_contact)

    def test_hot_leads_and_contacts_are_private(self):
        Contact.objects.update(temperature="hot")
        self.assertEqual([lead.pk for lead in services.hot_leads(self.user)], [self.contact.pk])
        self.assertEqual([c.pk for c in services.global_search(self.user, "begona")["contacts"]], [])
