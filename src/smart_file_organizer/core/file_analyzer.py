"""ファイルの中身から、分類に使うテキストを取り出す処理（第4段階）。

対応している形式:
- 拡張子が .txt / .md / .markdown / .csv / .log のテキストファイル
- PDF（pypdf を使う。入っていなければ空文字を返す）
- Word の .docx（Python 標準の zipfile と XML で読む）

取り出せない形式や、壊れたファイルのときは空文字を返す。
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from xml.etree import ElementTree

# そのまま文字として読めるテキストファイルの拡張子。
TEXT_EXTENSIONS: tuple[str, ...] = (".txt", ".md", ".markdown", ".csv", ".log")

# 分類に使うのは先頭のこの文字数まで（長い本などで遅くならないように）。
MAX_TEXT_CHARS = 4000

_DOCX_NAMESPACE = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def extract_text(path: Path, *, max_chars: int = MAX_TEXT_CHARS) -> str:
    """ファイルから分類に使うテキストを取り出す。取り出せなければ空文字。"""
    path = Path(path)
    if not path.is_file():
        return ""

    suffix = path.suffix.lower()
    try:
        if suffix in TEXT_EXTENSIONS:
            text = _read_plain_text(path)
        elif suffix == ".pdf":
            text = _read_pdf_text(path, max_chars=max_chars)
        elif suffix == ".docx":
            text = _read_docx_text(path, max_chars=max_chars)
        else:
            return ""
    except Exception:  # 壊れたファイルや権限エラーでも、処理全体は止めない
        return ""

    return text[:max_chars].strip()


def _read_plain_text(path: Path) -> str:
    """テキストファイルを読む。文字コードは UTF-8 と Shift_JIS 系を順に試す。"""
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp932"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="ignore")


def _read_pdf_text(path: Path, *, max_chars: int) -> str:
    """PDF からテキストを取り出す（pypdf が必要）。"""
    try:
        from pypdf import PdfReader
    except ImportError:
        return ""

    reader = PdfReader(path)
    chunks: list[str] = []
    total = 0
    for page in reader.pages:
        try:
            page_text = page.extract_text() or ""
        except Exception:  # ページ単位の失敗は飛ばして続ける
            continue
        chunks.append(page_text)
        total += len(page_text)
        if total >= max_chars:
            break
    return "\n".join(chunks)


def _read_docx_text(path: Path, *, max_chars: int) -> str:
    """Word の .docx から段落のテキストを取り出す（標準ライブラリだけで読む）。"""
    with zipfile.ZipFile(path) as archive:
        xml_bytes = archive.read("word/document.xml")

    root = ElementTree.fromstring(xml_bytes)
    paragraphs: list[str] = []
    total = 0
    for paragraph in root.iter(f"{_DOCX_NAMESPACE}p"):
        text = "".join(node.text or "" for node in paragraph.iter(f"{_DOCX_NAMESPACE}t"))
        paragraphs.append(text)
        total += len(text)
        if total >= max_chars:
            break
    return "\n".join(paragraphs)
