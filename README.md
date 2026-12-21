# Daromad CRM

Savdo jamoasi uchun CRM: bitimlar, kontaktlar, fayllar, qo‘ng‘iroqlar va xabarlar. Mantiq, hisob-kitob va sahifalar serverda (Django), sahifa almashinuvi HTMX orqali ishlaydi.

![Bosh sahifa](docs/bosh-sahifa.png)

![Bitimlar doskasi](docs/bitimlar.png)

## Ishga tushirish

```bash
git clone https://github.com/diyorbek-rajabov/daromad-crm.git
cd daromad-crm
```

Kerak: Python 3.12 yoki yangiroq. Node.js **shart emas**: tayyor CSS loyiha ichida.

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# .env yaratish (SECRET_KEY tasodifiy bo‘ladi). .env allaqachon bo‘lsa, bu qadamni o‘tkazib yuboring
python -c "from django.core.management.utils import get_random_secret_key as k; print(f\"SECRET_KEY='{k()}'\nDEBUG=1\")" > .env

python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Manzil: http://127.0.0.1:8000. Demo hisob: `demo@crm.uz`, parol `Demo-Savdo2026`.

## Foydali buyruqlar

| Buyruq | Vazifasi |
|---|---|
| `python manage.py test` | Barcha testlar |
| `python manage.py seed_demo --reset` | Demo hisobni **o‘chirib**, qaytadan yaratadi |
| `python manage.py seed_demo --email a@b.uz --password ...` | Boshqa email bilan demo hisob |
| `python manage.py createsuperuser` | `/admin/` uchun administrator |
| `npm install && npm run css` | Shablon klasslari o‘zgarsa, Tailwind CSS’ni qayta yig‘ish |

## Sozlamalar (`.env`)

| O‘zgaruvchi | Izoh |
|---|---|
| `SECRET_KEY` | Majburiy |
| `DEBUG` | `1` faqat ishlab chiqishda; berilmasa o‘chiq |
| `ALLOWED_HOSTS` | Vergul bilan, masalan `crm.example.uz` |
| `CSRF_TRUSTED_ORIGINS` | Masalan `https://crm.example.uz` |
| `STORAGE_QUOTA_MB` | Har bir foydalanuvchi uchun joy, standart 100 |
| `HTTPS_ONLY` | Cookie’lar faqat HTTPS orqali; `DEBUG` o‘chiq bo‘lsa standart `1` |

## Tuzilma

```
config/                 sozlamalar va asosiy URL’lar
crm/models.py           modellar
crm/services.py         biznes-mantiq va barcha hisob-kitoblar
crm/views/              har bir sahifa uchun yupqa view’lar
crm/forms.py            formalar, crm/validators.py: parol va fayl tekshiruvi
crm/management/commands/seed_demo.py
crm/tests/              services, ruxsatlar va view testlari
templates/              sahifalar; "_" bilan boshlangani HTMX bo‘lagi
static/js/              boot (yuklash ekrani), motion (sonlar, belgi), password (arqon),
                        kanban (sudrash), app (modal va xabarlar)
assets/app.css          Tailwind manbasi, natijasi static/css/app.css
```

## Bilib qo‘yish kerak

- **Xabarlar** bazada saqlanadi, lekin SMS, Telegram yoki emailga yuborilmaydi. Mijozdan kelgan xabarni sinash uchun `/admin/` da Message yarating (yo‘nalish: “Kelgan”); ochiq suhbatda 4 soniya ichida chiqadi.
- **Raqam terish** paneli faqat ko‘rinish uchun.
- **Fayllar**: 10 MB gacha, turi va mazmuni tekshiriladi, faqat egasi yuklab oladi. Virus tekshiruvi yo‘q.
- **Internetga chiqarish**: `runserver` buning uchun mo‘ljallanmagan. WSGI server (masalan gunicorn), HTTPS, `DEBUG=0`, `collectstatic` va statik fayllarni beradigan nginx kerak. Ko‘p foydalanuvchi bo‘lsa, SQLite o‘rniga PostgreSQL ma’qul. Login urinishlari cheklanmagan, uni proksida yoki alohida paket bilan qo‘shing.

## Uchinchi tomon resurslari

htmx (0BSD), Lucide ikonkalari (ISC), Outfit shrifti (SIL OFL 1.1).
