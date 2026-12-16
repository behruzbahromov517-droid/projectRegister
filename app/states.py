from aiogram.fsm.state import State, StatesGroup


class CreateGreeting(StatesGroup):
    recipient = State()
    relationship = State()
    occasion = State()
    traits = State()
    style = State()
    language = State()
    format = State()


class AddDate(StatesGroup):
    title = State()
    event_date = State()
    remind_days = State()
    reminder_time = State()
