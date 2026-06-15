import sqlite3
from contextlib import contextmanager

DB_NAME = "anon_bot.db"


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                code INTEGER UNIQUE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                admin_message_id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL
            )
        """)


def get_or_create_code(user_id: int) -> int:
    """اگر کاربر قبلاً کد داشته همونو برمی‌گردونه، وگرنه کد جدید می‌سازه"""
    with get_db() as conn:
        cur = conn.execute("SELECT code FROM users WHERE user_id=?", (user_id,))
        row = cur.fetchone()
        if row:
            return row["code"]

        # پیدا کردن بزرگترین کد فعلی و +1 کردنش
        cur = conn.execute("SELECT MAX(code) as max_code FROM users")
        row = cur.fetchone()
        new_code = (row["max_code"] or 0) + 1

        conn.execute(
            "INSERT INTO users (user_id, code) VALUES (?, ?)",
            (user_id, new_code)
        )
        return new_code


def get_user_id_by_code(code: int):
    with get_db() as conn:
        cur = conn.execute("SELECT user_id FROM users WHERE code=?", (code,))
        row = cur.fetchone()
        return row["user_id"] if row else None


def save_message_link(admin_message_id: int, user_id: int):
    with get_db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO messages (admin_message_id, user_id) VALUES (?, ?)",
            (admin_message_id, user_id)
        )


def get_user_id_by_message(admin_message_id: int):
    with get_db() as conn:
        cur = conn.execute(
            "SELECT user_id FROM messages WHERE admin_message_id=?", (admin_message_id,)
        )
        row = cur.fetchone()
        return row["user_id"] if row else None