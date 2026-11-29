"""Push-уведомления через Expo Push Service (работает и для iOS, и для Android).

Отправка идёт в фоновом потоке и никогда не ломает основной запрос."""
import json
import logging
import threading
import time
import urllib.request

from . import config, db

log = logging.getLogger("lastbite.push")
EXPO_URL = "https://exp.host/--/api/v2/push/send"


def _tokens_for(user_ids):
    if not user_ids:
        return []
    ids = list({int(u) for u in user_ids})
    params = {f"u{i}": uid for i, uid in enumerate(ids)}
    placeholders = ", ".join(f":u{i}" for i in range(len(ids)))
    with db.tx() as conn:
        rows = conn.all(f"SELECT token FROM push_tokens WHERE user_id IN ({placeholders})", params)
    return [r["token"] for r in rows]


def _send(messages):
    for start in range(0, len(messages), 100):
        chunk = messages[start:start + 100]
        try:
            req = urllib.request.Request(
                EXPO_URL,
                data=json.dumps(chunk).encode(),
                headers={"Content-Type": "application/json", "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                result = json.loads(resp.read().decode())
            dead = [
                chunk[i]["to"]
                for i, item in enumerate(result.get("data", []))
                if item.get("status") == "error"
                and (item.get("details") or {}).get("error") == "DeviceNotRegistered"
            ]
            if dead:
                with db.tx(write=True) as conn:
                    for token in dead:
                        conn.execute("DELETE FROM push_tokens WHERE token = :t", {"t": token})
        except Exception as e:  # сеть, таймаут, неверный ответ — просто логируем
            log.warning("push send failed: %s", e)


def notify(user_ids, title: str, body: str, data=None):
    if not config.PUSH_ENABLED:
        return

    def run():
        tokens = _tokens_for(user_ids)
        if tokens:
            _send([{"to": t, "title": title, "body": body, "sound": "default", "data": data or {}} for t in tokens])

    threading.Thread(target=run, daemon=True).start()


def now() -> int:
    return int(time.time())
