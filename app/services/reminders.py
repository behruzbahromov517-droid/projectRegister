from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram import Bot
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.db import SessionLocal
from app.models import ImportantDate, ReminderLog


async def send_due_reminders(bot: Bot) -> None:
    local_now = datetime.now(ZoneInfo(settings.timezone))
    today = local_now.date()
    async with SessionLocal() as session:
        records = (await session.scalars(select(ImportantDate).where(ImportantDate.enabled.is_(True)))).all()
        for item in records:
            event = item.event_date.date()
            target_year = today.year if (event.month, event.day) >= (today.month, today.day) else today.year + 1
            try:
                next_event = event.replace(year=target_year)
            except ValueError:  # Feb 29 in a non-leap year
                next_event = event.replace(year=target_year, day=28)
            if (next_event - today).days != item.remind_days_before:
                continue
            if (local_now.hour, local_now.minute) < (item.reminder_time.hour, item.reminder_time.minute):
                continue
            try:
                session.add(ReminderLog(important_date_id=item.id, sent_for=next_event))
                await session.flush()
            except IntegrityError:
                await session.rollback()
                continue
            try:
                await bot.send_message(item.user_id, f"📅 Eslatma: {item.title} sanasi yaqinlashmoqda — {next_event.isoformat()}.")
                await session.commit()
            except Exception:
                await session.rollback()
