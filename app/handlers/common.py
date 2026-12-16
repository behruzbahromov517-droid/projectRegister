from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import func, select

from app.categories import CATEGORY_BY_KEY
from app.config import settings
from app.db import SessionLocal
from app.keyboards import category_keyboard, main_menu
from app.locales import tr
from app.models import Greeting, User
from app.services.users import get_or_create_user
from app.timeutils import is_active

router = Router(name="common")
MENU_ACTIONS = {"create": "create", "favorites": "favorites", "history": "history", "dates": "dates", "language": "language", "profile": "profile", "premium": "premium", "about": "about", "help": "help"}


def user_lang(user: User | None) -> str:
    return user.language if user and user.language in {"uz", "ru", "en"} else "uz"


@router.message(CommandStart())
async def start(message: Message, state: FSMContext) -> None:
    await state.clear()
    async with SessionLocal() as session:
        user = await get_or_create_user(session, message.from_user)
        lang = user_lang(user)
    await message.answer(tr(lang, "welcome", name=message.from_user.first_name), reply_markup=main_menu(lang))


@router.message(Command("cancel"))
@router.callback_query(F.data == "cancel")
async def cancel(event: Message | CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if isinstance(event, CallbackQuery):
        await event.answer()
        async with SessionLocal() as session:
            user = await session.get(User, event.from_user.id)
        lang = user_lang(user)
        await event.message.answer(tr(lang, "cancelled"), reply_markup=main_menu(lang))
    else:
        async with SessionLocal() as session:
            user = await get_or_create_user(session, event.from_user)
            lang = user_lang(user)
        await event.answer(tr(lang, "cancelled"), reply_markup=main_menu(lang))


@router.callback_query(F.data == "home")
async def home(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    async with SessionLocal() as session:
        user = await session.get(User, callback.from_user.id)
    lang = user_lang(user)
    await callback.answer()
    await callback.message.answer(tr(lang, "welcome", name=callback.from_user.first_name), reply_markup=main_menu(lang))


@router.message(F.text)
async def menu(message: Message, state: FSMContext) -> None:
    current = await state.get_state()
    if current:
        return
    async with SessionLocal() as session:
        user = await get_or_create_user(session, message.from_user)
        lang = user_lang(user)
        selected = next((action for key, action in MENU_ACTIONS.items() if message.text == tr(lang, key)), None)
        if selected == "profile":
            count = await session.scalar(select(func.count(Greeting.id)).where(Greeting.user_id == user.id)) or 0
            premium = is_active(user.premium_until)
            text = tr(lang, "profile_text", id=user.id, name=user.first_name, lang=lang, count=count, premium="✅" if premium else "—")
        else:
            text = ""
    if selected == "create":
        await message.answer(tr(lang, "choose_category"), reply_markup=category_keyboard(lang))
    elif selected == "profile":
        await message.answer(text)
    elif selected == "language":
        from app.keyboards import choices
        await message.answer("Tilni tanlang / Выберите язык / Choose language", reply_markup=choices([("🇺🇿 O‘zbek", "uz"), ("🇷🇺 Русский", "ru"), ("🇬🇧 English", "en")], lang, "language"))
    elif selected == "about":
        await message.answer("TABRIK AI — 11 kategoriyada matn, rasm, audio, video va e-karta tayyorlaydi. AI, TTS va Telegram to‘lovlari uchun tegishli kalitlar talab qilinadi.")
    elif selected == "help":
        await message.answer("Kategoriya tanlang, savollarga javob bering va formatni belgilang. Istalgan vaqtda /cancel yuborib jarayonni to‘xtating. Savol va takliflar: bot adminiga murojaat qiling.")
    elif selected in {"favorites", "history"}:
        favorite = selected == "favorites"
        query = select(Greeting).where(Greeting.user_id == message.from_user.id)
        if favorite:
            query = query.where(Greeting.is_favorite.is_(True))
        async with SessionLocal() as session:
            greetings = (await session.scalars(query.order_by(Greeting.created_at.desc()).limit(10))).all()
        if not greetings:
            await message.answer(tr(lang, "empty"))
        else:
            for greeting in greetings:
                category = CATEGORY_BY_KEY[greeting.category_key].label(lang)
                buttons = [[InlineKeyboardButton(text="🗑 O‘chirish" if lang == "uz" else "🗑 Удалить" if lang == "ru" else "🗑 Delete", callback_data=f"delete:{greeting.id}")]]
                await message.answer(f"{category} · {greeting.created_at:%Y-%m-%d}\n\n{greeting.text[:3500]}", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    elif selected == "dates":
        from app.handlers.dates import begin_dates
        await begin_dates(message, lang)
    elif selected == "premium":
        await message.answer(tr(lang, "premium_info"))
        if settings.payment_provider_token:
            from app.handlers.payments import send_premium_invoice
            await send_premium_invoice(message, lang)
        else:
            await message.answer(tr(lang, "payment_off"))
    elif selected is None:
        await message.answer(tr(lang, "help"), reply_markup=main_menu(lang))


@router.callback_query(F.data.startswith("language:"))
async def set_language(callback: CallbackQuery) -> None:
    lang = callback.data.split(":", 1)[1]
    if lang not in {"uz", "ru", "en"}:
        await callback.answer("Invalid", show_alert=True)
        return
    async with SessionLocal() as session:
        user = await session.get(User, callback.from_user.id)
        if user:
            user.language = lang
            await session.commit()
    await callback.answer("OK")
    await callback.message.answer(tr(lang, "welcome", name=callback.from_user.first_name), reply_markup=main_menu(lang))


@router.callback_query(F.data.startswith("delete:"))
async def delete_greeting(callback: CallbackQuery) -> None:
    greeting_id = callback.data.split(":", 1)[1]
    async with SessionLocal() as session:
        greeting = await session.get(Greeting, greeting_id)
        if greeting and greeting.user_id == callback.from_user.id:
            await session.delete(greeting)
            await session.commit()
    await callback.answer("Deleted")
    await callback.message.edit_reply_markup(reply_markup=None)
