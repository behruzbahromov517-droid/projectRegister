import time
from collections import defaultdict

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.db import SessionLocal
from app.models import User


class RateLimitMiddleware(BaseMiddleware):
    def __init__(self, limit: int = 2, interval: float = 1.0) -> None:
        self.limit, self.interval = limit, interval
        self.events: dict[int, list[float]] = defaultdict(list)

    async def __call__(self, handler, event: TelegramObject, data: dict):
        user = getattr(event, "from_user", None)
        if user:
            try:
                async with SessionLocal() as session:
                    record = await session.scalar(select(User).where(User.id == user.id))
                    if record and record.is_blocked:
                        if isinstance(event, Message):
                            await event.answer("Hisobingiz botdan foydalanish uchun bloklangan.")
                        elif isinstance(event, CallbackQuery):
                            await event.answer("Hisobingiz bloklangan.", show_alert=True)
                        return None
            except SQLAlchemyError:
                pass
            now = time.monotonic()
            history = [stamp for stamp in self.events[user.id] if now - stamp < self.interval]
            self.events[user.id] = history
            if len(history) >= self.limit:
                if isinstance(event, Message):
                    await event.answer("Juda tez yuboryapsiz. Bir oz kuting.")
                return None
            history.append(now)
        return await handler(event, data)
