"""file_analyzer.py（ファイルの本文からテキストを取り出す処理）のテスト。"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from smart_file_organizer.core.file_analyzer import extract_text


def test_extract_text_from_utf8_text_file(tmp_path: Path) -> None:
    path = tmp_path / "memo.txt"
    path.write_text("これはテストの文章です。", encoding="utf-8")

    assert extract_text(path) == "これはテストの文章です。"


def test_extract_text_from_shift_jis_text_file(tmp_path: Path) -> None:
    path = tmp_path / "memo.txt"
    path.write_bytes("日本語のメモです。".encode("cp932"))

    assert extract_text(path) == "日本語のメモです。"


def test_extract_text_respects_max_chars(tmp_path: Path) -> None:
    path = tmp_path / "long.txt"
    path.write_text("あ" * 100, encoding="utf-8")

    assert extract_text(path, max_chars=10) == "あ" * 10


def test_extract_text_from_docx(tmp_path: Path) -> None:
    path = tmp_path / "doc.docx"
    xml = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body><w:p><w:r><w:t>請求書の本文です</w:t></w:r></w:p>"
        "<w:p><w:r><w:t>合計 1000円</w:t></w:r></w:p></w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", xml.encode("utf-8"))

    text = extract_text(path)

    assert "請求書の本文です" in text
    assert "合計 1000円" in text


def test_extract_text_returns_empty_for_unsupported_file(tmp_path: Path) -> None:
    path = tmp_path / "photo.jpg"
    path.write_bytes(b"\xff\xd8\xff\xe0")

    assert extract_text(path) == ""


def test_extract_text_returns_empty_for_broken_pdf(tmp_path: Path) -> None:
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.4 not a real pdf")

    assert extract_text(path) == ""


def test_extract_text_returns_empty_for_missing_file(tmp_path: Path) -> None:
    assert extract_text(tmp_path / "no_such.txt") == ""


def test_extract_text_from_pdf_blank_page(tmp_path: Path) -> None:
    pypdf = pytest.importorskip("pypdf")
    path = tmp_path / "blank.pdf"
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with path.open("wb") as file:
        writer.write(file)

    assert extract_text(path) == ""
