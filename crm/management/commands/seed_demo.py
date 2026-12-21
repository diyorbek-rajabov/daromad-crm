import random
from datetime import datetime, time, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from crm import demo_files, services
from crm.models import (
    Call, Company, Contact, Conversation, Deal, File, Folder, Message, Profile, Stage, Task, TeamMember,
)

DEFAULT_PASSWORD = "Demo-Savdo2026"

COMPANIES = [
    ("Registon Mebel", "Mebel", "Samarqand"), ("Oqtepa Logistika", "Logistika", "Toshkent"),
    ("Zarafshon Tekstil", "To‘qimachilik", "Buxoro"), ("Chorsu Market", "Chakana savdo", "Toshkent"),
    ("Silk Road Travel", "Turizm", "Xiva"), ("Humo Qurilish", "Qurilish", "Toshkent"),
    ("Farg‘ona Agro", "Qishloq xo‘jaligi", "Farg‘ona"), ("Sharq Dizayn Studiyasi", "Interyer dizayni", "Toshkent"),
    ("Nurafshon Klinika", "Tibbiyot", "Nurafshon"), ("Andijon Avto Servis", "Avtomobil", "Andijon"),
    ("Navro‘z Restoran", "Umumiy ovqatlanish", "Namangan"), ("Lola Kosmetika", "Go‘zallik", "Toshkent"),
]
PEOPLE = [
    ("Dilnoza", "Karimova"), ("Jasur", "Rahimov"), ("Malika", "Yusupova"), ("Bobur", "Aliyev"),
    ("Nigora", "To‘xtayeva"), ("Sherzod", "Ismoilov"), ("Gulnora", "Saidova"), ("Otabek", "Normatov"),
    ("Zilola", "Ergasheva"), ("Aziz", "Qodirov"), ("Kamola", "Mirzayeva"), ("Ulug‘bek", "Hasanov"),
    ("Sevara", "Abdullayeva"), ("Farrux", "Tursunov"), ("Madina", "Olimova"), ("Doston", "Xoliqov"),
    ("Shahnoza", "Nazarova"), ("Islom", "Jo‘rayev"), ("Feruza", "Sobirova"), ("Temur", "Usmonov"),
    ("Barno", "Hakimova"), ("Rustam", "Yo‘ldoshev"), ("Laylo", "Sattorova"), ("Akmal", "Bekmurodov"),
    ("Nodira", "Umarova"), ("Sanjar", "G‘ulomov"),
]
POSITIONS = ["Direktor", "Xaridlar menejeri", "Moliya direktori", "Marketing rahbari", "Ofis menejeri", "Ta’sischi"]
TEAM = [("Kamron Yusupov", "Katta menejer"), ("Sabina Rustamova", "Savdo menejeri"),
        ("Elyor Mahmudov", "Savdo menejeri"), ("Mohira Azimova", "Kichik menejer")]
PRODUCTS = ["Ofis mebeli to‘plami", "Yillik xizmat shartnomasi", "CRM joriy etish", "Showroom jihozlari",
            "Yetkazib berish paketi", "Brending loyihasi", "Oshxona jihozlari", "Yoritish tizimi",
            "Konferens-zal jihozi", "Ombor avtomatizatsiyasi", "Qabulxona dizayni", "Texnik qo‘llab-quvvatlash"]
CHATS = [
    [("in", "Assalomu alaykum! Taklifingizni ko‘rib chiqdik."), ("out", "Vaalaykum assalom! Qanday savollaringiz bor?"),
     ("in", "Yetkazib berish narxga kiradimi?"), ("out", "Ha, Toshkent bo‘ylab bepul. Viloyatlarga alohida hisoblaymiz."),
     ("in", "Juda yaxshi. Unda shartnoma loyihasini yuboring.")],
    [("out", "Assalomu alaykum! Uchrashuv vaqtini tasdiqlab bera olasizmi?"), ("in", "Ha, payshanba kuni 15:00 da qulay."),
     ("out", "Ajoyib, taqvimga qo‘shdim. Manzilni ham yuboraman.")],
    [("in", "Narx bo‘yicha chegirma bormi? Hajm katta bo‘ladi."), ("out", "10 tadan ortiq buyurtmaga 7% chegirma beramiz."),
     ("in", "Tushunarli, rahbariyat bilan maslahatlashaman."), ("in", "Ma’qul bo‘ldi! Hisob-fakturani kutamiz.")],
    [("out", "Namuna yetib bordimi?"), ("in", "Ha, sifati juda yaxshi ekan. Rahmat!"),
     ("out", "Xursandmiz! Buyurtma hajmini kelishib olsak bo‘ladi.")],
    [("in", "Montaj necha kun davom etadi?"), ("out", "Odatda 3-4 ish kuni. Dam olish kunlari ham ishlay olamiz."),
     ("in", "Shanba kuni boshlasa bo‘ladimi?")],
    [("out", "Yangi yil oldidan maxsus taklifimiz bor, yuboraymi?"), ("in", "Albatta, kutaman.")],
    [("in", "To‘lovni ikki qismga bo‘lsa bo‘ladimi?"), ("out", "Ha, 50/50 sxema bo‘yicha ishlaymiz."), ("in", "Kelishdik.")],
]


class Command(BaseCommand):
    help = "Realistik demo ma'lumotlar bilan foydalanuvchi yaratadi"

    def add_arguments(self, parser):
        parser.add_argument("--email", default="demo@crm.uz")
        parser.add_argument("--password", help=f"Berilmasa, ishlab chiqish rejimida {DEFAULT_PASSWORD}")
        parser.add_argument("--reset", action="store_true",
                            help="Shu foydalanuvchi mavjud bo'lsa, BARCHA ma'lumotini o'chirib qayta yaratadi")

    def handle(self, *args, email, password, reset, **options):
        email = email.lower()
        if not password:
            if not settings.DEBUG:
                raise CommandError("DEBUG o'chiq: hammaga ma'lum parol ishlatilmaydi. --password bering.")
            password = DEFAULT_PASSWORD
        try:
            validate_password(password)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error

        User = get_user_model()
        with transaction.atomic():
            existing = User.objects.filter(username=email).first()
            if existing:
                if not reset:
                    raise CommandError(f"{email} allaqachon mavjud. Qayta yaratish uchun --reset qo'shing.")
                if existing.is_staff:
                    raise CommandError("Admin hisobi o'chirilmaydi. Boshqa --email tanlang.")
                Deal.objects.for_user(existing).delete()  # Stage PROTECT: avval bitimlar
                existing.delete()
            user = services.create_account(name="Diyorbek Rajabov", email=email, password=password)
            Seeder(user).run()
        self.stdout.write(self.style.SUCCESS(f"Tayyor! Email: {email}  Parol: {password}"))


class Seeder:
    def __init__(self, user):
        self.user = user
        self.rng = random.Random(42)
        self.now = timezone.now()
        self.today = timezone.localdate()

    def at(self, days, hour, minute=0):
        return timezone.make_aware(datetime.combine(self.today + timedelta(days=days), time(hour, minute)))

    def run(self):
        Profile.objects.filter(user=self.user).update(quarter_target=150000)
        self.team = [TeamMember.objects.get(owner=self.user)] + [
            TeamMember.objects.create(owner=self.user, name=name, role=role) for name, role in TEAM
        ]
        self.contacts()
        self.deals()
        self.tasks()
        self.calls()
        self.messages()
        self.files()

    def contacts(self):
        companies = [
            Company.objects.create(owner=self.user, name=name, industry=industry, city=city)
            for name, industry, city in COMPANIES
        ]
        self.people = []
        for index, (first, last) in enumerate(PEOPLE):
            company = companies[index % len(companies)]
            latin = f"{first}.{last}".lower().replace("‘", "").replace("’", "")
            self.people.append(Contact.objects.create(
                owner=self.user, first_name=first, last_name=last, company=company,
                email=f"{latin}@example.com", position=self.rng.choice(POSITIONS),
                phone=f"+998 90 {self.rng.randrange(100, 999)} {self.rng.randrange(10, 99)} {self.rng.randrange(10, 99)}",
                status=["lead", "customer", "customer", "lead", "lead", "inactive"][index % 6],
                temperature=["hot", "warm", "cold", "hot", "warm", "cold"][index % 6],
            ))

    def deals(self):
        stages = list(Stage.objects.for_user(self.user).order_by("order"))
        counts = [6, 5, 5, 4, 14, 4]
        start, _ = services.quarter_dates(self.today)
        days_in = (self.today - start).days
        previous_start = services.quarter_dates(start - timedelta(days=1))[0]
        number = 0
        for stage, amount_of_deals in zip(stages, counts):
            for position in range(amount_of_deals):
                contact = self.people[(number * 5) % len(self.people)]
                closed_at = None
                if stage.kind != Stage.Kind.OPEN:
                    if stage.kind == Stage.Kind.WON and position >= 10:  # o'tgan chorak
                        closed_at = services.start_of_day(previous_start) + timedelta(days=self.rng.randrange(5, 80), hours=11)
                    else:
                        closed_at = min(self.at(-self.rng.randrange(days_in + 1), 9), self.now)
                Deal.objects.create(
                    owner=self.user, title=PRODUCTS[number % len(PRODUCTS)], stage=stage, contact=contact,
                    company=contact.company, assignee=self.team[(number + position) % len(self.team)],
                    amount=self.rng.randrange(28, 190) * 100, position=position, closed_at=closed_at,
                    expected_close=self.today + timedelta(days=self.rng.randrange(-3, 40)) if closed_at is None else None,
                    created_at=(closed_at or self.now) - timedelta(days=self.rng.randrange(3, 30)),
                )
                number += 1

    def tasks(self):
        plan = [
            ("Haftalik savdo hisobotini tayyorlash", "task", 0, 9, 0, True, None),
            ("Savdo jamoasi bilan yig‘ilish", "meeting", 0, 10, 0, True, None),
            ("Shartnoma loyihasini tekshirish", "task", 0, 11, 30, True, 0),
            ("Showroom taqdimoti", "meeting", 0, 15, 0, False, 3),
            ("Narxlar ro‘yxatini yangilash", "task", 0, 17, 30, False, None),
            ("Taklif bo‘yicha javobini so‘rash", "follow_up", -1, 16, 0, False, 6),
            ("Namuna haqida fikrini bilish", "follow_up", 0, 18, 0, False, 9),
            ("Shartnoma imzosini eslatish", "follow_up", 1, 10, 0, False, 12),
            ("Yangi katalogni yuborish", "follow_up", 2, 11, 0, False, 15),
            ("Chegirma shartlarini kelishish", "follow_up", 3, 14, 30, False, 18),
            ("Ombor qoldig‘ini solishtirish", "task", 1, 9, 30, False, None),
            ("Mijoz ofisiga tashrif", "meeting", 2, 13, 0, False, 7),
            ("Kelasi oy rejasini tuzish", "task", 3, 16, 0, False, None),
            ("Oylik natijalar muhokamasi", "meeting", -2, 11, 0, True, None),
        ]
        for title, kind, days, hour, minute, is_done, person in plan:
            due = self.at(days, hour, minute)
            Task.objects.create(
                owner=self.user, title=title, kind=kind, due_at=due, is_done=is_done,
                completed_at=min(due, self.now) if is_done else None,
                contact=self.people[person] if person is not None else None,
            )

    def calls(self):
        for days, hour, minute, person, note in [
            (0, 16, 0, 0, "Shartnoma shartlari"), (0, 18, 30, 3, "Narxni kelishish"),
            (1, 11, 0, 6, "Taqdimotdan keyingi suhbat"), (2, 15, 0, 9, "Yetkazib berish sanasi"),
            (3, 10, 30, 13, "Yangi buyurtma"),
        ]:
            Call.objects.create(owner=self.user, contact=self.people[person], status="scheduled",
                                starts_at=self.at(days, hour, minute), note=note)
        for days_ago in range(1, 15):
            for _ in range(self.rng.randrange(1, 5)):
                missed = self.rng.random() < 0.2
                Call.objects.create(
                    owner=self.user, contact=self.rng.choice(self.people),
                    direction=self.rng.choice(["in", "out"]), status="missed" if missed else "completed",
                    starts_at=self.at(-days_ago, self.rng.randrange(9, 18), self.rng.randrange(60)),
                    duration_seconds=0 if missed else self.rng.randrange(60, 1500),
                )

    def messages(self):
        for index, chat in enumerate(CHATS):
            contact = self.people[index * 3]
            conversation = Conversation.objects.create(owner=self.user, contact=contact)
            moment = self.now - timedelta(hours=1 + index * 9)
            unread_from = len(chat) - 1 if index in (0, 2, 4) else len(chat)
            Message.objects.bulk_create(
                Message(
                    conversation=conversation, direction=direction, body=body, is_read=position < unread_from,
                    created_at=moment - timedelta(minutes=7 * (len(chat) - position)),
                )
                for position, (direction, body) in enumerate(chat)
            )

    def files(self):
        folders = {
            name: Folder.objects.create(owner=self.user, name=name)
            for name in ["Shartnomalar", "Takliflar", "Rasmlar", "Hisobotlar"]
        }
        rows = [[p.full_name, p.company.name, p.email] for p in self.people]
        deals = [[d.title, d.company.name, d.amount] for d in Deal.objects.for_user(self.user).select_related("company")]
        invoice = demo_files.csv(["Bitim", "Kompaniya", "Summa USD"], deals)
        items = [
            ("Registon Mebel shartnomasi.pdf", "Shartnomalar", demo_files.pdf("Shartnoma", ["Registon Mebel", "Demo hujjat"], 5200)),
            ("Humo Qurilish shartnomasi.pdf", "Shartnomalar", demo_files.pdf("Shartnoma", ["Humo Qurilish", "Demo hujjat"], 3900)),
            ("Tijorat taklifi.docx", "Takliflar", demo_files.docx(["Tijorat taklifi", "Bu demo hujjat."])),
            ("Yangi yil taklifi.pdf", "Takliflar", demo_files.pdf("Maxsus taklif", ["Yangi yil chegirmalari"], 2600)),
            ("Showroom 1.png", "Rasmlar", demo_files.png(1)),
            ("Showroom 2.png", "Rasmlar", demo_files.png(2)),
            ("Katalog muqovasi.png", "Rasmlar", demo_files.png(3)),
            ("Mijozlar ro‘yxati.csv", "Hisobotlar", demo_files.csv(["Ism", "Kompaniya", "Email"], rows)),
            ("Choraklik savdo.csv", "Hisobotlar", invoice),
            ("Uchrashuv qaydlari.txt", None, "Showroom taqdimoti bo‘yicha qaydlar.\n".encode()),
            ("Hisobotlar arxivi.zip", None, demo_files.archive({"savdo.csv": invoice, "skaner.bin": self.rng.randbytes(4_000_000)})),
        ]
        for index, (name, folder, data) in enumerate(items):
            item = services.store_file(self.user, ContentFile(data, name=name), folders.get(folder))
            File.objects.filter(pk=item.pk).update(created_at=self.now - timedelta(days=index, hours=index))
