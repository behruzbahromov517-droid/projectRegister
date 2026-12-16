# TABRIK AI

Professional, multilingual (Uzbek, Russian, English) Telegram greeting bot with 11 fixed categories, personal text generation, greeting-card images, optional AI speech, FFmpeg video, public e-cards, reminders, favorites/history, Telegram Payments, and admin commands.

> AI and speech are adapters, not magic credentials: without an `AI_API_KEY` the bot deliberately uses a local text template and labels that provider as `local-template`. Speech requires a working OpenAI-compatible audio API. No API keys are included. Premium checkout requires a real provider token and successful Telegram payment event. Generated video currently has no soundtrack unless you later configure a licensed audio workflow; it is not misrepresented as music-enabled.

## Features and current boundaries

- Exactly 11 immutable categories are defined in `app/categories.py`.
- Text, image, audio, video, and responsive e-card output choices. Image uses Pillow; video uses FFmpeg and runs asynchronously outside the event loop.
- Text can use an OpenAI-compatible Chat Completions endpoint. Speech uses an OpenAI-compatible speech endpoint. Configure provider/model support and costs with your provider.
- PostgreSQL in Docker; SQLite is the no-infrastructure default for development/tests.
- Favorites, history, profile, important date reminders (Asia/Tashkent default), admin stats/search/blocking and manual premium support.
- Payment activation validates invoice payload, amount, currency, Telegram payment event, and unique charge ID before enabling Premium.
- Rate limiting, escaped e-card HTML, randomized share tokens, environment-based secrets, async SQLAlchemy.

## Requirements

- Python 3.12+
- Telegram bot token from @BotFather
- For AI-generated text: an API key from a compatible provider. TTS defaults to keyless online Edge neural voices; it needs internet access. You can instead select the OpenAI-compatible TTS provider and use an API key.
- FFmpeg on PATH for video (Docker image includes it)
- PostgreSQL/Redis are optional for local SQLite/memory use; Docker Compose provisions them.

## Windows PowerShell quick start

1. Copy `.env.example` to `.env` and set `BOT_TOKEN`. Do not commit `.env`.
2. In PowerShell from the project root:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   Copy-Item .env.example .env
   python -m pip install --upgrade pip
   pip install -e ".[dev]"
   ```

3. Edit `.env` and set `BOT_TOKEN`. The provided defaults use SQLite and in-memory FSM storage, so no database/Redis server is needed for a first run. Add `AI_API_KEY` and desired model for real AI/TTS. For the actual Premium payment flow, configure a provider token/currency/price issued for your Telegram Payments provider.
4. Run `python -m app.main`. In a second terminal run tests with `pytest`.

PowerShell script activation may be restricted by your machine policy. If so, use `.venv\Scripts\python.exe -m pip ...` and `.venv\Scripts\python.exe -m app.main` instead; don't weaken system policy globally.

## Linux/macOS quick start

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e '.[dev]'
cp .env.example .env
# edit .env and set BOT_TOKEN
python -m app.main
pytest
```

For video on a host install FFmpeg through the OS package manager and verify `ffmpeg` is on PATH.

## PostgreSQL, Redis, Docker

Set `BOT_TOKEN` (and optional keys) in `.env`, then run `docker compose up --build -d`. Compose starts PostgreSQL, Redis, and the bot. It uses a clearly development-only default database password; set `POSTGRES_PASSWORD` to a strong secret in production and update deployment secret handling. Persistent data is in named database volumes and `./data` for media. Expose the web port only when public e-cards are configured.

Run Alembic migrations before deploying schema changes:

```powershell
# PowerShell
.\.venv\Scripts\alembic.exe upgrade head
```

```bash
# Linux/macOS
.venv/bin/alembic upgrade head
```

The bot calls `create_all` on startup by default as a convenience for a fresh local database. For production, apply Alembic migrations during release and set `AUTO_CREATE_SCHEMA=false`; maintain reviewed migrations.

## Configuration

Copy `.env.example` to `.env`. Important settings:

- `BOT_TOKEN`: required; create via Telegram's @BotFather.
- `ADMIN_IDS`: comma-separated numeric Telegram IDs, e.g. `123456,789012`.
- `DATABASE_URL`: SQLAlchemy async URL. PostgreSQL uses `postgresql+asyncpg://...`; local SQLite uses `sqlite+aiosqlite:///./data/tabrik.db`.
- `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL`: OpenAI-compatible text provider. Empty key enables explicitly non-AI local templates.
- `TTS_PROVIDER=edge`: default keyless online speech for Uzbek (Madina/Sardor), Russian (Svetlana/Dmitry), and English voices. It requires internet and depends on Microsoft's online Edge TTS service; availability and terms can change. Set `TTS_PROVIDER=openai` to use the OpenAI-compatible speech endpoint, which requires `AI_API_KEY`; configure `TTS_MODEL` and `TTS_VOICE`. TTS is Premium-gated.
- `PAYMENT_PROVIDER_TOKEN`, `PREMIUM_PRICE_MINOR`, `PREMIUM_CURRENCY`, `PREMIUM_DAYS`: real provider configuration; verify currency/amount with provider. Do not manually mark a payment as paid.
- `PUBLIC_BASE_URL`: externally reachable HTTPS origin for e-card links. The FastAPI route is served on `WEB_HOST:WEB_PORT` when set. Put it behind HTTPS reverse proxy in production.
- `REDIS_URL`: optional Redis FSM storage. Without it, FSM is in-process memory.
- `TIMEZONE`: defaults to Asia/Tashkent.

Never paste bot/provider credentials in chat or source code. Revoke and replace any secret accidentally exposed.

## Bot interactions

Use `/start`, choose **🎉 Tabrik yaratish**, select one of the 11 categories, answer the personalized questions, choose style/language/output, then use the action buttons. Use `/cancel` to stop a flow. Menu options show favorites/history and profile, manage reminders, and choose interface language. Audio/video are Premium-gated. Admins can use `/admin`, `/user ID`, `/block ID`, `/unblock ID`, `/premium ID`, `/setlimit N`, `/setprice AMOUNT CURRENCY DAYS`, `/prompt category`, `/setprompt category | text`, and `/broadcast text`; access is limited to `ADMIN_IDS`.

The reminder worker checks every minute in the configured timezone and sends reminders at the selected local time and chosen number of days before the date. Important dates recur annually. This basic scheduler is process-local; run one bot replica or move scheduling to a distributed task queue before horizontal scaling.

## Database and migrations

SQLAlchemy models cover users, the 11 category records, greetings/media metadata, favorites, important dates, reminder delivery log, AI usage, payments, and admin actions. Foreign keys and indexes protect ownership and lookups. First-run startup creates tables and seeds categories; Alembic has an initial migration. Tests use pure service tests and mock/exercise local adapters without requiring external API credentials.

## Test and lint

```bash
pytest
ruff check app tests
```

No network provider calls are needed for unit tests. For production integration testing, use a test bot, provider sandbox, test database, and mocked or sandbox payment provider.

## Deployment checklist

- Set strong unique secrets in your hosting secret manager; never use compose defaults.
- Use managed PostgreSQL/Redis with TLS/backups and run Alembic migrations as a release step.
- Set a stable HTTPS `PUBLIC_BASE_URL`, expose the FastAPI port behind a reverse proxy, and restrict inbound access.
- Configure bot polling or webhook deliberately, provider quotas/cost alerts, FFmpeg resource limits, log retention, backups, and monitoring.
- Confirm payment currency/amount/provider terms; test successful, failed, duplicate, and refund cases in the provider sandbox.
- Obtain licenses for any music assets before adding a soundtrack.

## Architecture

`app/handlers` contains Telegram UI flows; `app/services` contains provider and media adapters; `app/models.py` and `app/db.py` own persistence; `app/web.py` serves e-cards; `app/main.py` wires bot, database, scheduler, and public web server. Provider keys are intentionally not fabricated or embedded.
