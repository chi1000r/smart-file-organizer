"""organizer.py（整理計画の作成・集計）のテスト。"""

from __future__ import annotations

from pathlib import Path

from smart_file_organizer.core.classifier import UNCATEGORIZED
from smart_file_organizer.core.organizer import build_plan, summarize_plan
from smart_file_organizer.core.scanner import scan_files


def test_build_plan_assigns_destinations(sample_folder: Path) -> None:
    plan = build_plan(scan_files(sample_folder))
    by_name = {item.file.name: item for item in plan}

    assert by_name["report.pdf"].destination_folder == "文書"
    assert by_name["photo.JPG"].destination_folder == "画像"
    assert by_name["song.mp3"].destination_folder == "音声"
    assert by_name["script.py"].destination_folder == "プログラム"


def test_build_plan_keeps_uncertain_files_pending(sample_folder: Path) -> None:
    plan = build_plan(scan_files(sample_folder))
    by_name = {item.file.name: item for item in plan}

    for name in ("notes.xyz", "README"):
        item = by_name[name]
        assert item.classification.category == UNCATEGORIZED
        assert item.destination_folder is None
        assert item.will_move is False


def test_build_plan_respects_threshold(sample_folder: Path) -> None:
    plan = build_plan(scan_files(sample_folder), confidence_threshold=1.1)
    assert all(item.destination_folder is None for item in plan)


def test_build_plan_does_not_move_files(sample_folder: Path) -> None:
    before = sorted(p.relative_to(sample_folder).as_posix() for p in sample_folder.rglob("*"))
    build_plan(scan_files(sample_folder))
    after = sorted(p.relative_to(sample_folder).as_posix() for p in sample_folder.rglob("*"))
    assert before == after


def test_summarize_plan_counts_in_display_order(sample_folder: Path) -> None:
    summary = summarize_plan(build_plan(scan_files(sample_folder)))

    assert summary == {
        "文書": 1,
        "画像": 1,
        "音声": 1,
        "プログラム": 1,
        "未分類": 2,
    }
    assert list(summary) == ["文書", "画像", "音声", "プログラム", "未分類"]
