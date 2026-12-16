import asyncio
from pathlib import Path

import edge_tts
from openai import AsyncOpenAI

from app.config import settings

EDGE_VOICES = {
    "uz": {"female": "uz-UZ-MadinaNeural", "male": "uz-UZ-SardorNeural"},
    "ru": {"female": "ru-RU-SvetlanaNeural", "male": "ru-RU-DmitryNeural"},
    "en": {
        "female": "en-US-AriaNeural",
        "male": "en-US-GuyNeural",
        "female_2": "en-US-JennyNeural",
        "british": "en-GB-HollieNeural",
    },
}
EDGE_ALIASES = {
    "alloy": "female",
    "nova": "female",
    "shimmer": "female_2",
    "echo": "male",
    "onyx": "male",
    "fable": "british",
}


class SpeechService:
    """TTS adapter: keyless online Edge voices by default, or OpenAI-compatible speech."""

    @staticmethod
    def _edge_voice(language: str, requested: str | None) -> str:
        language_key = "uz" if language.startswith("uz") else language
        choices = EDGE_VOICES.get(language_key)
        if choices is None:
            raise ValueError(f"Unsupported TTS language: {language}")
        if requested in choices.values():
            return requested
        if requested in choices:
            return choices[requested]
        voice_kind = EDGE_ALIASES.get(requested or "alloy", "female")
        if voice_kind not in choices:
            voice_kind = "female"
        return choices[voice_kind]

    async def synthesize(
        self,
        text: str,
        output: Path,
        *,
        voice: str | None = None,
        speed: float = 1.0,
        language: str = "uz",
    ) -> Path:
        output.parent.mkdir(parents=True, exist_ok=True)
        speed = max(0.5, min(speed, 2.0))
        if settings.tts_provider.lower() == "edge":
            edge_voice = self._edge_voice(language, voice)
            rate = f"{round((speed - 1) * 100):+d}%"
            task = edge_tts.Communicate(text[:4000], edge_voice, rate=rate)
            await asyncio.wait_for(task.save(str(output)), timeout=60)
        elif settings.tts_provider.lower() == "openai":
            if not settings.ai_api_key:
                raise RuntimeError("OpenAI speech requires AI_API_KEY")
            client = AsyncOpenAI(api_key=settings.ai_api_key, base_url=settings.ai_base_url)
            response = await client.audio.speech.create(
                model=settings.tts_model,
                voice=voice or settings.tts_voice,
                input=text[:4000],
                speed=max(0.25, min(speed, 4.0)),
                response_format="mp3",
                timeout=60,
            )
            await response.write_to_file(output)
        else:
            raise RuntimeError("TTS_PROVIDER must be 'edge' or 'openai'")
        if not output.is_file() or output.stat().st_size == 0:
            raise RuntimeError("TTS provider returned an empty audio file")
        return output


speech_service = SpeechService()
