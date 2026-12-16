from pathlib import Path

import pytest
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import create_async_engine

from app.categories import CATEGORIES, CATEGORY_BY_KEY
from app.config import settings
from app.db import Base
from app.services.ai import GreetingGenerator, uzbek_cyrillic
from app.services.ecard import render_page, token
from app.services.media import create_card
from app.services.tts import SpeechService


def test_exactly_eleven_fixed_categories() -> None:
    assert len(CATEGORIES) == 11
    assert len(CATEGORY_BY_KEY) == 11
    assert CATEGORIES[0].key == "birthday"
    assert CATEGORIES[-1].key == "new_year"


def test_all_categories_have_three_languages() -> None:
    assert all(category.uz and category.ru and category.en for category in CATEGORIES)


def test_ecard_escapes_user_content() -> None:
    html = render_page("<script>alert(1)</script>", "<img src=x>")
    assert "&lt;script&gt;" in html
    assert "&lt;img" in html
    assert "<script>alert" not in html


def test_share_tokens_are_unpredictable_and_long() -> None:
    assert len(token()) >= 40
    assert token() != token()


def test_card_creates_png(tmp_path: Path) -> None:
    image = create_card("Behruz", "Yangi kuningiz muborak!", tmp_path / "card.png")
    assert image.exists() and image.stat().st_size > 1000


@pytest.mark.asyncio
async def test_local_generator_returns_personalized_text() -> None:
    service = GreetingGenerator()
    service.client = None
    result = await service.generate(category_key="birthday", recipient="Malika", relationship="opa",
                                    occasion="Tug‘ilgan kun", traits="mehribon", style="warm", language="uz")
    assert "Malika" in result.text
    assert "mehribon" in result.text
    assert result.provider == "local-template"


@pytest.mark.asyncio
async def test_local_generator_supports_uzbek_cyrillic() -> None:
    service = GreetingGenerator()
    service.client = None
    result = await service.generate(category_key="birthday", recipient="Malika", relationship="opa",
                                    occasion="Tug‘ilgan kun", traits="mehribon", style="warm", language="uz_cyrl")
    assert "Малика" in result.text
    assert "ғ" in result.text.lower()
    assert uzbek_cyrillic("O‘zbek") == "Ўзбек"


@pytest.mark.asyncio
async def test_database_schema_creates_all_tables() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        table_names = await connection.run_sync(lambda sync_connection: set(inspect(sync_connection).get_table_names()))
    await engine.dispose()
    assert {"users", "categories", "greetings", "important_dates", "payments", "generation_jobs", "runtime_settings"} <= table_names


@pytest.mark.asyncio
async def test_edge_tts_uses_uzbek_voice_and_speed_without_api_key(tmp_path: Path, monkeypatch) -> None:
    calls: dict[str, str] = {}

    class FakeCommunicate:
        def __init__(self, text: str, voice: str, *, rate: str) -> None:
            calls.update(text=text, voice=voice, rate=rate)

        async def save(self, output: str) -> None:
            Path(output).write_bytes(b"mock-mp3")

    monkeypatch.setattr(settings, "tts_provider", "edge")
    monkeypatch.setattr("app.services.tts.edge_tts.Communicate", FakeCommunicate)
    output = await SpeechService().synthesize(
        "Sinov tabrigi", tmp_path / "voice.mp3", voice="male", speed=1.2, language="uz_cyrl"
    )
    assert output.read_bytes() == b"mock-mp3"
    assert calls == {"text": "Sinov tabrigi", "voice": "uz-UZ-SardorNeural", "rate": "+20%"}
