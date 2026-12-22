"""整理の履歴と設定を SQLite に保存する処理（第3段階で実装予定）。

履歴は data フォルダの中に保存し、Git には含めない。
"""

from __future__ import annotations

from pathlib import Path


def init_database(db_path: Path) -> None:
    """データベースとテーブルを準備する（未実装）。"""
    raise NotImplementedError("履歴の保存は第3段階で実装予定です。")
