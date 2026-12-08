import mimetypes
import smtplib
from email.message import EmailMessage
from pathlib import Path

import config


def send_email(to: str, subject: str, body: str, attachment_path: str | None = None) -> None:
    if not config.GMAIL_USER or not config.GMAIL_APP_PASSWORD:
        raise RuntimeError("GMAIL_USER или GMAIL_APP_PASSWORD не заданы в .env")

    message = EmailMessage()
    message["From"] = config.GMAIL_USER
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    if attachment_path:
        path = Path(attachment_path)
        if not path.is_absolute():
            path = config.BASE_DIR / path
        content_type, _ = mimetypes.guess_type(path.name)
        maintype, subtype = (content_type or "application/octet-stream").split("/", 1)
        message.add_attachment(
            path.read_bytes(),
            maintype=maintype,
            subtype=subtype,
            filename=path.name,
        )

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as smtp:
        smtp.starttls()
        smtp.login(config.GMAIL_USER, config.GMAIL_APP_PASSWORD)
        smtp.send_message(message)
