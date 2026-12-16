# TABRIK AI project guidance

- Python 3.12+, aiogram 3, SQLAlchemy 2 async, Pydantic Settings.
- Keep Telegram handlers thin; put business logic and external provider calls in `app/services`.
- Read secrets only from environment settings; never log tokens, payment data, or full user data.
- The 11 keys and order in `app/categories.py` are fixed; do not remove or rename them.
- External AI/TTS/payment functions must handle missing credentials and provider failures explicitly.
- Use async database sessions and parameterized SQLAlchemy statements.
- Run tests with `pytest`; keep third-party APIs mocked in unit tests.
