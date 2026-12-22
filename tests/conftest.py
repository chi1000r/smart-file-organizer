"""テスト共通の準備（フィクスチャ）。"""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture()
def sample_folder(tmp_path: Path) -> Path:
    """テスト用のファイルが入ったフォルダを用意する。"""
    (tmp_path / "report.pdf").write_bytes(b"%PDF-1.4 sample report")
    (tmp_path / "photo.JPG").write_bytes(b"\xff\xd8\xff" + b"0" * 100)
    (tmp_path / "song.mp3").write_bytes(b"ID3" + b"0" * 50)
    (tmp_path / "notes.xyz").write_text("unknown extension", encoding="utf-8")
    (tmp_path / "README").write_text("no extension", encoding="utf-8")

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "script.py").write_text("print('hello')\n", encoding="utf-8")
    (sub / ".hidden.txt").write_text("hidden file", encoding="utf-8")
    return tmp_path
