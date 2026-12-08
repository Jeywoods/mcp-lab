import csv
import logging
import secrets
import time
from pathlib import Path

import config
import gmail
import store
import telegram

log = logging.getLogger(__name__)

CODE_TTL_SECONDS = 600
MAX_ATTEMPTS = 3

INSTRUCTIONS = (
    "Отправьте своё ФИО сообщением вида: «Я Иванов Иван Иванович». "
    "На указанную в списке почту придёт код подтверждения."
)
NOT_FOUND = "ФИО не найдено в списке. Обратитесь к преподавателю."
VERIFIED = "Верификация пройдена. Теперь вы можете отправлять замечания и инструкции."

_students = None


def normalize_name(name: str) -> str:
    return " ".join(name.split()).casefold()


def _load_students():
    global _students
    if _students is not None:
        return _students

    path = Path(config.STUDENTS_FILE)
    if not path.exists():
        path = Path(__file__).with_name("students.example.csv")

    students = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            full_name = (row.get("full_name") or "").strip()
            email = (row.get("email") or "").strip()
            if full_name and email:
                students[normalize_name(full_name)] = (full_name, email)

    _students = students
    return students


def _claimed_name(text: str) -> str:
    name = text.strip().rstrip(".!")
    if name.casefold().startswith("я "):
        name = name[2:]
    return name.strip()


def _mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}"


def _reply(chat_id, text):
    try:
        telegram.send_message(chat_id, text)
    except Exception:
        log.exception("Не удалось отправить ответ в Telegram для chat_id=%s", chat_id)


def handle_message(chat_id, text):
    """Обрабатывает сообщение недоверенного пользователя: верификация."""
    text = (text or "").strip()
    if not text:
        return

    if text.startswith("/start"):
        _reply(chat_id, INSTRUCTIONS)
        return

    pending = store.get_pending(chat_id)
    if pending and text.isdigit() and len(text) == 6:
        _verify_code(chat_id, text, pending)
        return

    _start_verification(chat_id, text)


def _start_verification(chat_id, text):
    full_name, email = _load_students().get(normalize_name(_claimed_name(text)), (None, None))
    if not full_name:
        _reply(chat_id, NOT_FOUND)
        return

    code = str(secrets.randbelow(900000) + 100000)
    store.set_pending(chat_id, full_name, email, code, int(time.time()) + CODE_TTL_SECONDS)
    gmail.send_email(
        email,
        "Код верификации Telegram",
        f"Здравствуйте, {full_name}!\n\n"
        f"Код для подтверждения Telegram: {code}\n"
        "Код действует 10 минут. Если вы не запрашивали код, проигнорируйте письмо.",
    )
    _reply(chat_id, f"Код отправлен на {_mask_email(email)}. Введите его в течение 10 минут.")


def _verify_code(chat_id, code, pending):
    if int(time.time()) > pending["expires_at"]:
        store.delete_pending(chat_id)
        _reply(chat_id, "Срок действия кода истёк. Отправьте ФИО заново.")
        return

    if secrets.compare_digest(code, pending["code"]):
        store.add_trusted(chat_id, pending["full_name"], pending["email"], int(time.time()))
        store.delete_pending(chat_id)
        _reply(chat_id, VERIFIED)
        return

    attempts = pending["attempts"] + 1
    if attempts >= MAX_ATTEMPTS:
        store.delete_pending(chat_id)
        _reply(chat_id, "Неверный код. Попытки исчерпаны, отправьте ФИО заново.")
        return

    store.set_pending_attempts(chat_id, attempts)
    _reply(chat_id, f"Неверный код. Осталось попыток: {MAX_ATTEMPTS - attempts}.")
