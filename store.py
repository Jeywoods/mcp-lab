import sqlite3
from contextlib import contextmanager

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    update_id INTEGER PRIMARY KEY,
    chat_id INTEGER NOT NULL,
    from_name TEXT,
    username TEXT,
    text TEXT,
    date INTEGER,
    trusted INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS pending_codes (
    chat_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    code TEXT NOT NULL,
    expires_at INTEGER NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS trusted_users (
    chat_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    verified_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


@contextmanager
def connect():
    conn = sqlite3.connect(config.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init():
    with connect() as conn:
        conn.executescript(SCHEMA)


def get_state(key):
    with connect() as conn:
        row = conn.execute("SELECT value FROM state WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_state(key, value):
    with connect() as conn:
        conn.execute(
            "INSERT INTO state(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def save_message(update_id, chat_id, from_name, username, text, date, trusted):
    with connect() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO messages"
            "(update_id, chat_id, from_name, username, text, date, trusted) "
            "VALUES(?, ?, ?, ?, ?, ?, ?)",
            (update_id, chat_id, from_name, username, text, date, int(trusted)),
        )


def get_messages(limit=5, offset=None, only_trusted=True):
    where = []
    params = []
    if offset is not None:
        where.append("m.update_id > ?")
        params.append(offset)
    if only_trusted:
        where.append("m.trusted = 1")

    sql = (
        "SELECT m.*, t.email AS sender_email "
        "FROM messages m LEFT JOIN trusted_users t ON t.chat_id = m.chat_id"
    )
    if where:
        sql += " WHERE " + " AND ".join(where)

    if offset is None:
        # «Последние N»: берём хвост и разворачиваем в хронологический порядок.
        sql += " ORDER BY m.update_id DESC LIMIT ?"
    else:
        sql += " ORDER BY m.update_id ASC LIMIT ?"
    params.append(limit)

    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    messages = [dict(row) for row in rows]
    if offset is None:
        messages.reverse()
    return messages


def get_pending(chat_id):
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM pending_codes WHERE chat_id = ?", (chat_id,)
        ).fetchone()
    return dict(row) if row else None


def set_pending(chat_id, full_name, email, code, expires_at):
    with connect() as conn:
        conn.execute(
            "INSERT INTO pending_codes(chat_id, full_name, email, code, expires_at, attempts) "
            "VALUES(?, ?, ?, ?, ?, 0) "
            "ON CONFLICT(chat_id) DO UPDATE SET full_name = excluded.full_name, "
            "email = excluded.email, code = excluded.code, "
            "expires_at = excluded.expires_at, attempts = 0",
            (chat_id, full_name, email, code, expires_at),
        )


def set_pending_attempts(chat_id, attempts):
    with connect() as conn:
        conn.execute(
            "UPDATE pending_codes SET attempts = ? WHERE chat_id = ?",
            (attempts, chat_id),
        )


def delete_pending(chat_id):
    with connect() as conn:
        conn.execute("DELETE FROM pending_codes WHERE chat_id = ?", (chat_id,))


def is_trusted(chat_id):
    with connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM trusted_users WHERE chat_id = ?", (chat_id,)
        ).fetchone()
    return row is not None


def add_trusted(chat_id, full_name, email, verified_at):
    with connect() as conn:
        conn.execute(
            "INSERT INTO trusted_users(chat_id, full_name, email, verified_at) "
            "VALUES(?, ?, ?, ?) "
            "ON CONFLICT(chat_id) DO UPDATE SET full_name = excluded.full_name, "
            "email = excluded.email, verified_at = excluded.verified_at",
            (chat_id, full_name, email, verified_at),
        )
