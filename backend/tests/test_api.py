"""Сквозные тесты API: поднимают настоящий сервер на временной SQLite-базе.

    python -m unittest discover -s tests -v
"""
import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class Api:
    def __init__(self, base):
        self.base = base

    def call(self, method, path, body=None, token=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"null")


def iso_in(minutes):
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()


class LastBiteApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.db_path = os.path.join(cls.tmp, "test.db")
        port = free_port()
        env = {
            **os.environ, "DATABASE_URL": f"sqlite:///{cls.db_path}", "JWT_SECRET": "test-secret-" + "x" * 40,
            "PUSH_ENABLED": "0", "ADMIN_EMAILS": "admin@t.kz", "NO_PROXY": "*", "no_proxy": "*",
        }
        cls.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port), "--log-level", "warning"],
            cwd=ROOT, env=env,
        )
        os.environ["NO_PROXY"] = os.environ["no_proxy"] = "*"
        cls.api = Api(f"http://127.0.0.1:{port}")
        for _ in range(100):
            try:
                if cls.api.call("GET", "/health")[0] == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            raise RuntimeError("server did not start")

        def reg(email, role, name="Тест"):
            st, body = cls.api.call("POST", "/auth/register", {"email": email, "password": "password123", "name": name, "role": role})
            assert st == 201, body
            return body["token"]

        cls.admin = reg("admin@t.kz", "customer", "Админ")
        cls.partner = reg("cafe@t.kz", "partner", "Кафе")
        cls.buyers = [reg(f"buyer{i}@t.kz", "customer", f"Покупатель {i}") for i in range(25)]
        cls.buyer = cls.buyers[0]

        st, venue = cls.api.call("POST", "/partner/venues", {"name": "Зерно", "address": "Астана, ул. Тест, 1"}, cls.partner)
        assert st == 201, venue
        assert venue["status"] == "pending"  # админ задан → модерация включена
        st, venue = cls.api.call("POST", f"/admin/venues/{venue['id']}/approve", token=cls.admin)
        assert st == 200 and venue["status"] == "approved", venue
        cls.venue = venue

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(5)

    # ------------------------------------------------------------------
    def new_listing(self, quantity=5, start=30, end=240, price=1500, original=4000):
        st, body = self.api.call("POST", "/partner/listings", {
            "venue_id": self.venue["id"], "title": "Бокс", "original_price": original, "price": price,
            "quantity": quantity, "pickup_start": iso_in(start), "pickup_end": iso_in(end),
        }, self.partner)
        self.assertEqual(st, 201, body)
        return body

    def left(self, listing_id):
        return self.api.call("GET", f"/listings/{listing_id}", token=self.buyer)[1]["quantity_left"]

    # ------------------------------------------------------------------
    def test_01_auth(self):
        st, body = self.api.call("POST", "/auth/login", {"email": "BUYER0@t.kz", "password": "password123"})
        self.assertEqual(st, 200)
        self.assertEqual(body["user"]["role"], "customer")
        self.assertEqual(self.api.call("POST", "/auth/login", {"email": "buyer0@t.kz", "password": "wrong"})[0], 401)
        self.assertEqual(self.api.call("POST", "/auth/register", {"email": "buyer0@t.kz", "password": "password123", "name": "x"})[0], 409)
        self.assertEqual(self.api.call("GET", "/me")[0], 401)
        self.assertEqual(self.api.call("GET", "/me", token="garbage")[0], 401)
        self.assertTrue(self.api.call("GET", "/me", token=self.admin)[1]["is_admin"])
        st, body = self.api.call("POST", "/auth/register", {"email": "short@t.kz", "password": "123", "name": "x"})
        self.assertEqual(st, 422)

    def test_02_pickup_window_validation(self):
        base = {"venue_id": self.venue["id"], "title": "Бокс", "original_price": 4000, "price": 1500, "quantity": 2}
        cases = [
            ({"pickup_start": iso_in(60), "pickup_end": iso_in(30)}, 422),        # конец раньше начала
            ({"pickup_start": iso_in(-120), "pickup_end": iso_in(-60)}, 422),     # уже прошло
            ({"pickup_start": iso_in(10), "pickup_end": iso_in(60 * 15)}, 422),   # длиннее 12 часов
            ({"pickup_start": iso_in(60 * 24 * 9), "pickup_end": iso_in(60 * 24 * 9 + 60)}, 422),  # дальше недели
            ({"pickup_start": "2026-01-01T18:00:00", "pickup_end": "2026-01-01T20:00:00"}, 422),  # без часового пояса
            ({"pickup_start": iso_in(10), "pickup_end": iso_in(60), "price": 5000}, 422),  # скидка «вверх»
        ]
        for extra, expected in cases:
            st, body = self.api.call("POST", "/partner/listings", {**base, **extra}, self.partner)
            self.assertEqual(st, expected, (extra, body))
        # покупатель не может публиковать
        st, _ = self.api.call("POST", "/partner/listings", {**base, "pickup_start": iso_in(10), "pickup_end": iso_in(60)}, self.buyer)
        self.assertEqual(st, 403)

    def test_03_booking_cancel_restores_quantity(self):
        listing = self.new_listing(quantity=3)
        st, b = self.api.call("POST", "/bookings", {"listing_id": listing["id"], "quantity": 2}, self.buyer)
        self.assertEqual(st, 201, b)
        self.assertEqual(len(b["code"]), 6)
        self.assertEqual(b["total_price"], 3000)
        self.assertEqual(self.left(listing["id"]), 1)

        st, c = self.api.call("POST", f"/bookings/{b['id']}/cancel", token=self.buyer)
        self.assertEqual(st, 200, c)
        self.assertEqual(c["status"], "cancelled")
        self.assertEqual(self.left(listing["id"]), 3)
        # повторная отмена — без двойного возврата
        self.assertEqual(self.api.call("POST", f"/bookings/{b['id']}/cancel", token=self.buyer)[0], 409)
        self.assertEqual(self.left(listing["id"]), 3)
        # чужую бронь отменить нельзя
        st, b2 = self.api.call("POST", "/bookings", {"listing_id": listing["id"]}, self.buyers[1])
        self.assertEqual(self.api.call("POST", f"/bookings/{b2['id']}/cancel", token=self.buyer)[0], 404)

    def test_04_duplicate_booking_blocked(self):
        listing = self.new_listing(quantity=5)
        self.assertEqual(self.api.call("POST", "/bookings", {"listing_id": listing["id"]}, self.buyers[2])[0], 201)
        st, body = self.api.call("POST", "/bookings", {"listing_id": listing["id"]}, self.buyers[2])
        self.assertEqual(st, 409)
        self.assertIn("уже есть бронь", body["detail"])
        self.assertEqual(self.left(listing["id"]), 4)

    def test_05_concurrent_booking_no_oversell(self):
        listing = self.new_listing(quantity=5)
        results = []
        lock = threading.Lock()

        def book(token):
            st, _ = self.api.call("POST", "/bookings", {"listing_id": listing["id"]}, token)
            with lock:
                results.append(st)

        threads = [threading.Thread(target=book, args=(t,)) for t in self.buyers[3:23]]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(results.count(201), 5, results)
        self.assertEqual(results.count(409), 15, results)
        self.assertEqual(self.left(listing["id"]), 0)
        # проданный бокс исчезает с витрины
        feed = self.api.call("GET", "/listings", token=self.buyer)[1]
        self.assertNotIn(listing["id"], [x["id"] for x in feed])

    def test_06_concurrent_duplicate_same_user(self):
        listing = self.new_listing(quantity=10)
        results = []
        lock = threading.Lock()

        def book():
            st, _ = self.api.call("POST", "/bookings", {"listing_id": listing["id"]}, self.buyers[23])
            with lock:
                results.append(st)

        threads = [threading.Thread(target=book) for _ in range(10)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(results.count(201), 1, results)
        self.assertEqual(self.left(listing["id"]), 9)

    def test_07_redeem(self):
        listing = self.new_listing(quantity=2)
        st, b = self.api.call("POST", "/bookings", {"listing_id": listing["id"]}, self.buyers[24])
        self.assertEqual(st, 201)
        st, r = self.api.call("POST", "/partner/redeem", {"code": b["code"].lower()}, self.partner)
        self.assertEqual(st, 200, r)
        self.assertEqual(r["status"], "picked_up")
        self.assertEqual(r["customer_name"], "Покупатель 24")
        self.assertEqual(self.api.call("POST", "/partner/redeem", {"code": b["code"]}, self.partner)[0], 409)
        self.assertEqual(self.api.call("POST", "/partner/redeem", {"code": "ZZZZZZ"}, self.partner)[0], 404)
        # выданную бронь нельзя отменить
        self.assertEqual(self.api.call("POST", f"/bookings/{b['id']}/cancel", token=self.buyers[24])[0], 409)
        mine = self.api.call("GET", "/bookings", token=self.buyers[24])[1]
        self.assertEqual(mine[0]["status"], "picked_up")

    def test_08_favorites(self):
        vid = self.venue["id"]
        self.assertEqual(self.api.call("PUT", f"/favorites/{vid}", token=self.buyer)[0], 200)
        self.assertEqual(self.api.call("PUT", f"/favorites/{vid}", token=self.buyer)[0], 200)  # идемпотентно
        favs = self.api.call("GET", "/favorites", token=self.buyer)[1]
        self.assertEqual([v["id"] for v in favs], [vid])
        listing = self.new_listing(quantity=1)
        feed = self.api.call("GET", "/listings?favorites=1", token=self.buyer)[1]
        self.assertIn(listing["id"], [x["id"] for x in feed])
        self.assertTrue(all(x["is_favorite"] for x in feed))
        self.assertEqual(self.api.call("DELETE", f"/favorites/{vid}", token=self.buyer)[0], 200)
        self.assertEqual(self.api.call("GET", "/listings?favorites=1", token=self.buyer)[1], [])
        self.assertEqual(self.api.call("PUT", "/favorites/99999", token=self.buyer)[0], 404)

    def test_09_closed_and_expired(self):
        listing = self.new_listing(quantity=3)
        st, b = self.api.call("POST", "/bookings", {"listing_id": listing["id"]}, self.buyers[5])
        self.assertEqual(st, 201)
        self.assertEqual(self.api.call("POST", f"/partner/listings/{listing['id']}/close", token=self.partner)[0], 200)
        self.assertEqual(self.api.call("POST", "/bookings", {"listing_id": listing["id"]}, self.buyers[6])[0], 409)
        # окно выдачи прошло: переносим время прямо в базе
        con = sqlite3.connect(self.db_path)
        con.execute("UPDATE listings SET pickup_start = ?, pickup_end = ? WHERE id = ?",
                    (int(time.time()) - 7200, int(time.time()) - 60, listing["id"]))
        con.commit()
        con.close()
        self.assertEqual(self.api.call("POST", f"/bookings/{b['id']}/cancel", token=self.buyers[5])[0], 409)
        mine = self.api.call("GET", "/bookings", token=self.buyers[5])[1]
        self.assertEqual([x["status"] for x in mine if x["id"] == b["id"]], ["expired"])

    def test_10_admin_and_roles(self):
        self.assertEqual(self.api.call("GET", "/admin/venues", token=self.buyer)[0], 403)
        st, v2 = self.api.call("POST", "/partner/venues", {"name": "Второе", "address": "Астана, ул. Тест, 2"}, self.partner)
        self.assertEqual(v2["status"], "pending")
        st, pending = self.api.call("GET", "/admin/venues?status=pending", token=self.admin)
        self.assertEqual(st, 200)
        self.assertIn(v2["id"], [v["id"] for v in pending])
        # бокс неодобренного заведения не виден и не бронируется
        st, hidden = self.api.call("POST", "/partner/listings", {
            "venue_id": v2["id"], "title": "Скрытый", "original_price": 3000, "price": 1000, "quantity": 1,
            "pickup_start": iso_in(10), "pickup_end": iso_in(60)}, self.partner)
        self.assertEqual(st, 201)
        self.assertNotIn(hidden["id"], [x["id"] for x in self.api.call("GET", "/listings", token=self.buyer)[1]])
        self.assertEqual(self.api.call("POST", "/bookings", {"listing_id": hidden["id"]}, self.buyers[7])[0], 409)
        self.assertEqual(self.api.call("POST", f"/admin/venues/{v2['id']}/reject", token=self.admin)[1]["status"], "rejected")
        self.assertEqual(self.api.call("GET", "/partner/bookings", token=self.buyer)[0], 403)
        self.assertEqual(self.api.call("POST", "/bookings", {"listing_id": 1}, self.partner)[0], 403)

    def test_11_delete_account_releases_bookings(self):
        st, body = self.api.call("POST", "/auth/register", {"email": "gone@t.kz", "password": "password123", "name": "Уйду"})
        token = body["token"]
        listing = self.new_listing(quantity=2)
        self.assertEqual(self.api.call("POST", "/bookings", {"listing_id": listing["id"], "quantity": 2}, token)[0], 201)
        self.assertEqual(self.left(listing["id"]), 0)
        self.assertEqual(self.api.call("DELETE", "/me", token=token)[0], 200)
        self.assertEqual(self.left(listing["id"]), 2)
        self.assertEqual(self.api.call("GET", "/me", token=token)[0], 401)
        self.assertEqual(self.api.call("POST", "/auth/login", {"email": "gone@t.kz", "password": "password123"})[0], 401)


if __name__ == "__main__":
    unittest.main()
