from sqlalchemy import select

from app.db import SessionLocal
from app.models import RuntimeSetting


async def get_runtime_values(defaults: dict[str, str]) -> dict[str, str]:
    async with SessionLocal() as session:
        records = (await session.scalars(select(RuntimeSetting).where(RuntimeSetting.key.in_(defaults)))).all()
        values = defaults.copy()
        values.update({record.key: record.value for record in records})
        return values


async def set_runtime_values(values: dict[str, str]) -> None:
    async with SessionLocal() as session:
        for key, value in values.items():
            record = await session.get(RuntimeSetting, key)
            if record:
                record.value = value
            else:
                session.add(RuntimeSetting(key=key, value=value))
        await session.commit()
