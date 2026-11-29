"""Настройки сервера LastBite. Всё задаётся переменными окружения."""
import os
import secrets
import sys


def _bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


APP_ENV = os.environ.get("APP_ENV", "development")
IS_PROD = APP_ENV == "production"

# postgresql://user:pass@host:5432/db  — в продакшене обязательно PostgreSQL.
# sqlite:///lastbite.db — только для локальной разработки и тестов.
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///lastbite.db")

JWT_SECRET = os.environ.get("JWT_SECRET", "")
if not JWT_SECRET:
    if IS_PROD:
        sys.exit("JWT_SECRET обязателен в продакшене (APP_ENV=production).")
    JWT_SECRET = secrets.token_urlsafe(32)
    print("[lastbite] JWT_SECRET не задан — сгенерирован временный (токены сбросятся при перезапуске).")

TOKEN_TTL_DAYS = int(os.environ.get("TOKEN_TTL_DAYS", "30"))

# Несколько администраторов через запятую: ADMIN_EMAILS=a@x.kz,b@y.kz
ADMIN_EMAILS = {e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()}

# Если админов нет — модерировать заведения некому, поэтому одобряем сразу.
AUTO_APPROVE_VENUES = _bool("AUTO_APPROVE_VENUES", default=not ADMIN_EMAILS)

PUSH_ENABLED = _bool("PUSH_ENABLED", default=True)

# Правила для окна выдачи
MIN_MINUTES_BEFORE_END = 5      # окно должно заканчиваться минимум через 5 минут
MAX_WINDOW_HOURS = 12           # окно выдачи не длиннее 12 часов
MAX_DAYS_AHEAD = 7              # публиковать не дальше чем на неделю вперёд
MAX_BOXES_PER_BOOKING = 5
