"""指定したフォルダの中にあるファイルを一覧にする処理（スキャナー）。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class FileInfo:
    """1つのファイルについての情報。

    Attributes:
        path: ファイルの実際の場所（フルパス）。
        relative_path: 指定フォルダを基準にした相対パス。画面表示に使う。
        name: ファイル名（拡張子つき）。
        extension: 小文字にそろえた拡張子（例: ".pdf"）。拡張子がなければ空文字。
        size_bytes: ファイルサイズ（バイト）。
        modified_at: 最終更新日時（この PC のローカル時刻）。
    """

    path: Path
    relative_path: Path
    name: str
    extension: str
    size_bytes: int
    modified_at: datetime


def scan_files(folder: Path, *, recursive: bool = True) -> list[FileInfo]:
    """指定フォルダ内のファイルを集め、パスの順に並べて返す。

    Args:
        folder: 調べたいフォルダ。
        recursive: True ならサブフォルダの中も探す。

    Raises:
        FileNotFoundError: フォルダが存在しないとき。
        NotADirectoryError: ファイルなど、フォルダではないものを指定したとき。
        PermissionError: フォルダを読む権限がないとき。
    """
    root = Path(folder)
    if not root.exists():
        raise FileNotFoundError(f"フォルダが見つかりません: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"フォルダではありません: {root}")

    pattern = "**/*" if recursive else "*"
    files: list[FileInfo] = []
    for path in root.glob(pattern):
        if not path.is_file():
            continue
        if _is_hidden(path, root):
            continue
        stat = path.stat()
        files.append(
            FileInfo(
                path=path,
                relative_path=path.relative_to(root),
                name=path.name,
                extension=path.suffix.lower(),
                size_bytes=stat.st_size,
                modified_at=datetime.fromtimestamp(stat.st_mtime),
            )
        )

    files.sort(key=lambda info: info.relative_path.as_posix().lower())
    return files


def _is_hidden(path: Path, root: Path) -> bool:
    """名前が "." で始まるファイルや、隠しフォルダの中のファイルかを判定する。"""
    return any(part.startswith(".") for part in path.relative_to(root).parts)
