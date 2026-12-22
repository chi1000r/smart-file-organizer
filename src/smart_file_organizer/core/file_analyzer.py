"""ファイルの中身からテキストを取り出す処理（第4段階で実装予定）。

第4段階では、テキスト・Word・PDF などから文章を取り出し、
ローカルの AI モデル（sentence-transformers）で意味を比べて分類する。
このファイルは現在、置き場所だけ用意してある。
"""

from __future__ import annotations

from pathlib import Path


def extract_text(path: Path) -> str:
    """ファイルから分類に使うテキストを取り出す（未実装）。"""
    raise NotImplementedError("テキスト抽出は第4段階で実装予定です。")
