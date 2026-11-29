"""LastBite API — сервер для мобильного приложения (iOS / Android).

Запуск: uvicorn app.main:app --host 0.0.0.0 --port 8000
"""
import contextlib
import time
from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import AwareDatetime, BaseModel, Field, ValidationError, field_validator
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from . import config, db, push
from .security import hash_password, make_token, pickup_code, read_token, verify_password


# ======================================================================
#  Инфраструктура
# ======================================================================
class ApiError(Exception):
    def __init__(self, status: int, detail: str):
        self.status = status
        self.detail = detail


def now() -> int:
    return int(time.time())


def iso(ts: Optional[int]) -> Optional[str]:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def _current_user(request: Request, conn: db.Conn):
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        raise ApiError(401, "Нужно войти в аккаунт")
    user_id = read_token(header[7:].strip())
    if user_id is None:
        raise ApiError(401, "Сессия истекла, войдите снова")
    user = conn.one("SELECT * FROM users WHERE id = :id AND deleted = 0", {"id": user_id})
    if not user:
        raise ApiError(401, "Аккаунт не найден")
    user["is_admin"] = user["email"].lower() in config.ADMIN_EMAILS
    return user


def endpoint(model=None, auth: Optional[str] = "any", write: bool = False):
    """auth: None — без входа, 'any' — любой пользователь, 'customer' / 'partner' / 'admin'."""

    def decorator(fn):
        async def handler(request: Request):
            body = None
            try:
                if model is not None:
                    try:
                        raw = await request.json()
                    except Exception:
                        raise ApiError(400, "Некорректный запрос")
                    try:
                        body = model.model_validate(raw)
                    except ValidationError as e:
                        first = e.errors()[0]
                        field = ".".join(str(x) for x in first.get("loc", []))
                        msg = first.get("msg", "Ошибка в данных").replace("Value error, ", "")
                        raise ApiError(422, f"{field}: {msg}" if field else msg)
                result = await run_in_threadpool(_run, fn, request, body, auth, write)
                status = 200
                if isinstance(result, tuple):
                    result, status = result
                return JSONResponse(result, status_code=status)
            except ApiError as e:
                return JSONResponse({"detail": e.detail}, status_code=e.status)

        return handler

    return decorator


def _run(fn, request, body, auth, write):
    with db.tx(write=write) as conn:
        user = None
        if auth is not None:
            user = _current_user(request, conn)
            if auth == "admin" and not user["is_admin"]:
                raise ApiError(403, "Только для администраторов")
            if auth in ("customer", "partner") and user["role"] != auth:
                raise ApiError(403, "Недоступно для этой роли")
        return fn(request=request, body=body, user=user, db=conn)


def path_int(request: Request, name: str) -> int:
    try:
        return int(request.path_params[name])
    except (KeyError, ValueError):
        raise ApiError(404, "Не найдено")


# ======================================================================
#  Схемы входных данных
# ======================================================================
class RegisterIn(BaseModel):
    email: str = Field(min_length=5, max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=80)
    role: Literal["customer", "partner"] = "customer"


class LoginIn(BaseModel):
    email: str
    password: str


class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class PushTokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=300)


class VenueIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    address: str = Field(min_length=3, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=30)
    description: Optional[str] = Field(default=None, max_length=500)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)


class ListingIn(BaseModel):
    venue_id: int
    title: str = Field(min_length=2, max_length=80)
    description: Optional[str] = Field(default=None, max_length=500)
    original_price: int = Field(gt=0, le=1_000_000)
    price: int = Field(gt=0, le=1_000_000)
    quantity: int = Field(ge=1, le=100)
    pickup_start: AwareDatetime
    pickup_end: AwareDatetime

    @field_validator("price")
    @classmethod
    def price_not_above_original(cls, v, info):
        original = info.data.get("original_price")
        if original is not None and v > original:
            raise ValueError("цена со скидкой не может быть выше обычной")
        return v


class BookingIn(BaseModel):
    listing_id: int
    quantity: int = Field(default=1, ge=1, le=config.MAX_BOXES_PER_BOOKING)


class RedeemIn(BaseModel):
    code: str = Field(min_length=4, max_length=12)


# ======================================================================
#  Представления
# ======================================================================
def user_out(u):
    return {"id": u["id"], "email": u["email"], "name": u["name"], "role": u["role"], "is_admin": u.get("is_admin", False)}


def venue_out(v):
    return {
        "id": v["id"], "name": v["name"], "address": v["address"], "phone": v.get("phone"),
        "description": v.get("description"), "latitude": v.get("latitude"), "longitude": v.get("longitude"),
        "status": v.get("status"),
    }


def listing_out(r):
    discount = round(100 * (1 - r["price"] / r["original_price"])) if r["original_price"] else 0
    out = {
        "id": r["id"], "venue_id": r["venue_id"], "title": r["title"], "description": r.get("description"),
        "original_price": r["original_price"], "price": r["price"], "discount_percent": discount,
        "quantity_total": r["quantity_total"], "quantity_left": r["quantity_left"],
        "pickup_start": iso(r["pickup_start"]), "pickup_end": iso(r["pickup_end"]),
        "active": bool(r["active"]),
    }
    if "venue_name" in r:
        out["venue"] = {
            "id": r["venue_id"], "name": r["venue_name"], "address": r["venue_address"],
            "latitude": r.get("venue_latitude"), "longitude": r.get("venue_longitude"),
        }
    if "is_favorite" in r:
        out["is_favorite"] = bool(r["is_favorite"])
    return out


def booking_status(r):
    if r["status"] == "active" and r["pickup_end"] <= now():
        return "expired"
    return r["status"]


def booking_out(r):
    return {
        "id": r["id"], "code": r["code"], "quantity": r["quantity"], "status": booking_status(r),
        "total_price": r["unit_price"] * r["quantity"], "created_at": iso(r["created_at"]),
        "listing": {
            "id": r["listing_id"], "title": r["title"],
            "pickup_start": iso(r["pickup_start"]), "pickup_end": iso(r["pickup_end"]),
        },
        "venue": {"id": r["venue_id"], "name": r["venue_name"], "address": r["venue_address"], "phone": r.get("venue_phone")},
        **({"customer_name": r["customer_name"]} if "customer_name" in r else {}),
    }


LISTING_SELECT = """
SELECT l.*, v.name AS venue_name, v.address AS venue_address,
       v.latitude AS venue_latitude, v.longitude AS venue_longitude,
       CASE WHEN f.user_id IS NULL THEN 0 ELSE 1 END AS is_favorite
FROM listings l
JOIN venues v ON v.id = l.venue_id
LEFT JOIN favorites f ON f.venue_id = v.id AND f.user_id = :uid
"""

BOOKING_SELECT = """
SELECT b.*, l.title, l.pickup_start, l.pickup_end, l.venue_id,
       v.name AS venue_name, v.address AS venue_address, v.phone AS venue_phone,
       u.name AS customer_name
FROM bookings b
JOIN listings l ON l.id = b.listing_id
JOIN venues v ON v.id = l.venue_id
JOIN users u ON u.id = b.user_id
"""


# ======================================================================
#  Аккаунт
# ======================================================================
@endpoint(auth=None)
def health(**_):
    return {"ok": True, "time": iso(now())}


@endpoint(RegisterIn, auth=None, write=True)
def register(body: RegisterIn, db, **_):
    email = body.email.strip().lower()
    if db.one("SELECT id FROM users WHERE email = :e", {"e": email}):
        raise ApiError(409, "Этот email уже зарегистрирован")
    user = db.one(
        "INSERT INTO users (email, name, password_hash, role, created_at) "
        "VALUES (:e, :n, :p, :r, :t) RETURNING *",
        {"e": email, "n": body.name.strip(), "p": hash_password(body.password), "r": body.role, "t": now()},
    )
    user["is_admin"] = email in config.ADMIN_EMAILS
    return {"token": make_token(user["id"]), "user": user_out(user)}, 201


@endpoint(LoginIn, auth=None)
def login(body: LoginIn, db, **_):
    user = db.one("SELECT * FROM users WHERE email = :e AND deleted = 0", {"e": body.email.strip().lower()})
    if not user or not verify_password(body.password, user["password_hash"]):
        raise ApiError(401, "Неверный email или пароль")
    user["is_admin"] = user["email"] in config.ADMIN_EMAILS
    return {"token": make_token(user["id"]), "user": user_out(user)}


@endpoint()
def me(user, **_):
    return user_out(user)


@endpoint(ProfileIn, write=True)
def update_me(body: ProfileIn, user, db, **_):
    db.execute("UPDATE users SET name = :n WHERE id = :id", {"n": body.name.strip(), "id": user["id"]})
    user["name"] = body.name.strip()
    return user_out(user)


@endpoint(write=True)
def delete_me(user, db, **_):
    """Удаление аккаунта (обязательно для публикации в App Store)."""
    uid, t = user["id"], now()
    active = db.all("SELECT id, listing_id, quantity FROM bookings WHERE user_id = :u AND status = 'active'", {"u": uid})
    for b in active:
        db.execute("UPDATE bookings SET status = 'cancelled', updated_at = :t WHERE id = :id", {"t": t, "id": b["id"]})
        db.execute("UPDATE listings SET quantity_left = quantity_left + :q WHERE id = :id", {"q": b["quantity"], "id": b["listing_id"]})
    if user["role"] == "partner":
        db.execute("UPDATE listings SET active = 0 WHERE venue_id IN (SELECT id FROM venues WHERE owner_id = :u)", {"u": uid})
        db.execute("UPDATE venues SET status = 'rejected' WHERE owner_id = :u", {"u": uid})
    db.execute("DELETE FROM favorites WHERE user_id = :u", {"u": uid})
    db.execute("DELETE FROM push_tokens WHERE user_id = :u", {"u": uid})
    db.execute(
        "UPDATE users SET deleted = 1, email = :e, name = 'Удалённый пользователь', password_hash = '' WHERE id = :u",
        {"e": f"deleted-{uid}@deleted.lastbite", "u": uid},
    )
    return {"ok": True}


@endpoint(PushTokenIn, write=True)
def save_push_token(body: PushTokenIn, user, db, **_):
    db.execute(
        "INSERT INTO push_tokens (token, user_id, updated_at) VALUES (:t, :u, :n) "
        "ON CONFLICT (token) DO UPDATE SET user_id = excluded.user_id, updated_at = excluded.updated_at",
        {"t": body.token, "u": user["id"], "n": now()},
    )
    return {"ok": True}


# ======================================================================
#  Покупатель: витрина, брони, избранное
# ======================================================================
@endpoint()
def list_listings(request: Request, user, db, **_):
    favorites_only = request.query_params.get("favorites") in ("1", "true")
    sql = LISTING_SELECT + """
        WHERE l.active = 1 AND v.status = 'approved' AND l.quantity_left > 0 AND l.pickup_end > :now
    """
    if favorites_only:
        sql += " AND f.user_id IS NOT NULL"
    sql += " ORDER BY l.pickup_end ASC LIMIT 200"
    rows = db.all(sql, {"uid": user["id"], "now": now()})
    return [listing_out(r) for r in rows]


@endpoint()
def get_listing(request: Request, user, db, **_):
    lid = path_int(request, "listing_id")
    row = db.one(LISTING_SELECT + " WHERE l.id = :id", {"uid": user["id"], "id": lid})
    if not row:
        raise ApiError(404, "Бокс не найден")
    out = listing_out(row)
    mine = db.one(
        "SELECT id FROM bookings WHERE user_id = :u AND listing_id = :l AND status = 'active'",
        {"u": user["id"], "l": lid},
    )
    out["my_booking_id"] = mine["id"] if mine else None
    return out


@endpoint(BookingIn, auth="customer", write=True)
def create_booking(body: BookingIn, user, db, **_):
    t = now()
    # 1. Повторная бронь того же бокса — запрещена.
    if db.one(
        "SELECT id FROM bookings WHERE user_id = :u AND listing_id = :l AND status = 'active'",
        {"u": user["id"], "l": body.listing_id},
    ):
        raise ApiError(409, "У вас уже есть бронь этого бокса")

    # 2. Атомарное списание: условие quantity_left >= :q проверяется в момент
    #    UPDATE, поэтому два одновременных запроса не уведут количество в минус.
    listing = db.one(
        """
        UPDATE listings SET quantity_left = quantity_left - :q
        WHERE id = :id AND active = 1 AND quantity_left >= :q AND pickup_end > :now
          AND venue_id IN (SELECT id FROM venues WHERE status = 'approved')
        RETURNING id, venue_id, title, price, quantity_left
        """,
        {"q": body.quantity, "id": body.listing_id, "now": t},
    )
    if not listing:
        exists = db.one("SELECT quantity_left, pickup_end, active FROM listings WHERE id = :id", {"id": body.listing_id})
        if not exists:
            raise ApiError(404, "Бокс не найден")
        if not exists["active"] or exists["pickup_end"] <= t:
            raise ApiError(409, "Бронирование этого бокса уже закрыто")
        if exists["quantity_left"] > 0:
            raise ApiError(409, f"Осталось только {exists['quantity_left']} шт.")
        raise ApiError(409, "Боксы закончились")

    # 3. Бронь с криптостойким кодом выдачи. Уникальный индекс — последняя линия
    #    защиты: при конфликте транзакция откатится вместе со списанием.
    try:
        booking = db.one(
            "INSERT INTO bookings (user_id, listing_id, quantity, unit_price, code, status, created_at, updated_at) "
            "VALUES (:u, :l, :q, :p, :c, 'active', :t, :t) RETURNING id",
            {"u": user["id"], "l": listing["id"], "q": body.quantity, "p": listing["price"], "c": pickup_code(), "t": t},
        )
    except db_module.IntegrityError:
        raise ApiError(409, "Не удалось оформить бронь, попробуйте ещё раз")

    owner = db.one("SELECT owner_id FROM venues WHERE id = :v", {"v": listing["venue_id"]})
    push.notify([owner["owner_id"]], "Новая бронь", f"{listing['title']} × {body.quantity}", {"type": "partner_booking"})

    row = db.one(BOOKING_SELECT + " WHERE b.id = :id", {"id": booking["id"]})
    return booking_out(row), 201


db_module = db  # внутри обработчиков имя db занято соединением


@endpoint(auth="customer")
def my_bookings(user, db, **_):
    rows = db.all(BOOKING_SELECT + " WHERE b.user_id = :u ORDER BY b.created_at DESC LIMIT 100", {"u": user["id"]})
    return [booking_out(r) for r in rows]


@endpoint(auth="customer", write=True)
def cancel_booking(request: Request, user, db, **_):
    bid = path_int(request, "booking_id")
    row = db.one(BOOKING_SELECT + " WHERE b.id = :id AND b.user_id = :u", {"id": bid, "u": user["id"]})
    if not row:
        raise ApiError(404, "Бронь не найдена")
    if row["status"] != "active":
        raise ApiError(409, "Эту бронь уже нельзя отменить")
    if row["pickup_end"] <= now():
        raise ApiError(409, "Время выдачи прошло — отмена недоступна")
    changed = db.execute(
        "UPDATE bookings SET status = 'cancelled', updated_at = :t WHERE id = :id AND status = 'active'",
        {"t": now(), "id": bid},
    )
    if changed:
        # Возвращаем боксы в продажу.
        db.execute("UPDATE listings SET quantity_left = quantity_left + :q WHERE id = :l", {"q": row["quantity"], "l": row["listing_id"]})
    row["status"] = "cancelled"
    return booking_out(row)


@endpoint()
def list_favorites(user, db, **_):
    rows = db.all(
        "SELECT v.* FROM favorites f JOIN venues v ON v.id = f.venue_id "
        "WHERE f.user_id = :u AND v.status = 'approved' ORDER BY f.created_at DESC",
        {"u": user["id"]},
    )
    return [venue_out(v) for v in rows]


@endpoint(write=True)
def add_favorite(request: Request, user, db, **_):
    vid = path_int(request, "venue_id")
    if not db.one("SELECT id FROM venues WHERE id = :v AND status = 'approved'", {"v": vid}):
        raise ApiError(404, "Заведение не найдено")
    db.execute(
        "INSERT INTO favorites (user_id, venue_id, created_at) VALUES (:u, :v, :t) ON CONFLICT (user_id, venue_id) DO NOTHING",
        {"u": user["id"], "v": vid, "t": now()},
    )
    return {"ok": True, "is_favorite": True}


@endpoint(write=True)
def remove_favorite(request: Request, user, db, **_):
    vid = path_int(request, "venue_id")
    db.execute("DELETE FROM favorites WHERE user_id = :u AND venue_id = :v", {"u": user["id"], "v": vid})
    return {"ok": True, "is_favorite": False}


# ======================================================================
#  Заведение (партнёр)
# ======================================================================
def _own_venue(db, user, venue_id):
    v = db.one("SELECT * FROM venues WHERE id = :v AND owner_id = :u", {"v": venue_id, "u": user["id"]})
    if not v:
        raise ApiError(404, "Заведение не найдено")
    return v


@endpoint(auth="partner")
def partner_venues(user, db, **_):
    rows = db.all("SELECT * FROM venues WHERE owner_id = :u ORDER BY id", {"u": user["id"]})
    return [venue_out(v) for v in rows]


@endpoint(VenueIn, auth="partner", write=True)
def partner_create_venue(body: VenueIn, user, db, **_):
    status = "approved" if config.AUTO_APPROVE_VENUES else "pending"
    v = db.one(
        "INSERT INTO venues (owner_id, name, address, phone, description, latitude, longitude, status, created_at) "
        "VALUES (:u, :n, :a, :p, :d, :lat, :lon, :s, :t) RETURNING *",
        {"u": user["id"], "n": body.name.strip(), "a": body.address.strip(), "p": body.phone, "d": body.description,
         "lat": body.latitude, "lon": body.longitude, "s": status, "t": now()},
    )
    if status == "pending":
        admins = db.all("SELECT id, email FROM users WHERE deleted = 0", {})
        admin_ids = [a["id"] for a in admins if a["email"] in config.ADMIN_EMAILS]
        push.notify(admin_ids, "Новое заведение на модерации", v["name"])
    return venue_out(v), 201


@endpoint(VenueIn, auth="partner", write=True)
def partner_update_venue(request: Request, body: VenueIn, user, db, **_):
    v = _own_venue(db, user, path_int(request, "venue_id"))
    row = db.one(
        "UPDATE venues SET name = :n, address = :a, phone = :p, description = :d, latitude = :lat, longitude = :lon "
        "WHERE id = :id RETURNING *",
        {"n": body.name.strip(), "a": body.address.strip(), "p": body.phone, "d": body.description,
         "lat": body.latitude, "lon": body.longitude, "id": v["id"]},
    )
    return venue_out(row)


@endpoint(auth="partner")
def partner_listings(user, db, **_):
    rows = db.all(
        "SELECT l.*, v.name AS venue_name, v.address AS venue_address, v.latitude AS venue_latitude, "
        "v.longitude AS venue_longitude FROM listings l JOIN venues v ON v.id = l.venue_id "
        "WHERE v.owner_id = :u ORDER BY l.pickup_end DESC LIMIT 100",
        {"u": user["id"]},
    )
    out = []
    for r in rows:
        item = listing_out(r)
        item["expired"] = r["pickup_end"] <= now()
        out.append(item)
    return out


@endpoint(ListingIn, auth="partner", write=True)
def partner_create_listing(body: ListingIn, user, db, **_):
    venue = _own_venue(db, user, body.venue_id)
    if venue["status"] == "rejected":
        raise ApiError(403, "Заведение не прошло модерацию")
    start, end, t = int(body.pickup_start.timestamp()), int(body.pickup_end.timestamp()), now()
    # Валидация окна выдачи
    if end <= start:
        raise ApiError(422, "Окончание выдачи должно быть позже начала")
    if end < t + config.MIN_MINUTES_BEFORE_END * 60:
        raise ApiError(422, "Окно выдачи уже прошло или заканчивается слишком скоро")
    if end - start > config.MAX_WINDOW_HOURS * 3600:
        raise ApiError(422, f"Окно выдачи не может быть длиннее {config.MAX_WINDOW_HOURS} часов")
    if start > t + config.MAX_DAYS_AHEAD * 86400:
        raise ApiError(422, f"Можно публиковать не дальше чем на {config.MAX_DAYS_AHEAD} дней вперёд")

    row = db.one(
        "INSERT INTO listings (venue_id, title, description, original_price, price, quantity_total, quantity_left, "
        "pickup_start, pickup_end, active, created_at) VALUES (:v, :ti, :d, :op, :p, :q, :q, :s, :e, 1, :t) RETURNING *",
        {"v": venue["id"], "ti": body.title.strip(), "d": body.description, "op": body.original_price, "p": body.price,
         "q": body.quantity, "s": start, "e": end, "t": t},
    )
    if venue["status"] == "approved":
        fans = db.all("SELECT user_id FROM favorites WHERE venue_id = :v", {"v": venue["id"]})
        push.notify([f["user_id"] for f in fans], venue["name"], f"Новый бокс: {row['title']} за {row['price']} ₸",
                    {"type": "listing", "listing_id": row["id"]})
    return listing_out(row), 201


@endpoint(auth="partner", write=True)
def partner_close_listing(request: Request, user, db, **_):
    lid = path_int(request, "listing_id")
    row = db.one(
        "SELECT l.* FROM listings l JOIN venues v ON v.id = l.venue_id WHERE l.id = :id AND v.owner_id = :u",
        {"id": lid, "u": user["id"]},
    )
    if not row:
        raise ApiError(404, "Бокс не найден")
    db.execute("UPDATE listings SET active = 0 WHERE id = :id", {"id": lid})
    row["active"] = 0
    # Уже оформленные брони остаются в силе — их нужно выдать.
    return listing_out(row)


@endpoint(auth="partner")
def partner_bookings(request: Request, user, db, **_):
    status = request.query_params.get("status")
    sql = BOOKING_SELECT + " WHERE v.owner_id = :u"
    params = {"u": user["id"]}
    if status in ("active", "picked_up", "cancelled"):
        sql += " AND b.status = :s"
        params["s"] = status
    sql += " ORDER BY l.pickup_start ASC, b.created_at ASC LIMIT 200"
    return [booking_out(r) for r in db.all(sql, params)]


@endpoint(RedeemIn, auth="partner", write=True)
def partner_redeem(body: RedeemIn, user, db, **_):
    code = body.code.strip().upper().replace(" ", "")
    row = db.one(BOOKING_SELECT + " WHERE b.code = :c AND v.owner_id = :u", {"c": code, "u": user["id"]})
    if not row:
        raise ApiError(404, "Код не найден")
    if row["status"] == "picked_up":
        raise ApiError(409, "Этот заказ уже выдан")
    if row["status"] == "cancelled":
        raise ApiError(409, "Бронь была отменена покупателем")
    db.execute("UPDATE bookings SET status = 'picked_up', updated_at = :t WHERE id = :id", {"t": now(), "id": row["id"]})
    row["status"] = "picked_up"
    return booking_out(row)


# ======================================================================
#  Администратор
# ======================================================================
@endpoint(auth="admin")
def admin_venues(request: Request, db, **_):
    status = request.query_params.get("status", "pending")
    rows = db.all(
        "SELECT v.*, u.email AS owner_email FROM venues v JOIN users u ON u.id = v.owner_id "
        "WHERE v.status = :s ORDER BY v.created_at", {"s": status},
    )
    return [{**venue_out(v), "owner_email": v["owner_email"]} for v in rows]


def _set_venue_status(request, db, status):
    vid = path_int(request, "venue_id")
    row = db.one("UPDATE venues SET status = :s WHERE id = :id RETURNING *", {"s": status, "id": vid})
    if not row:
        raise ApiError(404, "Заведение не найдено")
    title = "Заведение одобрено" if status == "approved" else "Заведение отклонено"
    push.notify([row["owner_id"]], title, row["name"])
    return venue_out(row)


@endpoint(auth="admin", write=True)
def admin_approve(request: Request, db, **_):
    return _set_venue_status(request, db, "approved")


@endpoint(auth="admin", write=True)
def admin_reject(request: Request, db, **_):
    return _set_venue_status(request, db, "rejected")


# ======================================================================
#  Приложение
# ======================================================================
routes = [
    Route("/health", health, methods=["GET"]),
    Route("/auth/register", register, methods=["POST"]),
    Route("/auth/login", login, methods=["POST"]),
    Route("/me", me, methods=["GET"]),
    Route("/me", update_me, methods=["PATCH"]),
    Route("/me", delete_me, methods=["DELETE"]),
    Route("/me/push-token", save_push_token, methods=["POST"]),
    Route("/listings", list_listings, methods=["GET"]),
    Route("/listings/{listing_id:int}", get_listing, methods=["GET"]),
    Route("/bookings", create_booking, methods=["POST"]),
    Route("/bookings", my_bookings, methods=["GET"]),
    Route("/bookings/{booking_id:int}/cancel", cancel_booking, methods=["POST"]),
    Route("/favorites", list_favorites, methods=["GET"]),
    Route("/favorites/{venue_id:int}", add_favorite, methods=["PUT"]),
    Route("/favorites/{venue_id:int}", remove_favorite, methods=["DELETE"]),
    Route("/partner/venues", partner_venues, methods=["GET"]),
    Route("/partner/venues", partner_create_venue, methods=["POST"]),
    Route("/partner/venues/{venue_id:int}", partner_update_venue, methods=["PUT"]),
    Route("/partner/listings", partner_listings, methods=["GET"]),
    Route("/partner/listings", partner_create_listing, methods=["POST"]),
    Route("/partner/listings/{listing_id:int}/close", partner_close_listing, methods=["POST"]),
    Route("/partner/bookings", partner_bookings, methods=["GET"]),
    Route("/partner/redeem", partner_redeem, methods=["POST"]),
    Route("/admin/venues", admin_venues, methods=["GET"]),
    Route("/admin/venues/{venue_id:int}/approve", admin_approve, methods=["POST"]),
    Route("/admin/venues/{venue_id:int}/reject", admin_reject, methods=["POST"]),
]

@contextlib.asynccontextmanager
async def lifespan(_app):
    await run_in_threadpool(db.init_db)
    yield


app = Starlette(
    routes=routes,
    middleware=[Middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])],
    lifespan=lifespan,
)
