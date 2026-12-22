"""organizer.py（実際の移動と履歴）のテスト。"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from smart_file_organizer.core.organizer import (
    build_plan,
    move_planned_files,
    summarize_results,
)
from smart_file_organizer.core.scanner import scan_files
from smart_file_organizer.database.db import recent_history


@pytest.fixture()
def work_folder(tmp_path: Path) -> Path:
    """移動のテスト用フォルダを用意する。"""
    folder = tmp_path / "work"
    folder.mkdir()
    (folder / "report.pdf").write_text("report", encoding="utf-8")
    (folder / "photo.jpg").write_text("photo", encoding="utf-8")
    (folder / "notes.xyz").write_text("unknown", encoding="utf-8")
    return folder


def test_move_planned_files_moves_only_confident_files(work_folder: Path, tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    plan = build_plan(scan_files(work_folder))

    results = move_planned_files(plan, work_folder, db_path)

    assert (work_folder / "文書" / "report.pdf").read_text(encoding="utf-8") == "report"
    assert (work_folder / "画像" / "photo.jpg").exists()
    assert not (work_folder / "report.pdf").exists()
    assert not (work_folder / "photo.jpg").exists()
    # 未分類のファイルには触らない
    assert (work_folder / "notes.xyz").exists()
    assert summarize_results(results) == {"moved": 2, "skipped": 0, "failed": 0}

    entries = recent_history(db_path)
    assert len(entries) == 2
    assert {entry.status for entry in entries} == {"moved"}
    assert {entry.category for entry in entries} == {"文書", "画像"}


def test_move_planned_files_does_not_overwrite_same_name(tmp_path: Path) -> None:
    folder = tmp_path / "work"
    folder.mkdir()
    (folder / "report.pdf").write_text("new", encoding="utf-8")
    (folder / "文書").mkdir()
    (folder / "文書" / "report.pdf").write_text("existing", encoding="utf-8")
    db_path = tmp_path / "history.db"

    results = move_planned_files(build_plan(scan_files(folder)), folder, db_path)

    assert (folder / "文書" / "report.pdf").read_text(encoding="utf-8") == "existing"
    renamed = folder / "文書" / "report (1).pdf"
    assert renamed.read_text(encoding="utf-8") == "new"
    moved = next(r for r in results if r.source_path.name == "report.pdf" and r.status == "moved")
    assert moved.destination_path == renamed
    assert "番号" in moved.note


def test_file_already_in_category_folder_is_skipped(tmp_path: Path) -> None:
    folder = tmp_path / "work"
    folder.mkdir()
    (folder / "文書").mkdir()
    (folder / "文書" / "old.pdf").write_text("old", encoding="utf-8")

    results = move_planned_files(build_plan(scan_files(folder)), folder, tmp_path / "h.db")

    result = next(r for r in results if r.source_path.name == "old.pdf")
    assert result.status == "skipped"
    assert (folder / "文書" / "old.pdf").exists()


def test_failed_move_is_recorded_and_others_continue(
    work_folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_move = shutil.move

    def flaky_move(src: str, dst: str) -> None:
        if src.endswith("photo.jpg"):
            raise OSError("disk full")
        real_move(src, dst)

    monkeypatch.setattr("smart_file_organizer.core.organizer.shutil.move", flaky_move)
    db_path = tmp_path / "history.db"

    results = move_planned_files(build_plan(scan_files(work_folder)), work_folder, db_path)

    by_name = {r.source_path.name: r for r in results}
    assert by_name["photo.jpg"].status == "failed"
    assert "disk full" in by_name["photo.jpg"].note
    assert (work_folder / "photo.jpg").exists()
    # 失敗しても他のファイルの移動は続く
    assert by_name["report.pdf"].status == "moved"
    entries = recent_history(db_path)
    assert any(entry.status == "failed" for entry in entries)
