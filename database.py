"""
Async SQLite persistence layer for KODERA.
Keeps warnings, one-time real-name locks, and anti-nuke incident logs lightweight and local.
"""

from datetime import datetime, timezone
import aiosqlite
import config


class Database:
    """Thin async wrapper around SQLite so cogs don't have to repeat connection boilerplate."""

    def __init__(self, db_path: str = config.DATABASE_PATH) -> None:
        self.db_path = db_path
        self.conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        """Open the SQLite connection and ensure required tables exist."""
        self.conn = await aiosqlite.connect(self.db_path)
        self.conn.row_factory = aiosqlite.Row
        await self._create_tables()

    async def close(self) -> None:
        if self.conn:
            await self.conn.close()
            self.conn = None

    async def _create_tables(self) -> None:
        assert self.conn is not None
        await self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS real_names (
                user_id INTEGER PRIMARY KEY,
                real_name TEXT NOT NULL,
                submitted_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS warnings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                moderator_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS anti_nuke_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor_id INTEGER NOT NULL,
                action_type TEXT NOT NULL,
                details TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        await self.conn.commit()

    # ------------------------------------------------------------------
    # Real-name verification
    # ------------------------------------------------------------------

    async def get_real_name(self, user_id: int) -> aiosqlite.Row | None:
        assert self.conn is not None
        async with self.conn.execute(
            "SELECT user_id, real_name, submitted_at FROM real_names WHERE user_id = ?",
            (user_id,),
        ) as cursor:
            return await cursor.fetchone()

    async def set_real_name(self, user_id: int, real_name: str) -> None:
        assert self.conn is not None
        now = datetime.now(timezone.utc).isoformat()
        await self.conn.execute(
            """
            INSERT INTO real_names (user_id, real_name, submitted_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                real_name = excluded.real_name,
                submitted_at = excluded.submitted_at
            """,
            (user_id, real_name, now),
        )
        await self.conn.commit()

    async def reset_real_name(self, user_id: int) -> bool:
        assert self.conn is not None
        cursor = await self.conn.execute(
            "DELETE FROM real_names WHERE user_id = ?",
            (user_id,),
        )
        await self.conn.commit()
        return cursor.rowcount > 0

    # ------------------------------------------------------------------
    # Warnings
    # ------------------------------------------------------------------

    async def add_warning(self, user_id: int, moderator_id: int, reason: str) -> int:
        assert self.conn is not None
        now = datetime.now(timezone.utc).isoformat()
        cursor = await self.conn.execute(
            """
            INSERT INTO warnings (user_id, moderator_id, reason, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, moderator_id, reason, now),
        )
        await self.conn.commit()
        return cursor.lastrowid or 0

    async def get_warnings(self, user_id: int) -> list[aiosqlite.Row]:
        assert self.conn is not None
        async with self.conn.execute(
            """
            SELECT id, user_id, moderator_id, reason, created_at
            FROM warnings
            WHERE user_id = ?
            ORDER BY id ASC
            """,
            (user_id,),
        ) as cursor:
            return list(await cursor.fetchall())

    async def clear_warnings(self, user_id: int) -> int:
        assert self.conn is not None
        cursor = await self.conn.execute(
            "DELETE FROM warnings WHERE user_id = ?",
            (user_id,),
        )
        await self.conn.commit()
        return cursor.rowcount

    # ------------------------------------------------------------------
    # Anti-nuke audit trail
    # ------------------------------------------------------------------

    async def log_anti_nuke_event(self, actor_id: int, action_type: str, details: str) -> None:
        assert self.conn is not None
        now = datetime.now(timezone.utc).isoformat()
        await self.conn.execute(
            """
            INSERT INTO anti_nuke_events (actor_id, action_type, details, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (actor_id, action_type, details, now),
        )
        await self.conn.commit()
