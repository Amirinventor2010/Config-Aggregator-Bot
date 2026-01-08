from __future__ import annotations

import time
import aiosqlite


class BotDB:
    def __init__(self, path: str = "bot.db"):
        self.path = path

    async def init(self) -> None:
        async with aiosqlite.connect(self.path) as db:
            # stats
            await db.execute("""
                CREATE TABLE IF NOT EXISTS stats (
                    key TEXT PRIMARY KEY,
                    value INTEGER NOT NULL
                )
            """)
            await db.execute("INSERT OR IGNORE INTO stats(key,value) VALUES ('start_count',0)")

            # users (base schema)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    b64 INTEGER NOT NULL,
                    lim INTEGER NOT NULL
                )
            """)

            # posted
            await db.execute("""
                CREATE TABLE IF NOT EXISTS posted (
                    dedupe_key TEXT PRIMARY KEY,
                    ts INTEGER NOT NULL
                )
            """)

            # settings (admin-configurable)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)

            # ---- Migration: add is_banned column if missing ----
            cur = await db.execute("PRAGMA table_info(users)")
            cols = [r[1] for r in await cur.fetchall()]  # column names
            if "is_banned" not in cols:
                await db.execute("ALTER TABLE users ADD COLUMN is_banned INTEGER NOT NULL DEFAULT 0")

            await db.commit()

    # ---------- stats ----------
    async def inc_stat(self, key: str, delta: int = 1) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE stats SET value=value+? WHERE key=?", (int(delta), key))
            await db.commit()

    async def get_stats(self) -> dict[str, int]:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT key,value FROM stats")
            rows = await cur.fetchall()
        return {k: int(v) for k, v in rows}

    # ---------- users ----------
    async def ensure_user(self, user_id: int, default_b64: bool, default_limit: int) -> None:
        async with aiosqlite.connect(self.path) as db:
            # insert if missing
            await db.execute(
                "INSERT OR IGNORE INTO users(user_id,b64,lim,is_banned) VALUES (?,?,?,0)",
                (int(user_id), 1 if default_b64 else 0, int(default_limit)),
            )
            await db.commit()

    async def get_user_prefs(self, user_id: int) -> tuple[bool, int]:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT b64, lim FROM users WHERE user_id=?", (int(user_id),))
            row = await cur.fetchone()
        if not row:
            return True, 1000
        return (row[0] == 1), int(row[1])

    async def set_user_b64(self, user_id: int, b64: bool) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE users SET b64=? WHERE user_id=?", (1 if b64 else 0, int(user_id)))
            await db.commit()

    async def set_user_limit(self, user_id: int, limit: int) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE users SET lim=? WHERE user_id=?", (int(limit), int(user_id)))
            await db.commit()

    async def get_users_count(self) -> int:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT COUNT(*) FROM users")
            row = await cur.fetchone()
        return int(row[0]) if row else 0

    async def get_banned_count(self) -> int:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT COUNT(*) FROM users WHERE is_banned=1")
            row = await cur.fetchone()
        return int(row[0]) if row else 0

    async def is_banned(self, user_id: int) -> bool:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT is_banned FROM users WHERE user_id=?", (int(user_id),))
            row = await cur.fetchone()
        return bool(row and int(row[0]) == 1)

    async def set_ban(self, user_id: int, banned: bool) -> None:
        async with aiosqlite.connect(self.path) as db:
            # ensure user row exists
            await db.execute(
                "INSERT OR IGNORE INTO users(user_id,b64,lim,is_banned) VALUES (?,?,?,?)",
                (int(user_id), 1, 1000, 1 if banned else 0),
            )
            await db.execute(
                "UPDATE users SET is_banned=? WHERE user_id=?",
                (1 if banned else 0, int(user_id)),
            )
            await db.commit()

    async def list_banned_users(self, limit: int = 50) -> list[int]:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "SELECT user_id FROM users WHERE is_banned=1 ORDER BY user_id LIMIT ?",
                (int(limit),),
            )
            rows = await cur.fetchall()
        return [int(r[0]) for r in rows]

    # ---------- posted ----------
    async def was_posted(self, dedupe_key: str) -> bool:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT 1 FROM posted WHERE dedupe_key=? LIMIT 1", (dedupe_key,))
            row = await cur.fetchone()
        return row is not None

    async def mark_posted(self, dedupe_key: str) -> None:
        now = int(time.time())
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT OR REPLACE INTO posted(dedupe_key, ts) VALUES (?, ?)",
                (dedupe_key, now),
            )
            await db.commit()

    # ---------- settings ----------
    async def set_setting(self, key: str, value: str) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT OR REPLACE INTO settings(key,value) VALUES (?, ?)",
                (key, value),
            )
            await db.commit()

    async def get_setting(self, key: str, default: str | None = None) -> str | None:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT value FROM settings WHERE key=?", (key,))
            row = await cur.fetchone()
        if row:
            return str(row[0])
        return default

    async def get_all_settings(self) -> dict[str, str]:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT key,value FROM settings")
            rows = await cur.fetchall()
        return {str(k): str(v) for k, v in rows}
