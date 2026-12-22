"""ローカルの AI モデルを読み込む処理（第4段階）。

モデルは初回だけダウンロードし、ファイルの内容は外部に送らない。
ダウンロードしたモデルは PC の中に保存される。
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
INSTALL_HINT = 'pip install -e ".[ai]"'


class AIUnavailableError(RuntimeError):
    """ローカル AI に必要なライブラリが入っていないときのエラー。"""


@lru_cache(maxsize=2)
def load_model(model_name: str = MODEL_NAME) -> Any:
    """sentence-transformers のモデルを読み込む。

    初回はモデルのダウンロードが走るため、少し時間がかかる。
    """
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise AIUnavailableError(
            "ローカル AI の部品（sentence-transformers）が入っていません。"
            f"次のコマンドで追加できます: {INSTALL_HINT}"
        ) from exc
    return SentenceTransformer(model_name)
