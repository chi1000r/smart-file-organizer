"""ローカルの AI モデルを読み込む処理（第4段階で実装予定）。

モデルは初回だけダウンロードし、ファイルの内容は外部に送らない。
モデルのファイルは .gitignore で Git 管理から外している。
"""

from __future__ import annotations

from typing import Any

MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"


def load_model(model_name: str = MODEL_NAME) -> Any:
    """sentence-transformers のモデルを読み込む（未実装）。"""
    raise NotImplementedError("ローカルAIモデルの読み込みは第4段階で実装予定です。")
