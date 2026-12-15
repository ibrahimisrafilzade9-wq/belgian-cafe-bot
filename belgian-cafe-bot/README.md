# BELGIAN Cafe Bot ☕

Kafe üçün **AI Telegram köməkçisi** və **adminə gündəlik işi avtomatlaşdıran Telegram botu**.
Müştəri botla yazışıb menyunu soruşur, özünlə apar sifarişi verir, masa rezerv edir. Admin isə
bütün bunları Telegram-da **düymələrlə** idarə edir, kompüterə baxmaq lazım deyil.

> Bot adları: müştəri botu `@...........` · admin botu `@...........` *(təqdimatdan əvvəl doldur)*

## Problem və həll

Kafe sahibi gün ərzində eyni sualları cavablandırır (menyu, ünvan, iş saatı), sifarişləri və
rezervasiyaları dəftərə/mesajlara yazır, stokda olmayan məhsulu müştəriyə deməyi unudur.
Bu layihə həmin işləri avtomatlaşdırır:

| Əvvəl | İndi |
|---|---|
| Hər suala əl ilə cavab | AI bot menyu, ünvan, qiymət, allergen suallarını özü cavablayır |
| Sifariş mesajlarda itir | Sifariş bazaya yazılır, **adminə dərhal Telegram bildirişi** gəlir |
| Sifariş hazır olanda müştəriyə yazmaq | Admin "✅ Tamamlandı" düyməsini basır, **müştəriyə avtomatik xəbər** gedir |
| Stok dəyişəndə botu əl ilə xəbərdar etmək | Admin botda məhsulu "stokda yoxdur" edir, AI dərhal bilir |
| Günün sonu hesablama | Hər gün 22:00-da **gündəlik hesabat** Telegram-a gəlir |

## Xüsusiyyətlər

- **Müştəri botu (AI):** OpenAI ilə söhbət, sifariş və rezervasiya qəbulu, stok yoxlaması, qiymətin bazadan hesablanması (model qiyməti uydura bilməz), canlı adminə ötürmə.
- **Admin botu (düymələrlə):** 📋 sifarişlər · 🪑 rezervasiyalar · ☕ stok · 📊 hesabat · 🤖 botu aç/bağla. Yeni sifariş/rezervasiya gələndə düymələrlə bildiriş.
- **Canlı admin rejimi:** admin müştəri mesajına Telegram-da *reply* edir, cavab müştəriyə gedir.
- **Masaüstü panel (əlavə):** C# WinForms ilə eyni sistemi kompüterdən idarə etmək (`desktop-admin/`).
- **Etibarlılıq:** hər xətada bot düşmür, task-lar avtomatik yenidən başlayır; Docker `restart: unless-stopped`.

## Texnologiyalar

Python 3.12 · FastAPI · httpx (Telegram Bot API, long polling) · OpenAI API (`gpt-4o-mini`) ·
Supabase (Postgres) · Docker / docker-compose · GitHub Actions · C# WinForms (əlavə)

## Arxitektura

![Arxitektura](docs/architecture.png)

```mermaid
flowchart LR
  C[Müştəri - Telegram] <--> TG[Telegram Bot API]
  A[Admin - Telegram] <--> TG
  subgraph VM[Ubuntu VM]
    subgraph D[Docker: belgian-cafe-bot]
      CB[Müştəri botu]
      AB[Admin botu]
      N[Notifier]
      API[FastAPI /api]
    end
  end
  TG <-->|long polling| CB
  TG <-->|long polling| AB
  CB -->|chat completions| OAI[OpenAI API]
  CB <--> SB[(Supabase Postgres)]
  AB <--> SB
  N <--> SB
  N -->|bildiriş / hesabat| TG
  W[Windows C# panel] -->|HTTP + X-API-Key| API
  API <--> SB
  GH[GitHub Actions] -->|SSH deploy| VM
```

**Proqramı nə işə salır?** Docker konteyneri açılanda `uvicorn` FastAPI-ni başladır; `lifespan`
funksiyası arxa planda 4 task qaldırır: müştəri botu, admin botu, yeni qeyd izləyicisi (hər 10 san),
gündəlik hesabat. Hər task `supervise()` içindədir: xəta olsa 5 saniyə sonra yenidən başlayır.
VM restart olanda Docker xidməti özü qalxır, `restart: unless-stopped` konteyneri qaldırır.

**API-lər:** Telegram Bot API, OpenAI Chat Completions (tool calling), Supabase (REST/PostgREST).
**Nəticə hara gedir:** müştəriyə cavab → müştəri botu; bildirişlər və hesabat → admin botu.

## Qovluq strukturu

```
app/
  main.py           giriş nöqtəsi, task-ların qaldırılması, /health
  config.py         .env-dən ayarlar
  customer_bot.py   AI müştəri botu (OpenAI tool calling)
  admin_bot.py      admin botu (düymələr, icazə yoxlaması)
  notifier.py       yeni sifariş bildirişi + gündəlik hesabat
  actions.py        status dəyişimi + müştəriyə avtomatik mesaj
  dashboard_api.py  masaüstü panel üçün REST API (X-API-Key)
  db.py             Supabase əməliyyatları
  telegram_api.py   Telegram sorğuları + polling
  logic.py          sifariş yoxlaması, məhsul axtarışı (testlənir)
  views.py          admin bot mətnləri və düymələri
tests/              pytest testləri
docs/               arxitektura diaqramı, schema.sql
desktop-admin/      C# WinForms paneli (əlavə)
Dockerfile · docker-compose.yml · .env.example · .github/workflows/ci.yml
```

## Ubuntu VM-də işə salmaq

```bash
# 1) Docker quraşdır
sudo apt update && sudo apt install -y git curl
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER     # sonra çıxıb yenidən daxil ol
sudo systemctl enable --now docker   # VM restart olanda Docker özü qalxsın

# 2) Layihəni götür
git clone https://github.com/<istifadəçi>/belgian-cafe-bot.git
cd belgian-cafe-bot

# 3) Sirləri yaz (Git-də yoxdur)
cp .env.example .env
nano .env

# 4) Başlat
docker compose up -d --build
docker compose logs -f            # "Başladı: müştəri botu, admin botu, ..." görməlisən
```

**Əvvəlcədən lazım olanlar**

1. Supabase-də cədvəllər (`docs/schema.sql`) və `businesses` cədvəlində müştəri botunun tokeni (`telegram_bot_token`).
2. **Admin botu:** Telegram-da `@BotFather` → `/newbot`. Tokeni `ADMIN_BOT_TOKEN`-ə yaz.
3. **Admin ID-lər:** admin `@userinfobot`-a yazıb ID-ni öyrənir, `ADMIN_TELEGRAM_IDS`-ə yazılır.
4. Admin botuna `/start` yaz: düymələr çıxacaq.

**Yoxlama:** `docker ps` (status `healthy`), `curl localhost:8000/health`, sonra `sudo reboot`: VM qalxandan sonra `docker ps`-də konteyner özü işləməlidir.

> Eyni tokenlərlə botu həm kompüterdə, həm VM-də eyni anda işlətmə (Telegram `409 Conflict` verir). Köhnə webhook/ngrok istifadə etmisənsə, bağla: kod `deleteWebhook` çağırır.

## Mühit dəyişənləri

| Ad | Nə üçün |
|---|---|
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | Baza (service_role açarı, anon yox) |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | AI cavablar |
| `BUSINESS_ID` | Hansı məkan üçün işləyir |
| `ADMIN_BOT_TOKEN`, `ADMIN_TELEGRAM_IDS` | Admin botu və icazəli ID-lər |
| `ADMIN_API_KEY` | Masaüstü panelin API açarı |
| `DAILY_SUMMARY_TIME`, `TZ_NAME` | Hesabat saatı və saat qurşağı |
| `NOTIFY_INTERVAL_SECONDS`, `RATE_LIMIT_PER_MINUTE` | Bildiriş tezliyi, müştəri limiti |
| `API_BIND` | API-nin dinlədiyi ünvan (default `127.0.0.1`) |

## Təhlükəsizlik

- `.env` Git-ə düşmür (`.gitignore`), repoda yalnız `.env.example` var.
- **Admin botu yalnız `ADMIN_TELEGRAM_IDS`-dəki ID-lərə cavab verir**, başqalarına cavab yoxdur (loga yazılır). Düymə (callback) əməliyyatları da eyni yoxlamadan keçir.
- Müştəri botu ictimaidir (kafe müştəriləri üçün), amma yalnız şəxsi söhbətlərdə işləyir, hər müştəriyə dəqiqədə limit var, qiymət və stok bazadan yoxlanır, admin əməliyyatları ona açıq deyil.
- REST API hər sorğuda `X-API-Key` tələb edir, `/docs` söndürülüb, port default olaraq yalnız `127.0.0.1`-ə bağlıdır. Cavabda Telegram tokeni göndərilmir.
- Konteyner `root` olmayan istifadəçi ilə işləyir. Loglarda token yazılmır.
- Bot xəta görəndə düşmür: hər yeniləmə `try/except` içindədir, task-lar `supervise()` ilə yenidən başlayır.

## CI/CD

`.github/workflows/ci.yml`: hər push-da sintaksis yoxlaması, `pytest`, `docker build`. `main`-ə push olanda və testlər keçəndə VM-ə SSH ilə qoşulub `git pull && docker compose up -d --build` edir.
Repo → Settings → Secrets: `VM_HOST`, `VM_USER`, `VM_SSH_KEY`.

## Masaüstü panel (əlavə)

`desktop-admin/CafeAdmin.sln` Visual Studio-da açılır. API açarı kodda yazılmır: `CAFE_API_KEY` mühit dəyişəni
və ya exe-nin yanında `apikey.txt`. Backend ünvanı üçün `CAFE_API_URL` (VM-də API yalnız `127.0.0.1`-dədir, SSH tunel: `ssh -L 8000:127.0.0.1:8000 user@vm`).

## Testlər

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q
```

## Kim nə edib

| Üzv | İş |
|---|---|
| *(ad)* | *(məs: müştəri botu, OpenAI alətləri)* |
| *(ad)* | *(məs: admin botu, Docker, VM)* |
| *(ad)* | *(məs: CI/CD, README, təqdimat)* |

## Çətinliklər və öyrəndiklərimiz

- **Stok dəyişəndə bot köhnə cavabı təkrarlayırdı.** Səbəb: söhbət tarixçəsində botun öz "stokda yoxdur" cavabı qalırdı. Həll: bu cavabları modelə göndərilən tarixçədən çıxarmaq və cari stok siyahısını promptda göstərmək.
- **Bazada id-lər UUID-dir.** Backend-də `int` yazmışdıq, düymələr 422 verirdi; hamısını `str` etdik.
- **Webhook əvəzinə long polling.** Webhook üçün ictimai HTTPS ünvan (ngrok) lazım idi. Polling ilə VM-də əlavə domen olmadan işləyir.
- **Modelin qiymət hesablamasına etibar etmədik.** Qiymət bazadan hesablanır.
