import asyncio
from datetime import UTC, datetime

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message
from sqlalchemy import func, select

from app.categories import CATEGORY_BY_KEY
from app.config import settings
from app.db import SessionLocal
from app.keyboards import (
    audio_keyboard,
    category_keyboard,
    choices,
    main_menu,
    result_keyboard,
    video_keyboard,
)
from app.locales import tr
from app.models import AiUsage, Greeting, User
from app.services.ai import generator
from app.services.ecard import public_url, token
from app.services.media import create_card, create_video, media_path
from app.services.runtime_config import get_runtime_values
from app.services.tts import speech_service
from app.states import CreateGreeting
from app.timeutils import is_active

router = Router(name="creation")
log = structlog.get_logger(__name__)
STEPS = [CreateGreeting.recipient, CreateGreeting.relationship, CreateGreeting.occasion, CreateGreeting.traits]
PROMPT_KEYS = ["ask_name", "ask_relation", "ask_event", "ask_traits"]
STYLES = [("Samimiy", "sincere"), ("Ta’sirli", "emotional"), ("Hazilomuz", "funny"), ("Professional", "professional"), ("Mehrli", "warm"), ("Original", "original"), ("She’riy", "poetic"), ("Rasmiy", "formal"), ("Oddiy va chiroyli", "simple")]
LANGS = [("🇺🇿 O‘zbek lotin", "uz"), ("🇺🇿 Ўзбекча кирилл", "uz_cyrl"), ("🇷🇺 Русский", "ru"), ("🇬🇧 English", "en")]
FORMATS = [("📝 Matn", "text"), ("🖼 Rasm", "image"), ("🎙 Ovoz", "audio"), ("🎬 Video", "video"), ("💌 E-karta", "ecard")]
STYLE_NAMES = {
    "ru": {"sincere":"Искренний", "emotional":"Трогательный", "funny":"С юмором", "professional":"Профессиональный", "warm":"Тёплый", "original":"Оригинальный", "poetic":"Поэтичный", "formal":"Официальный", "simple":"Простой и красивый"},
    "en": {"sincere":"Sincere", "emotional":"Heartfelt", "funny":"Humorous", "professional":"Professional", "warm":"Warm", "original":"Original", "poetic":"Poetic", "formal":"Formal", "simple":"Simple and lovely"},
}
FORMAT_NAMES = {
    "ru": {"text":"📝 Текст", "image":"🖼 Картинка", "audio":"🎙 Аудио", "video":"🎬 Видео", "ecard":"💌 Открытка"},
    "en": {"text":"📝 Text", "image":"🖼 Image", "audio":"🎙 Audio", "video":"🎬 Video", "ecard":"💌 E-card"},
}


def translated_options(items: list[tuple[str, str]], lang: str, names: dict[str, str]) -> list[tuple[str, str]]:
    return [(names.get(value, label), value) for label, value in items]


def speech_error_message(language: str) -> str:
    messages = {
        "uz": "Ovoz yaratilmadi. Internet aloqasini va TTS_PROVIDER sozlamasini tekshirib, qayta urinib ko‘ring.",
        "ru": "Не удалось создать аудио. Проверьте подключение к интернету и настройку TTS_PROVIDER.",
        "en": "Audio generation failed. Check the internet connection and TTS_PROVIDER setting.",
    }
    return messages.get("uz" if language.startswith("uz") else language, messages["uz"])


@router.callback_query(F.data.startswith("cat:"))
async def choose_category(callback: CallbackQuery, state: FSMContext) -> None:
    key = callback.data.split(":", 1)[1]
    if key not in CATEGORY_BY_KEY:
        await callback.answer("Unknown category", show_alert=True)
        return
    await state.clear()
    await state.update_data(category_key=key, answer_index=0)
    await state.set_state(CreateGreeting.recipient)
    async with SessionLocal() as session:
        user = await session.get(User, callback.from_user.id)
        lang = user.language if user else "uz"
    await callback.answer()
    await callback.message.answer(tr(lang, PROMPT_KEYS[0]))


@router.callback_query(F.data == "back")
async def go_back(callback: CallbackQuery, state: FSMContext) -> None:
    current = await state.get_state()
    data = await state.get_data()
    async with SessionLocal() as session:
        user = await session.get(User, callback.from_user.id)
    lang = user.language if user else "uz"
    steps = {
        CreateGreeting.relationship.state: (CreateGreeting.recipient, "ask_name", 0),
        CreateGreeting.occasion.state: (CreateGreeting.relationship, "ask_relation", 1),
        CreateGreeting.traits.state: (CreateGreeting.occasion, "ask_event", 2),
        CreateGreeting.style.state: (CreateGreeting.traits, "ask_traits", 3),
    }
    if current in steps:
        next_state, prompt_key, answer_index = steps[current]
        await state.update_data(answer_index=answer_index)
        await state.set_state(next_state)
        await callback.answer()
        await callback.message.answer(tr(lang, prompt_key))
    elif current == CreateGreeting.language.state:
        await state.set_state(CreateGreeting.style)
        await callback.answer()
        await callback.message.answer(tr(lang, "ask_style"), reply_markup=choices(translated_options(STYLES, lang, STYLE_NAMES.get(lang, {})), lang, "style"))
    elif current == CreateGreeting.format.state:
        await state.set_state(CreateGreeting.language)
        await callback.answer()
        await callback.message.answer(tr(lang, "ask_language"), reply_markup=choices(LANGS, lang, "greeting_lang"))
    elif data.get("category_key"):
        await state.clear()
        await callback.answer()
        await callback.message.answer(tr(lang, "choose_category"), reply_markup=category_keyboard(lang))
    else:
        await state.clear()
        await callback.answer()
        await callback.message.answer(tr(lang, "welcome", name=callback.from_user.first_name), reply_markup=main_menu(lang))


@router.message(CreateGreeting.recipient)
@router.message(CreateGreeting.relationship)
@router.message(CreateGreeting.occasion)
@router.message(CreateGreeting.traits)
async def collect_answers(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    index = data.get("answer_index", 0)
    field = ["recipient", "relationship", "occasion", "traits"][index]
    await state.update_data(**{field: message.text[:500]}, answer_index=index + 1)
    if index < 3:
        async with SessionLocal() as session:
            user = await session.get(User, message.from_user.id)
        await state.set_state(STEPS[index + 1])
        await message.answer(tr(user.language if user else "uz", PROMPT_KEYS[index + 1]))
        return
    async with SessionLocal() as session:
        user = await session.get(User, message.from_user.id)
    lang = user.language if user else "uz"
    await state.set_state(CreateGreeting.style)
    await message.answer(tr(lang, "ask_style"), reply_markup=choices(translated_options(STYLES, lang, STYLE_NAMES.get(lang, {})), lang, "style"))


@router.callback_query(F.data.startswith("style:"))
async def choose_style(callback: CallbackQuery, state: FSMContext) -> None:
    style = callback.data.split(":", 1)[1]
    if style not in {value for _, value in STYLES}:
        await callback.answer("Invalid", show_alert=True)
        return
    await state.update_data(style=style)
    await state.set_state(CreateGreeting.language)
    async with SessionLocal() as session:
        user = await session.get(User, callback.from_user.id)
    lang = user.language if user else "uz"
    await callback.answer()
    await callback.message.answer(tr(lang, "ask_language"), reply_markup=choices(LANGS, lang, "greeting_lang"))


@router.callback_query(F.data.startswith("greeting_lang:"))
async def choose_output_language(callback: CallbackQuery, state: FSMContext) -> None:
    lang = callback.data.split(":", 1)[1]
    if lang not in {"uz", "uz_cyrl", "ru", "en"}:
        await callback.answer("Invalid", show_alert=True)
        return
    await state.update_data(language=lang)
    await state.set_state(CreateGreeting.format)
    await callback.answer()
    await callback.message.answer(tr(lang, "ask_format"), reply_markup=choices(translated_options(FORMATS, lang, FORMAT_NAMES.get(lang, {})), lang, "format"))


@router.callback_query(F.data.startswith("format:"))
async def generate_greeting(callback: CallbackQuery, state: FSMContext) -> None:
    fmt = callback.data.split(":", 1)[1]
    if fmt not in {value for _, value in FORMATS}:
        await callback.answer("Invalid", show_alert=True)
        return
    data = await state.get_data()
    if not data.get("category_key"):
        await callback.answer("Start again", show_alert=True)
        return
    lang = data.get("language", "uz")
    await callback.answer("Yaratilmoqda…" if lang.startswith("uz") else "Создаю…" if lang == "ru" else "Creating…")
    await callback.message.answer("⏳")
    user_id = callback.from_user.id
    limits = await get_runtime_values({"free_daily_limit": str(settings.free_daily_limit)})
    free_daily_limit = int(limits["free_daily_limit"])
    async with SessionLocal() as session:
        user = await session.get(User, callback.from_user.id)
        if user is None:
            user = User(id=callback.from_user.id, first_name=callback.from_user.first_name, language=lang)
            session.add(user)
            await session.commit()
            await session.refresh(user)
        is_premium = is_active(user.premium_until)
        today_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        daily_count = await session.scalar(select(func.count(AiUsage.id)).where(AiUsage.user_id == user.id, AiUsage.created_at >= today_start)) or 0
    if not is_premium and daily_count >= free_daily_limit:
        await callback.message.answer(tr(lang, "limit"))
        await state.clear()
        return
    if fmt in {"audio", "video"} and not is_premium:
        await callback.message.answer(tr(lang, "premium_info"))
        await state.clear()
        return
    try:
        generated = await generator.generate(category_key=data["category_key"], recipient=data["recipient"], relationship=data["relationship"], occasion=data["occasion"], traits=data["traits"], style=data.get("style", "warm"), language=lang)
    except Exception as error:
        log.warning("greeting_generation_failed", error_type=type(error).__name__)
        async with SessionLocal() as session:
            session.add(AiUsage(user_id=user_id, provider="unknown", success=False))
            await session.commit()
        await callback.message.answer(tr(lang, "error"))
        await state.clear()
        return
    async with SessionLocal() as session:
        record = Greeting(user_id=user_id, category_key=data["category_key"], recipient=data["recipient"], relationship=data["relationship"], language=lang, style=data.get("style", "warm"), format=fmt, text=generated.text)
        session.add(record)
        session.add(AiUsage(user_id=user_id, provider=generated.provider, success=True))
        await session.flush()
        greeting_id = record.id
        if fmt == "ecard":
            record.share_token = token()
        await session.commit()
    await state.clear()
    await callback.message.answer(tr(lang, "generated", text=generated.text), reply_markup=result_keyboard(lang, greeting_id))
    try:
        if fmt in {"image", "ecard"}:
            path = await asyncio.to_thread(create_card, data["recipient"], generated.text, media_path(f"{greeting_id}.png"), category_key=data["category_key"])
            async with SessionLocal() as session:
                record = await session.get(Greeting, greeting_id)
                if record:
                    record.media_path = str(path)
                    await session.commit()
            if fmt == "ecard":
                url = public_url(record.share_token if record else None)
                if url:
                    await callback.message.answer(tr(lang, "ecard_link", url=url))
                else:
                    await callback.message.answer("E-karta tayyor. Ulashish uchun PUBLIC_BASE_URL sozlang.")
                return
            await callback.message.answer_photo(FSInputFile(path))
        elif fmt == "audio":
            await callback.message.answer("Ovoz va tezlikni tanlang:", reply_markup=audio_keyboard(greeting_id, lang))
        elif fmt == "video":
            await callback.message.answer("Video nisbatini tanlang:", reply_markup=video_keyboard(greeting_id))
        elif fmt == "ecard":
            url = public_url(record.share_token)
            await callback.message.answer(tr(lang, "ecard_link", url=url) if url else "E-karta yaratildi, lekin ulashish uchun PUBLIC_BASE_URL sozlanishi kerak.")
    except Exception:
        await callback.message.answer(tr(lang, "audio_unavailable") if fmt == "audio" else tr(lang, "error"))


@router.callback_query(F.data.startswith("favorite:"))
async def favorite(callback: CallbackQuery) -> None:
    greeting_id = callback.data.split(":", 1)[1]
    async with SessionLocal() as session:
        item = await session.get(Greeting, greeting_id)
        if item and item.user_id == callback.from_user.id:
            item.is_favorite = True
            await session.commit()
            lang = item.language
        else:
            lang = "uz"
    await callback.answer(tr(lang, "saved"), show_alert=True)


@router.callback_query(F.data.startswith("copy:"))
async def copy_greeting(callback: CallbackQuery) -> None:
    greeting_id = callback.data.split(":", 1)[1]
    async with SessionLocal() as session:
        item = await session.get(Greeting, greeting_id)
        if not item or item.user_id != callback.from_user.id:
            await callback.answer("Not found", show_alert=True)
            return
        text = item.text
    await callback.answer()
    await callback.message.answer(text)


@router.callback_query(F.data.startswith("edit:"))
async def edit_greeting(callback: CallbackQuery, state: FSMContext) -> None:
    greeting_id = callback.data.split(":", 1)[1]
    async with SessionLocal() as session:
        item = await session.get(Greeting, greeting_id)
        if not item or item.user_id != callback.from_user.id:
            await callback.answer("Not found", show_alert=True)
            return
        lang = item.language
        await state.update_data(category_key=item.category_key, answer_index=0,
                                relationship=item.relationship, occasion="tabrik", traits="",
                                style=item.style, language=item.language)
    await state.set_state(CreateGreeting.recipient)
    await callback.answer()
    await callback.message.answer(tr(lang, "ask_name"))


@router.callback_query(F.data.startswith("again:"))
async def regenerate(callback: CallbackQuery, state: FSMContext) -> None:
    greeting_id = callback.data.split(":", 1)[1]
    async with SessionLocal() as session:
        item = await session.get(Greeting, greeting_id)
        if not item or item.user_id != callback.from_user.id:
            await callback.answer("Not found", show_alert=True)
            return
        await state.update_data(category_key=item.category_key, recipient=item.recipient, relationship=item.relationship, occasion="tabrik", traits="", style=item.style, language=item.language)
    await state.set_state(CreateGreeting.format)
    await callback.answer()
    await callback.message.answer(tr(item.language, "ask_format"), reply_markup=choices(translated_options(FORMATS, item.language, FORMAT_NAMES.get(item.language, {})), item.language, "format"))


async def send_ecard(callback: CallbackQuery, greeting_id: str) -> None:
    async with SessionLocal() as session:
        item = await session.get(Greeting, greeting_id)
        if not item or item.user_id != callback.from_user.id:
            await callback.answer("Not found", show_alert=True)
            return
        if not item.share_token:
            item.share_token = token()
            await session.commit()
        url = public_url(item.share_token)
        lang = item.language
    await callback.answer()
    if url:
        await callback.message.answer(tr(lang, "ecard_link", url=url))
    else:
        await callback.message.answer("PUBLIC_BASE_URL sozlang; e-karta sahifasi /g/<token> manzilida ochiladi.")


@router.callback_query(F.data.startswith("ecard:"))
async def make_ecard(callback: CallbackQuery) -> None:
    await send_ecard(callback, callback.data.split(":", 1)[1])


@router.callback_query(F.data.startswith("share:"))
async def share_greeting(callback: CallbackQuery) -> None:
    await send_ecard(callback, callback.data.split(":", 1)[1])


@router.callback_query(F.data.startswith("audio:"))
async def make_audio(callback: CallbackQuery) -> None:
    greeting_id = callback.data.split(":", 1)[1]
    async with SessionLocal() as session:
        item = await session.get(Greeting, greeting_id)
        if not item or item.user_id != callback.from_user.id:
            await callback.answer("Not found", show_alert=True)
            return
        user = await session.get(User, callback.from_user.id)
        if not user or not is_active(user.premium_until):
            await callback.answer(tr(item.language, "premium_info"), show_alert=True)
            return
        lang = item.language
    await callback.answer()
    await callback.message.answer("Ovoz va tezlikni tanlang:", reply_markup=audio_keyboard(greeting_id, lang))


@router.callback_query(F.data.startswith("audio_voice:"))
async def make_audio_variant(callback: CallbackQuery) -> None:
    _, greeting_id, voice, speed_value = callback.data.split(":", 3)
    try:
        speed = float(speed_value)
    except ValueError:
        await callback.answer("Invalid audio option", show_alert=True)
        return
    if speed not in {0.8, 1.0, 1.2}:
        await callback.answer("Invalid audio option", show_alert=True)
        return
    async with SessionLocal() as session:
        item = await session.get(Greeting, greeting_id)
        user = await session.get(User, callback.from_user.id)
        if not item or item.user_id != callback.from_user.id or not user or not is_active(user.premium_until):
            await callback.answer("Premium talab qilinadi", show_alert=True)
            return
        text, lang = item.text, item.language
    if settings.tts_provider.lower() == "edge":
        language_key = "uz" if lang.startswith("uz") else lang
        valid_voices = {"uz": {"female", "male"}, "ru": {"female", "male"}, "en": {"female", "male", "female_2", "british"}}.get(language_key, set())
    else:
        valid_voices = {"alloy", "echo", "fable", "onyx", "nova", "shimmer"}
    if voice not in valid_voices:
        await callback.answer("Invalid voice", show_alert=True)
        return
    await callback.answer("Ovoz tayyorlanmoqda…")
    try:
        path = await speech_service.synthesize(text, media_path(f"{greeting_id}-{voice}-{speed_value}.mp3"), voice=voice, speed=speed, language=lang)
        await callback.message.answer_audio(FSInputFile(path), title=f"TABRIK AI · {voice.title()}")
    except Exception:
        await callback.message.answer(speech_error_message(lang))


@router.callback_query(F.data.startswith("video:"))
async def select_video_aspect(callback: CallbackQuery) -> None:
    greeting_id = callback.data.split(":", 1)[1]
    async with SessionLocal() as session:
        item = await session.get(Greeting, greeting_id)
        if not item or item.user_id != callback.from_user.id:
            await callback.answer("Not found", show_alert=True)
            return
        user = await session.get(User, callback.from_user.id)
        if not user or not is_active(user.premium_until):
            await callback.answer(tr(item.language, "premium_info"), show_alert=True)
            return
    await callback.answer()
    await callback.message.answer("Video nisbatini tanlang:", reply_markup=video_keyboard(greeting_id))


@router.callback_query(F.data.startswith("video_aspect:"))
async def make_video(callback: CallbackQuery) -> None:
    _, greeting_id, aspect = callback.data.split(":", 2)
    if aspect not in {"portrait", "landscape"}:
        await callback.answer("Invalid aspect", show_alert=True)
        return
    async with SessionLocal() as session:
        item = await session.get(Greeting, greeting_id)
        user = await session.get(User, callback.from_user.id)
        if not item or item.user_id != callback.from_user.id or not user or not is_active(user.premium_until):
            await callback.answer("Premium talab qilinadi", show_alert=True)
            return
        lang, recipient, text, category_key = item.language, item.recipient, item.text, item.category_key
    await callback.answer("Video tayyorlanmoqda…")
    await callback.message.answer("Video yaratilmoqda…")
    try:
        path = await create_video(recipient, text, media_path(f"{greeting_id}-{aspect}.mp4"), aspect=aspect, category_key=category_key)
        await callback.message.answer_video(FSInputFile(path), caption=tr(lang, "video_ready"))
    except Exception:
        await callback.message.answer(tr(lang, "error"))
