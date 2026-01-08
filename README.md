Subject: README.md

# FNET00 – V2Ray Aggregator & Telegram Bot

این پروژه یک سیستم کامل **جمع‌آوری، فیلتر، مدیریت و انتشار خودکار کانفیگ‌های V2Ray** است که شامل دو بخش اصلی می‌باشد:

---

## 📦 اجزای پروژه

### 1️⃣ Aggregator

سرویسی برای جمع‌آوری کانفیگ‌ها از کانال‌های تلگرام و ارائه خروجی Subscription استاندارد.

**ویژگی‌ها:**

* دریافت کانفیگ از کانال‌های تلگرام (Telethon)
* حذف کانفیگ‌های تکراری بر اساس UUID
* فیلتر کانفیگ‌های نامعتبر
* خروجی `/sub` با پشتیبانی از Base64 و Limit
* دیتابیس SQLite پایدار

---

### 2️⃣ Telegram Bot

ربات تلگرام برای مدیریت کاربران و ارسال خودکار کانفیگ‌ها در کانال.

**امکانات کاربران:**

* منوی فارسی
* تولید لینک Subscription شخصی
* تنظیم Base64 و Limit
* Force Join (عضویت اجباری در کانال)

**ارسال خودکار کانال:**

* ارسال هر 30 دقیقه
* هر پیام شامل 2 تا 5 کانفیگ
* بدون ارسال تکراری
* بدون ارسال گلوله‌ای (کاملاً Throttled)

**پنل ادمین:**

* مشاهده آمار ربات
* تست ارسال پیام
* اجرای دستی Job
* مدیریت کاربران:

  * Ban / Unban
  * لیست کاربران بن‌شده

---

## 🗂 ساختار پروژه

```
project/
├── aggregator/
│   ├── run_step1.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env
│
├── bot/
│   ├── run_bot.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env
│
├── docker-compose.yml
└── README.md
```

---

## ⚙️ متغیرهای محیطی

### Aggregator (.env)

```env
TG_API_ID=YOUR_API_ID
TG_API_HASH=YOUR_API_HASH
TG_CHANNELS=@channel1,@channel2
MAX_ITEMS=1000
FIXED_NAME=📱Telegram | @FNET00
DB_PATH=/data/configs.db
HOST=0.0.0.0
PORT=8000
```

---

### Bot (.env)

```env
BOT_TOKEN=YOUR_BOT_TOKEN
ADMIN_IDS=123456789

FORCE_JOIN_ENABLED=true
FORCE_JOIN_CHAT=@YourChannel

AGG_BASE_URL=http://aggregator:8000

DEFAULT_B64=true
DEFAULT_LIMIT=1000

POST_TARGET_CHAT=@FNET00
POST_EVERY_SECONDS=1800
POST_BATCH_SIZE=5
POST_MIN_BATCH=2
SUB_FETCH_LIMIT=1000

BOT_DB_PATH=/data/bot.db
```

---

## 🐳 راه‌اندازی با Docker

### Dockerfile – Aggregator

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p /data
ENV DB_PATH=/data/configs.db
EXPOSE 8000
CMD ["python", "run_step1.py"]
```

---

### Dockerfile – Bot

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p /data
ENV BOT_DB_PATH=/data/bot.db
CMD ["python", "run_bot.py"]
```

---

### docker-compose.yml

```yaml
services:
  aggregator:
    build: ./aggregator
    env_file: ./aggregator/.env
    ports:
      - "8000:8000"
    volumes:
      - aggregator_data:/data
      - aggregator_session:/app/session.session
      - aggregator_session_journal:/app/session.session-journal
    restart: unless-stopped

  bot:
    build: ./bot
    env_file: ./bot/.env
    depends_on:
      - aggregator
    volumes:
      - bot_data:/data
    restart: unless-stopped

volumes:
  aggregator_data:
  bot_data:
  aggregator_session:
  aggregator_session_journal:
```

---

## 🔐 اولین اجرا (Telethon Login)

```bash
docker compose stop aggregator
docker compose run --rm aggregator
```

پس از وارد کردن شماره، کد و رمز دوم (در صورت وجود):

```bash
docker compose up -d
```

---

## ▶️ اجرا

```bash
docker compose build
docker compose up -d
docker compose logs -f
```

---

## 🧪 تست

```bash
curl "http://localhost:8000/sub?b64=false&limit=5"
```

در تلگرام (ادمین):

```
/start
/admin
/posttest
/jobtest
```

---

## 🚫 .gitignore پیشنهادی

```gitignore
.env
*.db
__pycache__/
*.pyc
post_job.lock
session.session
session.session-journal
```

---

## 📄 License

MIT
