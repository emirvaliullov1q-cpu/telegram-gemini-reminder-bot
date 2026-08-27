import os
import aiosqlite
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

DB_PATH = os.getenv("DB_PATH", "bot_database.db")


async def init_db():
    """Инициализация базы данных и создание необходимых таблиц."""
    db_dir = os.path.dirname(DB_PATH)
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir, exist_ok=True)

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                task_text TEXT NOT NULL,
                remind_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                is_completed INTEGER DEFAULT 0
            )
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_user_tasks ON tasks(user_id, is_completed)
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_reminders ON tasks(remind_at, is_completed)
        """)
        await db.commit()
    logger.info(f"База данных успешно инициализирована по пути: {DB_PATH}")


async def add_task(user_id: int, task_text: str, remind_at: str) -> int:
    """Добавляет новую задачу в базу данных."""
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            INSERT INTO tasks (user_id, task_text, remind_at, created_at, is_completed)
            VALUES (?, ?, ?, ?, 0)
            """,
            (user_id, task_text, remind_at, created_at)
        )
        await db.commit()
        return cursor.lastrowid


async def get_active_tasks(user_id: int) -> list[dict]:
    """Возвращает все активные (незавершенные) задачи пользователя."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """
            SELECT id, user_id, task_text, remind_at, created_at, is_completed
            FROM tasks
            WHERE user_id = ? AND is_completed = 0
            ORDER BY remind_at ASC
            """,
            (user_id,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]


async def get_today_tasks(user_id: int, date_prefix: str) -> list[dict]:
    """Возвращает активные задачи пользователя на сегодня."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """
            SELECT id, user_id, task_text, remind_at, created_at, is_completed
            FROM tasks
            WHERE user_id = ? AND is_completed = 0 AND remind_at LIKE ?
            ORDER BY remind_at ASC
            """,
            (user_id, f"{date_prefix}%")
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]


async def delete_task(task_id: int, user_id: int) -> bool:
    """Удаляет задачу по ее ID для указанного пользователя."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            DELETE FROM tasks
            WHERE id = ? AND user_id = ?
            """,
            (task_id, user_id)
        )
        await db.commit()
        return cursor.rowcount > 0


async def get_pending_reminders(current_time_str: str) -> list[dict]:
    """Находит все задачи, время напоминания которых наступило."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """
            SELECT id, user_id, task_text, remind_at, created_at
            FROM tasks
            WHERE is_completed = 0 AND remind_at <= ?
            ORDER BY remind_at ASC
            """,
            (current_time_str,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]


async def mark_task_completed(task_id: int):
    """Отмечает задачу как завершенную (напоминание отправлено)."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            UPDATE tasks
            SET is_completed = 1
            WHERE id = ?
            """,
            (task_id,)
        )
        await db.commit()
