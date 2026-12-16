from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from app.categories import CATEGORIES
from app.config import settings
from app.locales import tr


def main_menu(lang: str) -> ReplyKeyboardMarkup:
    keys = ["create", "favorites", "history", "dates", "language", "profile", "premium", "about", "help"]
    labels = [tr(lang, k) for k in keys]
    rows = [[KeyboardButton(text=labels[i]), KeyboardButton(text=labels[i + 1])] for i in range(0, 8, 2)]
    rows += [[KeyboardButton(text=labels[8])]]
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def category_keyboard(lang: str) -> InlineKeyboardMarkup:
    buttons = [InlineKeyboardButton(text=c.label(lang), callback_data=f"cat:{c.key}") for c in CATEGORIES]
    return InlineKeyboardMarkup(inline_keyboard=[buttons[i:i + 2] for i in range(0, len(buttons), 2)] + [[InlineKeyboardButton(text=tr(lang, "back"), callback_data="back"), InlineKeyboardButton(text=tr(lang, "cancel"), callback_data="cancel")]])


def choices(items: list[tuple[str, str]], lang: str, prefix: str = "select") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=label, callback_data=f"{prefix}:{value}")] for label, value in items] + [[InlineKeyboardButton(text=tr(lang, "back"), callback_data="back"), InlineKeyboardButton(text=tr(lang, "cancel"), callback_data="cancel")]])


def result_keyboard(lang: str, greeting_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=tr(lang, "again"), callback_data=f"again:{greeting_id}"), InlineKeyboardButton(text=tr(lang, "edit"), callback_data=f"edit:{greeting_id}")],
        [InlineKeyboardButton(text=tr(lang, "save"), callback_data=f"favorite:{greeting_id}"), InlineKeyboardButton(text="📋 Nusxalash / Copy", callback_data=f"copy:{greeting_id}"), InlineKeyboardButton(text=tr(lang, "share"), callback_data=f"share:{greeting_id}")],
        [InlineKeyboardButton(text="🖼 E-card", callback_data=f"ecard:{greeting_id}"), InlineKeyboardButton(text="🎙 Audio", callback_data=f"audio:{greeting_id}"), InlineKeyboardButton(text="🎬 Video", callback_data=f"video:{greeting_id}")],
        [InlineKeyboardButton(text=tr(lang, "home"), callback_data="home")],
    ])


def audio_keyboard(greeting_id: str, language: str = "uz") -> InlineKeyboardMarkup:
    speeds = [0.8, 1.0, 1.2]
    if settings.tts_provider.lower() == "edge":
        language_key = "uz" if language.startswith("uz") else language
        labels = {
            "uz": [("Madina · ayol", "female"), ("Sardor · erkak", "male")],
            "ru": [("Светлана · женский", "female"), ("Дмитрий · мужской", "male")],
            "en": [("Aria · US", "female"), ("Guy · US", "male"), ("Jenny · US", "female_2"), ("Hollie · UK", "british")],
        }.get(language_key, [("Female", "female")])
        default_voice = "female"
    else:
        labels = [(voice.title(), voice) for voice in ["alloy", "echo", "fable", "onyx", "nova", "shimmer"]]
        default_voice = "nova"
    buttons = [
        [InlineKeyboardButton(text=f"🎙 {label}", callback_data=f"audio_voice:{greeting_id}:{voice}:1.0") for label, voice in labels[index:index + 2]]
        for index in range(0, len(labels), 2)
    ]
    buttons.append([InlineKeyboardButton(text=f"Tezlik {speed:g}×", callback_data=f"audio_voice:{greeting_id}:{default_voice}:{speed}") for speed in speeds])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def video_keyboard(greeting_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="📱 9:16", callback_data=f"video_aspect:{greeting_id}:portrait"),
        InlineKeyboardButton(text="🖥 16:9", callback_data=f"video_aspect:{greeting_id}:landscape"),
    ]])
