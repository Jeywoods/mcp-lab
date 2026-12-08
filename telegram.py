import httpx2

import config

API_URL = "https://api.telegram.org/bot{token}/{method}"


def _url(method: str) -> str:
    if not config.TELEGRAM_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN не задан в .env")
    return API_URL.format(token=config.TELEGRAM_TOKEN, method=method)


def _check(data):
    if not data.get("ok"):
        raise RuntimeError(data.get("description", "Telegram API вернул ошибку"))
    return data["result"]


def send_message(chat_id, text):
    response = httpx2.post(
        _url("sendMessage"),
        json={"chat_id": chat_id, "text": text},
        timeout=15,
    )
    return _check(response.json())


def async_client():
    # Таймаут больше long-poll timeout, иначе клиент обрывает ожидание раньше.
    return httpx2.AsyncClient(timeout=40)


async def get_updates(client, offset=None, timeout=30):
    params = {"timeout": timeout, "allowed_updates": '["message"]'}
    if offset is not None:
        params["offset"] = offset
    response = await client.get(_url("getUpdates"), params=params)
    return _check(response.json())
