from datetime import UTC, datetime, timedelta

from aiogram import F, Router
from aiogram.types import LabeledPrice, Message, PreCheckoutQuery
from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.locales import tr
from app.models import Payment, Subscription, User
from app.services.runtime_config import get_runtime_values
from app.timeutils import utc_datetime

router = Router(name="payments")


async def premium_config() -> tuple[int, str, int]:
    defaults = {
        "premium_price_minor": str(settings.premium_price_minor),
        "premium_currency": settings.premium_currency,
        "premium_days": str(settings.premium_days),
    }
    values = await get_runtime_values(defaults)
    return int(values["premium_price_minor"]), values["premium_currency"], int(values["premium_days"])


async def send_premium_invoice(message: Message, lang: str) -> None:
    if not settings.payment_provider_token:
        await message.answer(tr(lang, "payment_off"))
        return
    amount, currency, days = await premium_config()
    await message.answer_invoice(
        title="TABRIK AI Premium",
        description=f"{days} kunlik Premium obuna",
        payload=f"premium:{message.from_user.id}:{days}",
        provider_token=settings.payment_provider_token,
        currency=currency,
        prices=[LabeledPrice(label="TABRIK AI Premium", amount=amount)],
        start_parameter="tabrik-premium",
    )


@router.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery) -> None:
    amount, currency, days = await premium_config()
    expected = f"premium:{query.from_user.id}:{days}"
    valid = (query.invoice_payload == expected and query.currency == currency and
             query.total_amount == amount and bool(settings.payment_provider_token))
    await query.answer(ok=valid, error_message=None if valid else "Payment details could not be verified.")


@router.message(F.successful_payment)
async def payment_success(message: Message) -> None:
    payment = message.successful_payment
    amount, currency, days = await premium_config()
    expected = f"premium:{message.from_user.id}:{days}"
    if (payment.invoice_payload != expected or payment.currency != currency or
            payment.total_amount != amount):
        await message.answer("To‘lov ma’lumotlari tekshiruvdan o‘tmadi. Admin bilan bog‘laning.")
        return
    async with SessionLocal() as session:
        existing = await session.scalar(select(Payment).where(Payment.telegram_charge_id == payment.telegram_payment_charge_id))
        if existing:
            await message.answer(tr("uz", "payment_success"))
            return
        user = await session.get(User, message.from_user.id)
        if not user:
            user = User(id=message.from_user.id, first_name=message.from_user.first_name)
            session.add(user)
            await session.flush()
        now = datetime.now(UTC)
        start = utc_datetime(user.premium_until) if user.premium_until and utc_datetime(user.premium_until) > now else now
        user.premium_until = start + timedelta(days=days)
        purchase = Payment(user_id=user.id, telegram_charge_id=payment.telegram_payment_charge_id,
                            provider_charge_id=payment.provider_payment_charge_id,
                    amount=payment.total_amount, currency=payment.currency)
        session.add(purchase)
        await session.flush()
        session.add(Subscription(user_id=user.id, status="active", starts_at=start,
                     ends_at=user.premium_until, payment_id=purchase.id))
        await session.commit()
        lang = user.language
    await message.answer(tr(lang, "payment_success"))
