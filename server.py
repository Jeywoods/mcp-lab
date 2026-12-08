import asyncio
import logging
import os
from contextlib import asynccontextmanager

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

import config
import gmail
import poller
import store
import telegram

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("mcp-lab")


def _csv_env(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if not raw:
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


ALLOWED_HOSTS = _csv_env(
    "MCP_ALLOWED_HOSTS",
    [f"{config.HOST}:*", "127.0.0.1:*", "localhost:*"],
)
ALLOWED_ORIGINS = _csv_env(
    "MCP_ALLOWED_ORIGINS",
    [f"http://{config.HOST}:*", "http://127.0.0.1:*", "http://localhost:*"],
)


@asynccontextmanager
async def lifespan(_server):
    store.init()
    task = None
    if config.TELEGRAM_TOKEN:
        task = asyncio.create_task(poller.poll_forever())
        log.info("Telegram poller запущен")
    else:
        log.warning("TELEGRAM_BOT_TOKEN пуст: poller не запущен")
    try:
        yield {}
    finally:
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


mcp = MCPServer(
    name="mcp-lab",
    version="0.1.0",
    instructions="Инструменты Telegram и Gmail для лабораторной по MCP.",
    lifespan=lifespan,
)


@mcp.tool()
def ping() -> str:
    """Проверка живости сервера."""
    return "pong"


@mcp.tool()
def telegram_send_message(chat_id: str, text: str) -> dict:
    """Отправить сообщение в Telegram. chat_id — числовой id или @username."""
    try:
        result = telegram.send_message(chat_id, text)
        return {"ok": True, "message_id": result.get("message_id")}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@mcp.tool()
def telegram_get_updates(limit: int = 5, offset: int | None = None,
                         only_trusted: bool = True) -> list[dict]:
    """Последние входящие сообщения боту.

    only_trusted=True отдаёт только сообщения верифицированных пользователей.
    offset — вернуть сообщения с update_id больше указанного.
    """
    return store.get_messages(
        limit=max(1, min(limit, 100)),
        offset=offset,
        only_trusted=only_trusted,
    )


@mcp.tool()
def gmail_send_email(to: str, subject: str, body: str,
                     attachment_path: str | None = None) -> dict:
    """Отправить письмо через SMTP Gmail, при необходимости с вложением."""
    try:
        gmail.send_email(to, subject, body, attachment_path)
        return {"ok": True}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host=config.HOST,
        port=config.PORT,
        streamable_http_path="/mcp",
        transport_security=TransportSecuritySettings(
            allowed_hosts=ALLOWED_HOSTS,
            allowed_origins=ALLOWED_ORIGINS,
        ),
    )
