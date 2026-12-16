from aiogram.types import User as TelegramUser
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


async def get_or_create_user(session: AsyncSession, telegram_user: TelegramUser) -> User:
    user = await session.get(User, telegram_user.id)
    if user is None:
        user = User(id=telegram_user.id, first_name=telegram_user.first_name[:128], username=telegram_user.username)
        session.add(user)
        await session.commit()
        await session.refresh(user)
    else:
        user.first_name = telegram_user.first_name[:128]
        user.username = telegram_user.username
    return user


async def find_user(session: AsyncSession, user_id: int) -> User | None:
    return await session.scalar(select(User).where(User.id == user_id))
