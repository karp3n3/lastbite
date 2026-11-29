"""Демо-данные для локальной проверки приложения.

    python seed.py

Создаёт:
  покупатель  buyer@demo.kz   / demo12345
  заведение   cafe@demo.kz    / demo12345  (кофейня с двумя боксами на сегодня)
"""
import time

from app import db
from app.security import hash_password


def main():
    db.init_db()
    t = int(time.time())
    with db.tx(write=True) as conn:
        def user(email, name, role):
            row = conn.one("SELECT id FROM users WHERE email = :e", {"e": email})
            if row:
                return row["id"]
            return conn.one(
                "INSERT INTO users (email, name, password_hash, role, created_at) VALUES (:e, :n, :p, :r, :t) RETURNING id",
                {"e": email, "n": name, "p": hash_password("demo12345"), "r": role, "t": t},
            )["id"]

        user("buyer@demo.kz", "Айгерим", "customer")
        owner = user("cafe@demo.kz", "Кофейня «Зерно»", "partner")
        venue = conn.one("SELECT id FROM venues WHERE owner_id = :o", {"o": owner})
        if not venue:
            venue = conn.one(
                "INSERT INTO venues (owner_id, name, address, phone, status, created_at) "
                "VALUES (:o, 'Кофейня «Зерно»', 'Астана, пр. Мангилик Ел, 55', '+7 700 000 00 00', 'approved', :t) RETURNING id",
                {"o": owner, "t": t},
            )
        for title, op, p, q, desc in [
            ("Бокс выпечки", 4000, 1500, 5, "Круассаны, булочки и десерт дня"),
            ("Обеденный бокс", 5500, 2200, 3, "Салат, горячее и суп — что осталось к вечеру"),
        ]:
            conn.execute(
                "INSERT INTO listings (venue_id, title, description, original_price, price, quantity_total, quantity_left, "
                "pickup_start, pickup_end, active, created_at) VALUES (:v, :ti, :d, :op, :p, :q, :q, :s, :e, 1, :t)",
                {"v": venue["id"], "ti": title, "d": desc, "op": op, "p": p, "q": q, "s": t + 1800, "e": t + 4 * 3600, "t": t},
            )
    print("Готово: buyer@demo.kz и cafe@demo.kz, пароль demo12345")


if __name__ == "__main__":
    main()
