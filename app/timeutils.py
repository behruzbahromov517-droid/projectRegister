from datetime import datetime, timezone


def utc_datetime(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def is_active(until: datetime | None) -> bool:
    return bool(until and utc_datetime(until) > datetime.now(timezone.utc))