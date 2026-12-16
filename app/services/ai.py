import random
import re
from dataclasses import dataclass

from openai import AsyncOpenAI
from sqlalchemy.exc import SQLAlchemyError

from app.categories import CATEGORY_BY_KEY
from app.config import settings
from app.db import SessionLocal
from app.models import PromptConfig


@dataclass(slots=True)
class GeneratedText:
    text: str
    provider: str


_LOCAL_OPENERS = {
 "uz": ["Aziz {name},", "Qadrli {name},", "Mehribon {name},"],
 "ru": ["Дорогой(ая) {name},", "Милый(ая) {name},", "Уважаемый(ая) {name},"],
 "en": ["Dear {name},", "Dearest {name},", "Wishing you well, {name},"],
}
_LOCAL_ENDINGS = {
 "uz": ["Har bir kuningiz quvonch va ezgu yangiliklarga boy bo‘lsin!", "Yuragingizdagi barcha go‘zal niyatlar amalga oshsin!", "Sizga cheksiz baxt, sihat-salomatlik va yorqin lahzalar tilayman!"],
 "ru": ["Пусть каждый день приносит радость и добрые новости!", "Пусть исполняются самые светлые желания!", "Желаю счастья, здоровья и прекрасных мгновений!"],
 "en": ["May every day bring joy and good news!", "May your kindest wishes come true!", "Wishing you happiness, health, and bright moments!"],
}


def uzbek_cyrillic(text: str) -> str:
    digraphs = {"o‘":"ў", "g‘":"ғ", "sh":"ш", "ch":"ч", "yo":"ё", "yu":"ю", "ya":"я", "ye":"е"}
    apostrophes = "‘ʻʼ`´"
    for apostrophe in apostrophes:
        text = text.replace(f"o{apostrophe}", "o‘").replace(f"O{apostrophe}", "O‘")
        text = text.replace(f"g{apostrophe}", "g‘").replace(f"G{apostrophe}", "G‘")

    def convert_digraph(match: re.Match[str]) -> str:
        source = match.group(0)
        mapped = digraphs[source.lower()]
        return mapped.upper() if source[0].isupper() else mapped

    text = re.sub(r"o‘|g‘|sh|ch|yo|yu|ya|ye", convert_digraph, text, flags=re.IGNORECASE)
    letters = str.maketrans({"a":"а", "b":"б", "d":"д", "e":"е", "f":"ф", "g":"г", "h":"ҳ", "i":"и", "j":"ж", "k":"к", "l":"л", "m":"м", "n":"н", "o":"о", "p":"п", "q":"қ", "r":"р", "s":"с", "t":"т", "u":"у", "v":"в", "x":"х", "y":"й", "z":"з", "A":"А", "B":"Б", "D":"Д", "E":"Е", "F":"Ф", "G":"Г", "H":"Ҳ", "I":"И", "J":"Ж", "K":"К", "L":"Л", "M":"М", "N":"Н", "O":"О", "P":"П", "Q":"Қ", "R":"Р", "S":"С", "T":"Т", "U":"У", "V":"В", "X":"Х", "Y":"Й", "Z":"З"})
    return text.replace("ў", "ў").replace("Ў", "Ў").replace("ғ", "ғ").replace("Ғ", "Ғ").translate(letters)


class GreetingGenerator:
    def __init__(self) -> None:
        self.client = AsyncOpenAI(api_key=settings.ai_api_key, base_url=settings.ai_base_url) if settings.ai_api_key else None

    async def generate(self, *, category_key: str, recipient: str, relationship: str,
                       occasion: str, traits: str, style: str, language: str) -> GeneratedText:
        category = CATEGORY_BY_KEY[category_key]
        if self.client:
            system_prompt = "You are a skilled multilingual greeting writer. Produce one original, polished, warm greeting. Do not invent personal facts. Use the requested language and script. Output only the greeting."
            try:
                async with SessionLocal() as session:
                    override = await session.get(PromptConfig, category_key)
                    if override:
                        system_prompt = override.system_prompt
            except SQLAlchemyError:
                # The adapter remains testable and useful during initial database setup.
                pass
            response = await self.client.chat.completions.create(
                model=settings.ai_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Language: {language}. Category: {category.prompt_hint}. Recipient: {recipient}. Relationship: {relationship}. Occasion: {occasion}. Traits to mention: {traits or 'none supplied'}. Style: {style}. Write a natural, non-generic greeting."},
                ],
                temperature=0.9,
                max_tokens=500,
                timeout=30,
            )
            text = (response.choices[0].message.content or "").strip()
            if not text:
                raise RuntimeError("AI provider returned an empty greeting")
            return GeneratedText(text, "openai-compatible")
        # A useful credential-free mode for development; this is a template, not generative AI.
        base_language = "uz" if language.startswith("uz") else language
        opener = random.choice(_LOCAL_OPENERS[base_language]).format(name=recipient)
        ending = random.choice(_LOCAL_ENDINGS[base_language])
        if base_language == "uz":
            body = f"{occasion} munosabati bilan sizni chin qalbimdan tabriklayman. {relationship} sifatida {traits or 'samimiyligingiz va mehringiz'} bilan atrofingizdagilarga doimo iliqlik ulashasiz."
        elif language == "ru":
            body = f"Поздравляю вас с событием «{occasion}». Ваша роль — {relationship}; особенно ценю {traits or 'вашу доброту и искренность'}."
        else:
            body = f"Congratulations on {occasion}. As my {relationship}, your {traits or 'kindness and sincerity'} mean a great deal to everyone around you."
        greeting = f"{opener}\n\n{body}\n\n{ending}"
        if language == "uz_cyrl":
            greeting = uzbek_cyrillic(greeting)
        return GeneratedText(greeting, "local-template")


generator = GreetingGenerator()
