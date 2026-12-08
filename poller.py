import asyncio
import logging

import store
import telegram
import verification

log = logging.getLogger(__name__)


def process_update(update):
    message = update.get("message")
    if not message:
        return
    text = message.get("text")
    if not text:
        return

    chat_id = message["chat"]["id"]
    sender = message.get("from") or {}
    name = " ".join(
        part for part in (sender.get("first_name"), sender.get("last_name")) if part
    ) or sender.get("username") or ""

    trusted = store.is_trusted(chat_id)
    store.save_message(
        update["update_id"],
        chat_id,
        name,
        sender.get("username"),
        text,
        message.get("date", 0),
        trusted,
    )

    if not trusted:
        verification.handle_message(chat_id, text)


async def poll_forever():
    """Единственный потребитель getUpdates: сообщения складываются в SQLite."""
    offset = store.get_state("tg_offset")
    offset = int(offset) if offset else None

    async with telegram.async_client() as client:
        while True:
            try:
                updates = await telegram.get_updates(client, offset)
                for update in updates:
                    # Верификация делает блокирующие вызовы SMTP и HTTP.
                    await asyncio.to_thread(process_update, update)
                    offset = update["update_id"] + 1
                    store.set_state("tg_offset", str(offset))
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Ошибка polling Telegram, повтор через 5 секунд")
                await asyncio.sleep(5)
