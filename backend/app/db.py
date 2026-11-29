"""Тонкий слой работы с БД: PostgreSQL в продакшене, SQLite для разработки.

SQL пишется один раз с именованными параметрами (:name); для PostgreSQL они
автоматически переводятся в %(name)s. Время хранится в секундах UTC (BIGINT),
поэтому сравнения одинаково работают в обеих БД.
"""
import re
import sqlite3
import threading
from contextlib import contextmanager

from . import config

IS_PG = config.DATABASE_URL.startswith(("postgres://", "postgresql://"))
_PARAM = re.compile(r"(?<![:\w]):([A-Za-z_]\w*)")


class IntegrityError(Exception):
    """Нарушение ограничения БД (уникальность, check)."""


class Conn:
    def __init__(self, raw):
        self.raw = raw

    def _sql(self, sql: str) -> str:
        return _PARAM.sub(r"%(\1)s", sql) if IS_PG else sql

    def _cursor(self, sql, params):
        try:
            if IS_PG:
                cur = self.raw.cursor()
                cur.execute(self._sql(sql), params or {})
            else:
                cur = self.raw.execute(sql, params or {})
            return cur
        except sqlite3.IntegrityError as e:
            raise IntegrityError(str(e)) from e
        except Exception as e:  # psycopg2.IntegrityError без жёсткой зависимости
            if type(e).__name__ in ("IntegrityError", "UniqueViolation", "CheckViolation"):
                raise IntegrityError(str(e)) from e
            raise

    def execute(self, sql, params=None) -> int:
        cur = self._cursor(sql, params)
        return cur.rowcount

    def one(self, sql, params=None):
        cur = self._cursor(sql, params)
        row = cur.fetchone()
        return dict(row) if row is not None else None

    def all(self, sql, params=None):
        cur = self._cursor(sql, params)
        return [dict(r) for r in cur.fetchall()]


# ---------- пул соединений ----------
_pg_pool = None
_pool_lock = threading.Lock()


def _pg_conn():
    global _pg_pool
    import psycopg2
    import psycopg2.extras
    import psycopg2.pool

    with _pool_lock:
        if _pg_pool is None:
            _pg_pool = psycopg2.pool.ThreadedConnectionPool(
                1, 20, config.DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor
            )
    return _pg_pool.getconn()


def _sqlite_path() -> str:
    return config.DATABASE_URL.split("sqlite:///", 1)[1] or "lastbite.db"


def _sqlite_conn():
    raw = sqlite3.connect(_sqlite_path(), timeout=15, isolation_level=None, check_same_thread=False)
    raw.row_factory = sqlite3.Row
    raw.execute("PRAGMA foreign_keys = ON")
    raw.execute("PRAGMA busy_timeout = 15000")
    return raw


@contextmanager
def tx(write: bool = False):
    """Транзакция. write=True для SQLite берёт блокировку записи сразу
    (BEGIN IMMEDIATE), чтобы исключить гонки при бронировании. В PostgreSQL
    атомарность бронирования обеспечивает UPDATE ... WHERE quantity_left >= :q."""
    if IS_PG:
        raw = _pg_conn()
        try:
            yield Conn(raw)
            raw.commit()
        except BaseException:
            raw.rollback()
            raise
        finally:
            _pg_pool.putconn(raw)
    else:
        raw = _sqlite_conn()
        try:
            raw.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield Conn(raw)
            raw.execute("COMMIT")
        except BaseException:
            if raw.in_transaction:
                raw.execute("ROLLBACK")
            raise
        finally:
            raw.close()


# ---------- схема ----------
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id {pk},
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('customer', 'partner')),
    deleted INTEGER NOT NULL DEFAULT 0,
    created_at BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS venues (
    id {pk},
    owner_id BIGINT NOT NULL REFERENCES users(id),
    name TEXT NOT NULL,
    address TEXT NOT NULL,
    phone TEXT,
    description TEXT,
    latitude REAL,
    longitude REAL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    created_at BIGINT NOT NULL
);
CREATE INDEX IF NOT EXISTS venues_owner ON venues(owner_id);

CREATE TABLE IF NOT EXISTS listings (
    id {pk},
    venue_id BIGINT NOT NULL REFERENCES venues(id),
    title TEXT NOT NULL,
    description TEXT,
    original_price INTEGER NOT NULL CHECK (original_price > 0),
    price INTEGER NOT NULL CHECK (price > 0),
    quantity_total INTEGER NOT NULL CHECK (quantity_total > 0),
    quantity_left INTEGER NOT NULL CHECK (quantity_left >= 0),
    pickup_start BIGINT NOT NULL,
    pickup_end BIGINT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    created_at BIGINT NOT NULL,
    CHECK (pickup_end > pickup_start),
    CHECK (quantity_left <= quantity_total)
);
CREATE INDEX IF NOT EXISTS listings_feed ON listings(active, pickup_end);
CREATE INDEX IF NOT EXISTS listings_venue ON listings(venue_id);

CREATE TABLE IF NOT EXISTS bookings (
    id {pk},
    user_id BIGINT NOT NULL REFERENCES users(id),
    listing_id BIGINT NOT NULL REFERENCES listings(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price INTEGER NOT NULL,
    code TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL CHECK (status IN ('active', 'picked_up', 'cancelled')),
    created_at BIGINT NOT NULL,
    updated_at BIGINT NOT NULL
);
-- Защита от повторной брони: у пользователя не больше одной активной брони на бокс.
CREATE UNIQUE INDEX IF NOT EXISTS bookings_one_active
    ON bookings(user_id, listing_id) WHERE status = 'active';
CREATE INDEX IF NOT EXISTS bookings_user ON bookings(user_id);
CREATE INDEX IF NOT EXISTS bookings_listing ON bookings(listing_id);

CREATE TABLE IF NOT EXISTS favorites (
    user_id BIGINT NOT NULL REFERENCES users(id),
    venue_id BIGINT NOT NULL REFERENCES venues(id),
    created_at BIGINT NOT NULL,
    PRIMARY KEY (user_id, venue_id)
);

CREATE TABLE IF NOT EXISTS push_tokens (
    token TEXT PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id),
    updated_at BIGINT NOT NULL
);
"""


def init_db():
    pk = "BIGSERIAL PRIMARY KEY" if IS_PG else "INTEGER PRIMARY KEY AUTOINCREMENT"
    ddl = SCHEMA.replace("{pk}", pk)
    statements = [s.strip() for s in ddl.split(";") if s.strip() and not s.strip().startswith("--")]
    if not IS_PG:
        raw = _sqlite_conn()
        raw.execute("PRAGMA journal_mode = WAL")
        raw.close()
    with tx(write=True) as db:
        for stmt in statements:
            # убираем строки-комментарии внутри блока
            body = "\n".join(line for line in stmt.splitlines() if not line.strip().startswith("--"))
            if body.strip():
                db.execute(body)
