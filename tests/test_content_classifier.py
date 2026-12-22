"""内容の分類（ai/content_classifier.py）と AI 分類の組み込みのテスト。

実際の AI モデルは使わず、ベクトルの計算部分を差し替えて確かめる。
"""

from __future__ import annotations

from pathlib import Path

import pytest

import smart_file_organizer.ai.content_classifier as content_module
from smart_file_organizer.ai.content_classifier import (
    ContentClassification,
    ContentClassifier,
)
from smart_file_organizer.core.classifier import UNCATEGORIZED, classify_file
from smart_file_organizer.core.organizer import build_plan
from smart_file_organizer.core.scanner import scan_files


@pytest.fixture()
def fake_embeddings(monkeypatch: pytest.MonkeyPatch) -> None:
    """分類の見本の文と本文を、決まったベクトルに差し替える。"""

    def fake_embed(texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            if "請求" in text or "金額" in text:
                vectors.append([1.0, 0.0])
            elif "契約" in text or "約束" in text:
                vectors.append([0.0, 1.0])
            else:
                vectors.append([0.5, 0.5])
        return vectors

    monkeypatch.setattr(content_module, "embed_texts", fake_embed)


def test_classify_text_picks_closest_category(fake_embeddings: None) -> None:
    classifier = ContentClassifier(
        threshold=0.5,
        category_examples={"請求書・領収書": ("金額の書類",), "契約書": ("約束の書類",)},
    )

    result = classifier.classify_text("請求書の金額は1000円です")

    assert result.category == "請求書・領収書"
    assert result.similarity == pytest.approx(1.0)
    assert "請求書・領収書" in result.reason


def test_classify_text_returns_none_when_not_close_enough(fake_embeddings: None) -> None:
    classifier = ContentClassifier(
        threshold=0.99,
        category_examples={"請求書・領収書": ("金額の書類",), "契約書": ("約束の書類",)},
    )

    result = classifier.classify_text("まったく関係のない文章")

    assert result.category is None
    assert "十分近くありませんでした" in result.reason


def test_classify_text_handles_empty_text(fake_embeddings: None) -> None:
    classifier = ContentClassifier(threshold=0.5, category_examples={"A": ("a",)})

    result = classifier.classify_text("   ")

    assert result.category is None
    assert "空" in result.reason


class _FakeContentClassifier:
    """テスト用に、決まった結果を返す分類器。"""

    def __init__(self, result: ContentClassification) -> None:
        self.result = result

    def classify_text(self, text: str) -> ContentClassification:
        return self.result


def test_classify_file_uses_content_classifier_for_documents(tmp_path: Path) -> None:
    path = tmp_path / "invoice.txt"
    path.write_text("請求書 合計金額 1000円", encoding="utf-8")
    info = scan_files(tmp_path)[0]
    fake = _FakeContentClassifier(
        ContentClassification("請求書・領収書", 0.8, "本文が「請求書・領収書」に近い内容です")
    )

    result = classify_file(info, content_classifier=fake)  # type: ignore[arg-type]

    assert result.category == "文書"
    assert result.subcategory == "請求書・領収書"
    assert result.confidence == pytest.approx(0.8)


def test_build_plan_puts_ai_documents_into_content_folder(tmp_path: Path) -> None:
    (tmp_path / "invoice.txt").write_text("請求書 合計金額 1000円", encoding="utf-8")
    fake = _FakeContentClassifier(
        ContentClassification("請求書・領収書", 0.8, "本文が「請求書・領収書」に近い内容です")
    )

    plan = build_plan(scan_files(tmp_path), content_classifier=fake)  # type: ignore[arg-type]

    assert plan[0].destination_folder == "文書/請求書・領収書"
    assert plan[0].will_move is True


def test_build_plan_keeps_uncertain_ai_result_pending(tmp_path: Path) -> None:
    (tmp_path / "memo.txt").write_text("関係のない文章", encoding="utf-8")
    fake = _FakeContentClassifier(ContentClassification(None, 0.2, "判定できませんでした"))

    plan = build_plan(scan_files(tmp_path), content_classifier=fake)  # type: ignore[arg-type]

    assert plan[0].classification.category == UNCATEGORIZED
    assert plan[0].destination_folder is None
    assert plan[0].will_move is False


def test_classify_file_falls_back_when_no_text(tmp_path: Path) -> None:
    (tmp_path / "empty.txt").write_text("", encoding="utf-8")
    info = scan_files(tmp_path)[0]
    fake = _FakeContentClassifier(
        ContentClassification("請求書・領収書", 0.8, "should not be used")
    )

    result = classify_file(info, content_classifier=fake)  # type: ignore[arg-type]

    assert result.category == "文書"
    assert result.subcategory is None
    assert "取り出せなかった" in result.reason
