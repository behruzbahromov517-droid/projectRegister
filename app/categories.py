from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Category:
    key: str
    emoji: str
    uz: str
    ru: str
    en: str
    prompt_hint: str

    def label(self, language: str = "uz") -> str:
        return f"{self.emoji} {getattr(self, language, self.uz)}"


CATEGORIES = (
    Category("birthday", "🎂", "Tug‘ilgan kun", "День рождения", "Birthday", "birthday celebration"),
    Category("wedding", "💍", "To‘y va nikoh", "Свадьба и брак", "Wedding", "wedding and marriage"),
    Category("romance", "❤️", "Sevgi va romantik tabriklar", "Любовь и романтика", "Love and romance", "romantic affection"),
    Category("parents", "👩‍👦", "Ona va ota uchun", "Для мамы и папы", "For parents", "gratitude to a parent"),
    Category("family", "👨‍👩‍👧", "Oila a'zolari uchun", "Для членов семьи", "For family", "warm family bond"),
    Category("graduation", "🎓", "Bitiruv va diplom", "Выпускной и диплом", "Graduation", "graduation achievement"),
    Category("achievement", "🏆", "G‘alaba va yutuqlar", "Победы и достижения", "Wins and achievements", "recognition of an achievement"),
    Category("teacher", "💐", "Ustoz va o‘qituvchilar uchun", "Для учителей и наставников", "For teachers", "gratitude to an educator"),
    Category("work", "👨‍💼", "Hamkasblar va rahbarlar uchun", "Для коллег и руководителей", "For colleagues and managers", "respectful workplace greeting"),
    Category("holiday", "🌙", "Ramazon va Hayit", "Рамадан и Ид", "Ramadan and Eid", "respectful Ramadan or Eid wishes"),
    Category("new_year", "🎄", "Yangi yil", "Новый год", "New Year", "New Year wishes"),
)
CATEGORY_BY_KEY = {category.key: category for category in CATEGORIES}
assert len(CATEGORIES) == 11
