"""database/db.py（履歴の保存）のテスト。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from smart_file_organizer.database.db import (
    add_history_entry,
    init_database,
    recent_history,
)


def test_init_database_creates_file_and_table(tmp_path: Path) -> None:
    db_path = tmp_path / "sub" / "history.db"

    init_database(db_path)

    assert db_path.exists()


def test_add_and_read_history_entry(tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    when = datetime(2026, 12, 22, 10, 30, 0)

    entry_id = add_history_entry(
        db_path,
        source_path="C:/Users/sato/Desktop/report.pdf",
        destination_path="C:/Users/sato/Desktop/文書/report.pdf",
        category="文書",
        status="moved",
        note="移動しました",
        moved_at=when,
    )
    entries = recent_history(db_path)

    assert len(entries) == 1
    entry = entries[0]
    assert entry.id == entry_id
    assert entry.moved_at == "2026-12-22T10:30:00"
    assert entry.source_path == "C:/Users/sato/Desktop/report.pdf"
    assert entry.destination_path == "C:/Users/sato/Desktop/文書/report.pdf"
    assert entry.category == "文書"
    assert entry.status == "moved"
    assert entry.note == "移動しました"


def test_recent_history_returns_newest_first_and_respects_limit(tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    for index in range(3):
        add_history_entry(
            db_path,
            source_path=f"file{index}.pdf",
            destination_path=f"文書/file{index}.pdf",
            category="文書",
            status="moved",
        )

    entries = recent_history(db_path, limit=2)

    assert [entry.source_path for entry in entries] == ["file2.pdf", "file1.pdf"]


def test_recent_history_returns_empty_when_database_missing(tmp_path: Path) -> None:
    assert recent_history(tmp_path / "no_such.db") == []
