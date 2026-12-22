"""分類結果から「どのフォルダへ移動するか」の計画を組み立てる処理。

この段階（第2段階）では計画を表示するだけで、実際のファイル移動は行わない。
安全のため、確信度が低いファイルには移動先を割り当てず「保留」にする。
"""

from __future__ import annotations

from dataclasses import dataclass

from smart_file_organizer.core.classifier import (
    CATEGORY_ORDER,
    UNCATEGORIZED,
    ClassificationResult,
    classify_file,
)
from smart_file_organizer.core.scanner import FileInfo

# この値より確信度が低い分類は、移動先を決めずに保留する。
DEFAULT_CONFIDENCE_THRESHOLD = 0.5


@dataclass(frozen=True)
class PlanItem:
    """1つのファイルに対する整理の計画。

    Attributes:
        file: 対象のファイル情報。
        classification: 分類結果。
        destination_folder: 移動先（予定）のフォルダ名。保留のときは None。
    """

    file: FileInfo
    classification: ClassificationResult
    destination_folder: str | None

    @property
    def will_move(self) -> bool:
        """この計画で移動予定になっているかを返す。"""
        return self.destination_folder is not None


def build_plan(
    files: list[FileInfo],
    *,
    confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
) -> list[PlanItem]:
    """ファイル一覧から整理の計画を作る。

    確信度がしきい値未満、またはカテゴリが「未分類」のファイルは
    destination_folder を None（保留）にする。無理に分類しないため。
    """
    plan: list[PlanItem] = []
    for info in files:
        result = classify_file(info)
        confident = result.confidence >= confidence_threshold and result.category != UNCATEGORIZED
        destination = result.category if confident else None
        plan.append(PlanItem(file=info, classification=result, destination_folder=destination))
    return plan


def summarize_plan(plan: list[PlanItem]) -> dict[str, int]:
    """カテゴリごとの件数を集計する。表示順は CATEGORY_ORDER に従う。"""
    counts: dict[str, int] = {}
    for item in plan:
        category = item.classification.category
        counts[category] = counts.get(category, 0) + 1

    order = {category: index for index, category in enumerate(CATEGORY_ORDER)}
    return dict(sorted(counts.items(), key=lambda kv: (order.get(kv[0], len(order)), kv[0])))
