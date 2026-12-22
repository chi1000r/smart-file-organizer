"""classifier.py（拡張子による分類）のテスト。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from smart_file_organizer.core.classifier import UNCATEGORIZED, classify_extension, classify_file
from smart_file_organizer.core.scanner import FileInfo


@pytest.mark.parametrize(
    ("extension", "expected"),
    [
        (".pdf", "文書"),
        (".docx", "文書"),
        (".png", "画像"),
        (".mp4", "動画"),
        (".mp3", "音声"),
        (".zip", "圧縮ファイル"),
        (".py", "プログラム"),
        (".exe", "実行ファイル"),
    ],
)
def test_classify_extension(extension: str, expected: str) -> None:
    result = classify_extension(extension)
    assert result.category == expected
    assert result.confidence == 1.0
    assert extension in result.reason


def test_classify_extension_is_case_insensitive() -> None:
    assert classify_extension(".PDF").category == "文書"
    assert classify_extension(".JPG").category == "画像"


def test_unknown_extension_is_uncategorized_with_low_confidence() -> None:
    result = classify_extension(".xyz")
    assert result.category == UNCATEGORIZED
    assert result.confidence == 0.0
    assert ".xyz" in result.reason


def test_no_extension_is_uncategorized() -> None:
    result = classify_extension("")
    assert result.category == UNCATEGORIZED
    assert result.confidence == 0.0


def test_classify_file_uses_extension(tmp_path: Path) -> None:
    info = FileInfo(
        path=tmp_path / "memo.txt",
        relative_path=Path("memo.txt"),
        name="memo.txt",
        extension=".txt",
        size_bytes=5,
        modified_at=datetime(2026, 1, 1, 12, 0),
    )
    result = classify_file(info)
    assert result.category == "文書"
    assert result.confidence == 1.0
