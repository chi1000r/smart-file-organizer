"""scanner.py（ファイル一覧の作成）のテスト。"""

from __future__ import annotations

from pathlib import Path

import pytest

from smart_file_organizer.core.scanner import scan_files


def test_scan_files_recursive_finds_files(sample_folder: Path) -> None:
    files = scan_files(sample_folder)
    names = [info.relative_path.as_posix() for info in files]

    assert names == [
        "notes.xyz",
        "photo.JPG",
        "README",
        "report.pdf",
        "song.mp3",
        "sub/script.py",
    ]


def test_scan_files_ignores_hidden_files(sample_folder: Path) -> None:
    names = [info.name for info in scan_files(sample_folder)]
    assert ".hidden.txt" not in names


def test_scan_files_without_recursive(sample_folder: Path) -> None:
    names = [info.relative_path.as_posix() for info in scan_files(sample_folder, recursive=False)]
    assert "sub/script.py" not in names
    assert len(names) == 5


def test_scan_files_collects_file_info(sample_folder: Path) -> None:
    files = {info.name: info for info in scan_files(sample_folder)}

    photo = files["photo.JPG"]
    assert photo.extension == ".jpg"
    assert photo.size_bytes == 103
    assert photo.modified_at is not None

    readme = files["README"]
    assert readme.extension == ""
    assert readme.size_bytes == len("no extension")


def test_scan_files_missing_folder_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        scan_files(tmp_path / "does_not_exist")


def test_scan_files_file_path_raises(sample_folder: Path) -> None:
    with pytest.raises(NotADirectoryError):
        scan_files(sample_folder / "report.pdf")
