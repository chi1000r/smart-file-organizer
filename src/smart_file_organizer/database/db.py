"""整理の履歴を SQLite に保存する処理（第3段階）。

履歴はユーザーのホームフォルダの ``.smart-file-organizer/history.db`` に保存する。
Git の管理対象にはならない。
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

DEFAULT_DB_DIR_NAME = ".smart-file-organizer"
DEFAULT_DB_FILE_NAME = "history.db"

# 画面に表示するときの状態の日本語名。
MOVE_STATUS_LABELS: dict[str, str] = {
    "moved": "移動済み",
    "skipped": "スキップ",
    "failed": "失敗",
}


def default_db_path() -> Path:
    """履歴データベースの既定の保存場所を返す。"""
    return Path.home() / DEFAULT_DB_DIR_NAME / DEFAULT_DB_FILE_NAME


@contextmanager
def _connection(db_path: Path) -> Iterator[sqlite3.Connection]:
    """データベースに接続し、終わったら自動で保存・切断する。"""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_database(db_path: Path) -> None:
    """データベースとテーブルを準備する。何度呼んでも安全。"""
    with _connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS move_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                moved_at TEXT NOT NULL,
                source_path TEXT NOT NULL,
                destination_path TEXT,
                category TEXT NOT NULL,
                status TEXT NOT NULL,
                note TEXT
            )
            """
        )


@dataclass(frozen=True)
class HistoryEntry:
    """整理の履歴1件分。"""

    id: int
    moved_at: str
    source_path: str
    destination_path: str | None
    category: str
    status: str
    note: str | None


def add_history_entry(
    db_path: Path,
    *,
    source_path: Path | str,
    destination_path: Path | str | None,
    category: str,
    status: str,
    note: str | None = None,
    moved_at: datetime | None = None,
) -> int:
    """履歴を1件保存し、その id を返す。"""
    timestamp = (moved_at or datetime.now()).isoformat(timespec="seconds")
    init_database(db_path)
    with _connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO move_history
                (moved_at, source_path, destination_path, category, status, note)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                timestamp,
                str(source_path),
                str(destination_path) if destination_path is not None else None,
                category,
                status,
                note,
            ),
        )
        return int(cursor.lastrowid or 0)


def recent_history(db_path: Path, *, limit: int = 20) -> list[HistoryEntry]:
    """新しい順に履歴を返す。履歴がまだ無いときは空のリストを返す。"""
    if not Path(db_path).exists():
        return []
    init_database(db_path)
    with _connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, moved_at, source_path, destination_path, category, status, note
            FROM move_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [HistoryEntry(*row) for row in rows]
