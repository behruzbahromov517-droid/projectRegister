import asyncio
import shutil
from datetime import UTC, datetime, timedelta

from aiogram import Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app.categories import CATEGORY_BY_KEY
from app.config import settings
from app.db import SessionLocal, engine
from app.locales import tr
from app.models import Greeting, PromptConfig, User
from app.services.runtime_config import set_runtime_values

router = Router(name="admin")


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


@router.message(Command("admin"))
async def admin_panel(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(tr("uz", "admin_only"))
        return
    since = datetime.now(UTC) - timedelta(days=1)
    async with SessionLocal() as session:
        users = await session.scalar(select(func.count(User.id))) or 0
        today = await session.scalar(select(func.count(User.id)).where(User.created_at >= since)) or 0
        premium = await session.scalar(select(func.count(User.id)).where(User.premium_until > datetime.now(UTC))) or 0
        greetings = await session.scalar(select(func.count(Greeting.id))) or 0
        categories = await session.execute(select(Greeting.category_key, func.count(Greeting.id)).group_by(Greeting.category_key))
        by_category = "\n".join(f"{CATEGORY_BY_KEY[key].label('uz')}: {count}" for key, count in categories.all())
    try:
        async with engine.connect() as connection:
            await connection.execute(select(1))
        db_status = "OK"
    except SQLAlchemyError:
        db_status = "ERROR"
    await message.answer(f"🛠 TABRIK AI admin\n{tr('uz','admin_stats', users=users, greetings=greetings, premium=premium)}\nBugun: {today}\nAI kaliti: {'sozlangan' if settings.ai_api_key else 'yo‘q (local template)'} | DB: {db_status} | FFmpeg: {'OK' if shutil.which('ffmpeg') else 'yo‘q'}\n\nKategoriya statistikasi:\n{by_category or 'Hali ma’lumot yo‘q'}\nKomandalar: /user ID, /block ID, /unblock ID, /premium ID, /setlimit N, /setprice AMOUNT CURRENCY DAYS, /prompt category, /setprompt category | matn, /broadcast matn")


@router.message(Command("setlimit"))
async def set_limit(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(tr("uz", "admin_only"))
        return
    try:
        limit = int((message.text or "").split(maxsplit=1)[1])
        if not 1 <= limit <= 1000:
            raise ValueError
    except (ValueError, IndexError):
        await message.answer("Foydalanish: /setlimit 5 (1–1000)")
        return
    await set_runtime_values({"free_daily_limit": str(limit)})
    await message.answer(f"Bepul kunlik limit {limit} etib belgilandi.")


@router.message(Command("setprice"))
async def set_price(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(tr("uz", "admin_only"))
        return
    try:
        _, amount_text, currency, days_text = (message.text or "").split(maxsplit=3)
        amount, days = int(amount_text), int(days_text)
        if amount <= 0 or not 1 <= days <= 3650 or len(currency) != 3 or not currency.isascii() or not currency.isalpha():
            raise ValueError
    except ValueError:
        await message.answer("Foydalanish: /setprice 49900 UZS 30")
        return
    await set_runtime_values({"premium_price_minor": str(amount), "premium_currency": currency.upper(), "premium_days": str(days)})
    await message.answer(f"Premium tarif: {amount} {currency.upper()} / {days} kun. Provayder ushbu valyutani qabul qilishini tekshiring.")


@router.message(Command("prompt"))
async def show_prompt(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(tr("uz", "admin_only"))
        return
    try:
        category = (message.text or "").split(maxsplit=1)[1].strip()
    except IndexError:
        await message.answer("Foydalanish: /prompt category_key")
        return
    if category not in CATEGORY_BY_KEY:
        await message.answer("Kategoriya kaliti topilmadi.")
        return
    async with SessionLocal() as session:
        record = await session.get(PromptConfig, category)
    await message.answer(record.system_prompt if record else "Standart AI prompt ishlatilmoqda.")


@router.message(Command("setprompt"))
async def set_prompt(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(tr("uz", "admin_only"))
        return
    try:
        _command, body = (message.text or "").split(maxsplit=1)
        category, prompt = body.split("|", 1)
        category, prompt = category.strip(), prompt.strip()
    except ValueError:
        await message.answer("Foydalanish: /setprompt birthday | Tizim prompti")
        return
    if category not in CATEGORY_BY_KEY or len(prompt) < 20 or len(prompt) > 2000:
        await message.answer("Kategoriya noto‘g‘ri yoki prompt 20–2000 belgi oralig‘ida emas.")
        return
    async with SessionLocal() as session:
        record = await session.get(PromptConfig, category)
        if record:
            record.system_prompt = prompt
        else:
            session.add(PromptConfig(category_key=category, system_prompt=prompt))
        await session.commit()
    await message.answer("Prompt saqlandi.")


@router.message(Command("broadcast"))
async def broadcast(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(tr("uz", "admin_only"))
        return
    text = (message.text or "").partition(" ")[2].strip()
    if not text or len(text) > 3500:
        await message.answer("Foydalanish: /broadcast yuboriladigan xabar")
        return
    async with SessionLocal() as session:
        user_ids = (await session.scalars(select(User.id).where(User.is_blocked.is_(False)))).all()
    sent = failed = 0
    for user_id in user_ids:
        try:
            await message.bot.send_message(user_id, text)
            sent += 1
        except TelegramAPIError:
            failed += 1
        await asyncio.sleep(0.05)
    await message.answer(f"Yuborildi: {sent}; xatolik: {failed}.")


@router.message(Command("user"))
async def search_user(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(tr("uz", "admin_only"))
        return
    try:
        user_id = int((message.text or "").split(maxsplit=1)[1])
    except (ValueError, IndexError):
        await message.answer("Foydalanish: /user TELEGRAM_ID")
        return
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
        count = await session.scalar(select(func.count(Greeting.id)).where(Greeting.user_id == user_id)) or 0
    await message.answer(f"Topildi: {user.first_name} @{user.username or '—'} | greetings={count} | blocked={user.is_blocked}" if user else "Foydalanuvchi topilmadi.")


async def set_block(message: Message, blocked: bool) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(tr("uz", "admin_only"))
        return
    try:
        user_id = int((message.text or "").split(maxsplit=1)[1])
    except (ValueError, IndexError):
        await message.answer("Foydalanish: /block TELEGRAM_ID")
        return
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
        if user:
            user.is_blocked = blocked
            await session.commit()
    await message.answer("Bajarildi." if user else "Foydalanuvchi topilmadi.")


@router.message(Command("block"))
async def block_user(message: Message) -> None:
    await set_block(message, True)


@router.message(Command("unblock"))
async def unblock_user(message: Message) -> None:
    await set_block(message, False)


@router.message(Command("premium"))
async def premium_user(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(tr("uz", "admin_only"))
        return
    try:
        user_id = int((message.text or "").split(maxsplit=1)[1])
    except (ValueError, IndexError):
        await message.answer("Foydalanish: /premium TELEGRAM_ID")
        return
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
        if user:
            user.premium_until = datetime.now(UTC) + timedelta(days=settings.premium_days)
            await session.commit()
    await message.answer("Premium faollashtirildi." if user else "Foydalanuvchi topilmadi.")
