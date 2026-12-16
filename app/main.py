import asyncio
from contextlib import suppress

import structlog
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from uvicorn import Config, Server

from app.categories import CATEGORIES
from app.config import settings
from app.db import SessionLocal, close_db, init_db
from app.handlers.admin import router as admin_router
from app.handlers.common import router as common_router
from app.handlers.creation import router as creation_router
from app.handlers.dates import router as dates_router
from app.handlers.payments import router as payments_router
from app.logging_config import configure_logging
from app.middleware import RateLimitMiddleware
from app.models import CategoryRecord
from app.services.reminders import send_due_reminders
from app.web import web_app

log = structlog.get_logger()


async def seed_categories() -> None:
    async with SessionLocal() as session:
        for category in CATEGORIES:
            if await session.get(CategoryRecord, category.key) is None:
                session.add(CategoryRecord(key=category.key, title_uz=category.uz, title_ru=category.ru, title_en=category.en))
        await session.commit()


async def run() -> None:
    configure_logging(settings.log_level)
    if not settings.bot_token or settings.bot_token == "replace_me":
        raise RuntimeError("BOT_TOKEN is missing. Copy .env.example to .env and set your Telegram bot token.")
    if settings.auto_create_schema:
        await init_db()
    await seed_categories()
    bot = Bot(settings.bot_token)
    storage = MemoryStorage()
    if settings.redis_url:
        from aiogram.fsm.storage.redis import RedisStorage
        storage = RedisStorage.from_url(settings.redis_url)
    dispatcher = Dispatcher(storage=storage)
    dispatcher.message.middleware(RateLimitMiddleware())
    dispatcher.callback_query.middleware(RateLimitMiddleware(limit=5, interval=1.0))
    # FSM-specific handlers must run before the broad menu text handler.
    dispatcher.include_routers(creation_router, dates_router, payments_router, admin_router, common_router)

    scheduler = AsyncIOScheduler(timezone=settings.timezone)
    scheduler.add_job(send_due_reminders, "cron", minute="*", args=[bot], id="important-date-reminders", replace_existing=True)
    scheduler.start()
    web_server = None
    web_task = None
    if settings.public_base_url:
        web_server = Server(Config(web_app, host=settings.web_host, port=settings.web_port, log_level="warning"))
        web_task = asyncio.create_task(web_server.serve())
    try:
        log.info("bot_started", timezone=settings.timezone)
        await dispatcher.start_polling(bot, allowed_updates=dispatcher.resolve_used_update_types())
    finally:
        scheduler.shutdown(wait=False)
        if web_server:
            web_server.should_exit = True
        if web_task:
            web_task.cancel()
            with suppress(asyncio.CancelledError):
                await web_task
        if settings.redis_url:
            await storage.close()
        await bot.session.close()
        await close_db()


if __name__ == "__main__":
    asyncio.run(run())
