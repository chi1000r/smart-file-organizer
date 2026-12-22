"""文章の意味を数値のベクトルにして、似ているかどうかを計算する処理（第4段階）。"""

from __future__ import annotations

import math

from smart_file_organizer.ai.model import MODEL_NAME, load_model


def embed_texts(texts: list[str], *, model_name: str = MODEL_NAME) -> list[list[float]]:
    """複数の文章を数値のベクトルに変換する。"""
    model = load_model(model_name)
    vectors = model.encode(texts, normalize_embeddings=True)
    return [[float(value) for value in vector] for vector in vectors]


def cosine_similarity(vector_a: list[float], vector_b: list[float]) -> float:
    """2つのベクトルの向きの近さ（-1.0〜1.0）を返す。

    1.0 に近いほど、意味が近いことを表す。
    """
    dot = math.fsum(a * b for a, b in zip(vector_a, vector_b, strict=True))
    norm_a = math.sqrt(math.fsum(a * a for a in vector_a))
    norm_b = math.sqrt(math.fsum(b * b for b in vector_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)
