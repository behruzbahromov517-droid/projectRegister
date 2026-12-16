from datetime import UTC, datetime, time

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select

from app.db import SessionLocal
from app.locales import tr
from app.models import ImportantDate, User
from app.states import AddDate

router = Router(name="dates")


async def begin_dates(message: Message, lang: str) -> None:
    async with SessionLocal() as session:
        entries = (await session.scalars(select(ImportantDate).where(ImportantDate.user_id == message.from_user.id).order_by(ImportantDate.event_date))).all()
        lines = [f"{item.id}. {item.title} — {item.event_date:%Y-%m-%d} · −{item.remind_days_before} kun · {item.reminder_time:%H:%M}" for item in entries]
    buttons = [[InlineKeyboardButton(text="➕ Sana qo‘shish", callback_data="date:add")]]
    buttons += [[InlineKeyboardButton(text=f"✏️ {item.id}", callback_data=f"date:edit:{item.id}"), InlineKeyboardButton(text=f"🗑 {item.id}", callback_data=f"date:delete:{item.id}")] for item in entries[:8]]
    await message.answer(("\n".join(lines) if lines else tr(lang, "empty")), reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))


@router.callback_query(F.data == "date:add")
async def add_date(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(AddDate.title)
    async with SessionLocal() as session:
        user = await session.get(User, callback.from_user.id)
    await callback.answer()
    await callback.message.answer(tr(user.language if user else "uz", "date_title"))


@router.callback_query(F.data.startswith("date:edit:"))
async def edit_date(callback: CallbackQuery, state: FSMContext) -> None:
    item_id = int(callback.data.rsplit(":", 1)[1])
    async with SessionLocal() as session:
        item = await session.get(ImportantDate, item_id)
        user = await session.get(User, callback.from_user.id)
        if not item or item.user_id != callback.from_user.id:
            await callback.answer("Not found", show_alert=True)
            return
    await state.clear()
    await state.update_data(edit_id=item_id)
    await state.set_state(AddDate.title)
    await callback.answer()
    await callback.message.answer(tr(user.language if user else "uz", "date_title"))


@router.message(AddDate.title)
async def date_title(message: Message, state: FSMContext) -> None:
    await state.update_data(title=message.text[:128])
    await state.set_state(AddDate.event_date)
    async with SessionLocal() as session:
        user = await session.get(User, message.from_user.id)
    await message.answer(tr(user.language if user else "uz", "date_value"))


@router.message(AddDate.event_date)
async def date_value(message: Message, state: FSMContext) -> None:
    try:
        value = datetime.combine(datetime.strptime(message.text, "%Y-%m-%d").date(), time.min, tzinfo=UTC)
    except ValueError:
        await message.answer(tr("uz", "invalid_date"))
        return
    await state.update_data(event_date=value.isoformat())
    await state.set_state(AddDate.remind_days)
    async with SessionLocal() as session:
        user = await session.get(User, message.from_user.id)
    await message.answer(tr(user.language if user else "uz", "date_days"))


@router.message(AddDate.remind_days)
async def reminder_days(message: Message, state: FSMContext) -> None:
    try:
        days = int(message.text)
        if not 0 <= days <= 30:
            raise ValueError
    except (ValueError, TypeError):
        await message.answer("0 dan 30 gacha butun son kiriting.")
        return
    await state.update_data(remind_days=days)
    await state.set_state(AddDate.reminder_time)
    async with SessionLocal() as session:
        user = await session.get(User, message.from_user.id)
    await message.answer(tr(user.language if user else "uz", "date_time"))


@router.message(AddDate.reminder_time)
async def reminder_time(message: Message, state: FSMContext) -> None:
    try:
        reminder_at = datetime.strptime(message.text, "%H:%M").time()
    except (ValueError, TypeError):
        await message.answer("HH:MM formatida yuboring, masalan 09:00.")
        return
    data = await state.get_data()
    async with SessionLocal() as session:
        item = await session.get(ImportantDate, data["edit_id"]) if data.get("edit_id") else None
        if item and item.user_id == message.from_user.id:
            item.title = data["title"]
            item.event_date = datetime.fromisoformat(data["event_date"])
            item.remind_days_before = data["remind_days"]
            item.reminder_time = reminder_at
        else:
            session.add(ImportantDate(user_id=message.from_user.id, title=data["title"],
                                      event_date=datetime.fromisoformat(data["event_date"]),
                                      remind_days_before=data["remind_days"], reminder_time=reminder_at))
        await session.commit()
        user = await session.get(User, message.from_user.id)
    await state.clear()
    await message.answer(tr(user.language if user else "uz", "date_saved"))
    await begin_dates(message, user.language if user else "uz")


@router.callback_query(F.data.startswith("date:delete:"))
async def delete_date(callback: CallbackQuery) -> None:
    item_id = int(callback.data.rsplit(":", 1)[1])
    async with SessionLocal() as session:
        item = await session.get(ImportantDate, item_id)
        if item and item.user_id == callback.from_user.id:
            await session.delete(item)
            await session.commit()
    await callback.answer("O‘chirildi")
    await callback.message.edit_reply_markup(reply_markup=None)
