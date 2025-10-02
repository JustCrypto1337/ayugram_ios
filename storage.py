import asyncio
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

import aiosqlite


CREATE_MESSAGES_TABLE = """
CREATE TABLE IF NOT EXISTS messages (
    chat_id INTEGER,
    message_id INTEGER,
    sender_id INTEGER,
    sender_name TEXT,
    chat_title TEXT,
    date TEXT,
    text TEXT,
    media_type TEXT,
    media_path TEXT,
    is_ttl INTEGER DEFAULT 0,
    drive_file_id TEXT,
    drive_file_link TEXT,
    uploaded_at TEXT,
    PRIMARY KEY (chat_id, message_id)
);
"""


CREATE_EDITS_TABLE = """
CREATE TABLE IF NOT EXISTS edits (
    chat_id INTEGER,
    message_id INTEGER,
    edit_date TEXT,
    old_text TEXT,
    old_media_path TEXT
);
"""


class Storage:
    def __init__(self, db_path: str, media_root: str) -> None:
        self._db_path = db_path
        self._media_root = media_root
        self._lock = asyncio.Lock()

    @property
    def media_root(self) -> str:
        return self._media_root

    async def init(self) -> None:
        db_dir = os.path.dirname(self._db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        os.makedirs(self._media_root, exist_ok=True)
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute(CREATE_MESSAGES_TABLE)
            await db.execute(CREATE_EDITS_TABLE)
            await self._ensure_columns(db)
            await db.commit()

    async def _ensure_columns(self, db: aiosqlite.Connection) -> None:
        existing: set[str] = set()
        async with db.execute("PRAGMA table_info(messages)") as cursor:
            async for row in cursor:
                existing.add(row[1])
        alterations = []
        if "drive_file_id" not in existing:
            alterations.append("ALTER TABLE messages ADD COLUMN drive_file_id TEXT")
        if "drive_file_link" not in existing:
            alterations.append("ALTER TABLE messages ADD COLUMN drive_file_link TEXT")
        if "uploaded_at" not in existing:
            alterations.append("ALTER TABLE messages ADD COLUMN uploaded_at TEXT")
        for stmt in alterations:
            await db.execute(stmt)

    async def save_message(
        self,
        chat_id: int,
        message_id: int,
        sender_id: Optional[int],
        sender_name: Optional[str],
        chat_title: Optional[str],
        date: datetime,
        text: Optional[str],
        media_type: Optional[str],
        media_path: Optional[str],
        is_ttl: bool,
        *,
        existing: Optional[Dict[str, Any]] = None,
        drive_file_id: Optional[str] = None,
        drive_file_link: Optional[str] = None,
        uploaded_at: Optional[datetime] = None,
    ) -> None:
        existing = existing or {}
        drive_file_id = drive_file_id if drive_file_id is not None else existing.get("drive_file_id")
        drive_file_link = drive_file_link if drive_file_link is not None else existing.get("drive_file_link")
        uploaded_iso = (
            uploaded_at.isoformat() if isinstance(uploaded_at, datetime) else uploaded_at
        )
        if uploaded_iso is None:
            uploaded_iso = existing.get("uploaded_at")
        async with self._lock:
            async with aiosqlite.connect(self._db_path) as db:
                await db.execute(
                    """
                    INSERT OR REPLACE INTO messages (
                        chat_id,
                        message_id,
                        sender_id,
                        sender_name,
                        chat_title,
                        date,
                        text,
                        media_type,
                        media_path,
                        is_ttl,
                        drive_file_id,
                        drive_file_link,
                        uploaded_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        chat_id,
                        message_id,
                        sender_id,
                        sender_name,
                        chat_title,
                        date.isoformat(),
                        text,
                        media_type,
                        media_path,
                        1 if is_ttl else 0,
                        drive_file_id,
                        drive_file_link,
                        uploaded_iso,
                    ),
                )
                await db.commit()

    async def save_edit(
        self,
        chat_id: int,
        message_id: int,
        old_text: Optional[str],
        old_media_path: Optional[str],
    ) -> None:
        async with self._lock:
            async with aiosqlite.connect(self._db_path) as db:
                await db.execute(
                    """
                    INSERT INTO edits (chat_id, message_id, edit_date, old_text, old_media_path)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        chat_id,
                        message_id,
                        datetime.utcnow().isoformat(),
                        old_text,
                        old_media_path,
                    ),
                )
                await db.commit()

    async def get_message(self, chat_id: int, message_id: int) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM messages WHERE chat_id = ? AND message_id = ?",
                (chat_id, message_id),
            ) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None

    async def get_edits(self, chat_id: int, message_id: int) -> list[Dict[str, Any]]:
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM edits WHERE chat_id = ? AND message_id = ? ORDER BY edit_date",
                (chat_id, message_id),
            ) as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]

    async def find_messages_by_message_id(self, message_id: int) -> list[Dict[str, Any]]:
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM messages WHERE message_id = ?",
                (message_id,),
            ) as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]

    async def delete_message(self, chat_id: int, message_id: int) -> None:
        async with self._lock:
            async with aiosqlite.connect(self._db_path) as db:
                await db.execute(
                    "DELETE FROM messages WHERE chat_id = ? AND message_id = ?",
                    (chat_id, message_id),
                )
                await db.commit()

    async def list_messages(
        self,
        *,
        limit: int = 100,
        chat_id: Optional[int] = None,
        has_media: Optional[bool] = None,
        search: Optional[str] = None,
        order_desc: bool = True,
    ) -> list[Dict[str, Any]]:
        query = "SELECT * FROM messages"
        conditions = []
        params: List[Any] = []
        if chat_id is not None:
            conditions.append("chat_id = ?")
            params.append(chat_id)
        if has_media is True:
            conditions.append("media_path IS NOT NULL")
        if has_media is False:
            conditions.append("media_path IS NULL")
        if search:
            conditions.append("(text LIKE ? OR sender_name LIKE ? OR chat_title LIKE ?)")
            pattern = f"%{search}%"
            params.extend([pattern, pattern, pattern])
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        order = "DESC" if order_desc else "ASC"
        query += f" ORDER BY date {order} LIMIT ?"
        params.append(limit)
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(query, params) as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]

    async def mark_uploaded(
        self,
        chat_id: int,
        message_id: int,
        *,
        drive_file_id: str,
        drive_file_link: str,
    ) -> None:
        async with self._lock:
            async with aiosqlite.connect(self._db_path) as db:
                await db.execute(
                    """
                    UPDATE messages
                    SET drive_file_id = ?, drive_file_link = ?, uploaded_at = ?
                    WHERE chat_id = ? AND message_id = ?
                    """,
                    (
                        drive_file_id,
                        drive_file_link,
                        datetime.utcnow().isoformat(),
                        chat_id,
                        message_id,
                    ),
                )
                await db.commit()

    async def get_pending_uploads(self, limit: int = 20) -> list[Dict[str, Any]]:
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT * FROM messages
                WHERE media_path IS NOT NULL AND drive_file_id IS NULL
                ORDER BY date ASC
                LIMIT ?
                """,
                (limit,),
            ) as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]
