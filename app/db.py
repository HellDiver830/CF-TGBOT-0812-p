from __future__ import annotations

from dataclasses import dataclass
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import json
import aiosqlite
import datetime as dt

SCHEMA = [
    """
    CREATE TABLE IF NOT EXISTS users(
      tg_id INTEGER PRIMARY KEY,
      first_name TEXT NOT NULL,
      last_name TEXT NOT NULL,
      full_name TEXT NOT NULL,
      registered_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS report_chats(
      city TEXT NOT NULL,
      point TEXT NOT NULL,
      chat_id INTEGER NOT NULL,
      set_at TEXT NOT NULL,
      PRIMARY KEY(city, point)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS reports_open(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      tg_id INTEGER NOT NULL,
      city TEXT NOT NULL,
      point TEXT NOT NULL,
      report_date TEXT NOT NULL,
      cash_morning REAL NOT NULL,
      photo_file_id TEXT NOT NULL,
      sent_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS reports_close(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      tg_id INTEGER NOT NULL,
      city TEXT NOT NULL,
      point TEXT NOT NULL,
      report_date TEXT NOT NULL,
      cash_close REAL NOT NULL,
      photo_file_id TEXT NOT NULL,
      revenue REAL NOT NULL,
      conversion REAL NOT NULL,
      yds_clients INTEGER NOT NULL,
      yds_sales INTEGER NOT NULL,
      sent_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS suggestions(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      tg_id INTEGER NOT NULL,
      text TEXT NOT NULL,
      created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS weekly_reports(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      tg_id INTEGER NOT NULL,
      city TEXT NOT NULL,
      point TEXT NOT NULL,
      week_start TEXT NOT NULL,
      data_json TEXT NOT NULL,
      sent_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS notices(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      notice_type TEXT NOT NULL,
      city TEXT NOT NULL,
      point TEXT NOT NULL,
      report_date TEXT NOT NULL,
      notified_at TEXT NOT NULL,
      UNIQUE(notice_type, city, point, report_date)
    )
    """,
]

@dataclass
class User:
    tg_id: int
    first_name: str
    last_name: str
    full_name: str

class DB:
    def __init__(self, path: Path):
        self.path = path

    @asynccontextmanager
    async def connect(self):
        """Open aiosqlite connection as an async context manager.

        IMPORTANT: Do not `await` the connection and then enter it again via
        `async with`, otherwise aiosqlite will try to start its worker thread
        twice and raise `RuntimeError: threads can only be started once`.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.path.as_posix()) as db:
            await db.execute("PRAGMA journal_mode=WAL")
            await db.execute("PRAGMA foreign_keys=ON")
            yield db

    async def init(self) -> None:
        async with self.connect() as db:
            for s in SCHEMA:
                await db.execute(s)
            await db.commit()

    async def upsert_user(self, tg_id: int, first_name: str, last_name: str) -> None:
        full_name = f"{last_name} {first_name}".strip()
        now = dt.datetime.utcnow().isoformat()
        async with self.connect() as db:
            await db.execute(
                """
                INSERT INTO users(tg_id, first_name, last_name, full_name, registered_at)
                VALUES(?,?,?,?,?)
                ON CONFLICT(tg_id) DO UPDATE SET
                  first_name=excluded.first_name,
                  last_name=excluded.last_name,
                  full_name=excluded.full_name
                """,
                (tg_id, first_name, last_name, full_name, now),
            )
            await db.commit()

    async def get_user(self, tg_id: int) -> Optional[User]:
        async with self.connect() as db:
            cur = await db.execute(
                "SELECT tg_id, first_name, last_name, full_name FROM users WHERE tg_id=?",
                (tg_id,),
            )
            row = await cur.fetchone()
            if not row:
                return None
            return User(tg_id=row[0], first_name=row[1], last_name=row[2], full_name=row[3])

    async def all_user_ids(self) -> List[int]:
        async with self.connect() as db:
            cur = await db.execute("SELECT tg_id FROM users")
            rows = await cur.fetchall()
            return [int(r[0]) for r in rows]

    async def set_report_chat(self, city: str, point: str, chat_id: int) -> None:
        now = dt.datetime.utcnow().isoformat()
        async with self.connect() as db:
            await db.execute(
                """
                INSERT INTO report_chats(city, point, chat_id, set_at)
                VALUES(?,?,?,?)
                ON CONFLICT(city, point) DO UPDATE SET
                  chat_id=excluded.chat_id,
                  set_at=excluded.set_at
                """,
                (city, point, chat_id, now),
            )
            await db.commit()

    async def get_report_chat(self, city: str, point: str) -> Optional[int]:
        async with self.connect() as db:
            cur = await db.execute(
                "SELECT chat_id FROM report_chats WHERE city=? AND point=?",
                (city, point),
            )
            row = await cur.fetchone()
            return int(row[0]) if row else None

    async def add_open_report(self, tg_id: int, city: str, point: str, report_date: str, cash_morning: float, photo_file_id: str, sent_at: str) -> None:
        async with self.connect() as db:
            await db.execute(
                """
                INSERT INTO reports_open(tg_id, city, point, report_date, cash_morning, photo_file_id, sent_at)
                VALUES(?,?,?,?,?,?,?)
                """,
                (tg_id, city, point, report_date, cash_morning, photo_file_id, sent_at),
            )
            await db.commit()

    async def add_close_report(self, tg_id: int, city: str, point: str, report_date: str, cash_close: float, photo_file_id: str, revenue: float, conversion: float, yds_clients: int, yds_sales: int, sent_at: str) -> None:
        async with self.connect() as db:
            await db.execute(
                """
                INSERT INTO reports_close(tg_id, city, point, report_date, cash_close, photo_file_id, revenue, conversion, yds_clients, yds_sales, sent_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?)
                """,
                (tg_id, city, point, report_date, cash_close, photo_file_id, revenue, conversion, yds_clients, yds_sales, sent_at),
            )
            await db.commit()

    async def add_suggestion(self, tg_id: int, text: str) -> None:
        now = dt.datetime.utcnow().isoformat()
        async with self.connect() as db:
            await db.execute(
                "INSERT INTO suggestions(tg_id, text, created_at) VALUES(?,?,?)",
                (tg_id, text, now),
            )
            await db.commit()

    async def add_weekly(self, tg_id: int, city: str, point: str, week_start: str, data: Dict[str, Any], sent_at: str) -> None:
        async with self.connect() as db:
            await db.execute(
                """
                INSERT INTO weekly_reports(tg_id, city, point, week_start, data_json, sent_at)
                VALUES(?,?,?,?,?,?)
                """,
                (tg_id, city, point, week_start, json.dumps(data, ensure_ascii=False), sent_at),
            )
            await db.commit()

    async def has_open_report(self, city: str, point: str, report_date: str) -> bool:
        async with self.connect() as db:
            cur = await db.execute(
                "SELECT 1 FROM reports_open WHERE city=? AND point=? AND report_date=? LIMIT 1",
                (city, point, report_date),
            )
            row = await cur.fetchone()
            return bool(row)

    async def has_close_report(self, city: str, point: str, report_date: str) -> bool:
        async with self.connect() as db:
            cur = await db.execute(
                "SELECT 1 FROM reports_close WHERE city=? AND point=? AND report_date=? LIMIT 1",
                (city, point, report_date),
            )
            row = await cur.fetchone()
            return bool(row)

    async def mark_notice(self, notice_type: str, city: str, point: str, report_date: str) -> bool:
        now = dt.datetime.utcnow().isoformat()
        async with self.connect() as db:
            try:
                await db.execute(
                    "INSERT INTO notices(notice_type, city, point, report_date, notified_at) VALUES(?,?,?,?,?)",
                    (notice_type, city, point, report_date, now),
                )
                await db.commit()
                return True
            except Exception:
                return False
