"""分類結果から「どのフォルダへ移動するか」の計画を組み立て、移動を実行する処理。

計画作り（build_plan）はファイルを動かさない。
移動の実行（move_planned_files）は、ユーザーが確認したあとに呼び出す。
安全のため、確信度が低いファイルには移動先を割り当てず「保留」にする。
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from smart_file_organizer.ai.content_classifier import ContentClassifier
from smart_file_organizer.core.classifier import (
    CATEGORY_ORDER,
    UNCATEGORIZED,
    ClassificationResult,
    classify_file,
)
from smart_file_organizer.core.scanner import FileInfo
from smart_file_organizer.database.db import add_history_entry, default_db_path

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
    content_classifier: ContentClassifier | None = None,
) -> list[PlanItem]:
    """ファイル一覧から整理の計画を作る。

    確信度がしきい値未満、またはカテゴリが「未分類」のファイルは
    destination_folder を None（保留）にする。無理に分類しないため。

    content_classifier を渡すと、文書は本文をローカルAIで読んで
    「文書/請求書・領収書」のように内容の分類まで使って移動先を決める。
    """
    plan: list[PlanItem] = []
    for info in files:
        result = classify_file(info, content_classifier=content_classifier)
        confident = result.confidence >= confidence_threshold and result.category != UNCATEGORIZED
        destination: str | None = None
        if confident:
            destination = result.category
            if result.subcategory:
                destination = f"{result.category}/{result.subcategory}"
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


@dataclass(frozen=True)
class MoveResult:
    """1つのファイルの移動結果。

    Attributes:
        item: もとの整理計画。
        status: "moved"（移動できた）、"skipped"（移動不要）、"failed"（失敗）のどれか。
        source_path: 移動前のファイル。
        destination_path: 移動先のファイル。失敗したときは None。
        note: 結果についての日本語の説明。
    """

    item: PlanItem
    status: str
    source_path: Path
    destination_path: Path | None
    note: str

    @property
    def moved(self) -> bool:
        """実際に移動できたかを返す。"""
        return self.status == "moved"


def move_planned_files(
    plan: list[PlanItem],
    folder: Path,
    db_path: Path | None = None,
    *,
    now: datetime | None = None,
) -> list[MoveResult]:
    """移動対象のファイルを実際に移動し、結果を履歴に保存する。

    守ること:
    - 保留（destination_folder が None）のファイルには触らない。
    - 移動先に同じ名前のファイルがあれば、上書きせず「名前 (1).ext」のように番号を付ける。
    - すでに分類先のフォルダの中にあるファイルは移動しない。
    - 1件の移動に失敗しても処理を止めず、結果を記録して次へ進む。
    """
    root = Path(folder)
    database = Path(db_path) if db_path is not None else default_db_path()
    results: list[MoveResult] = []

    for item in plan:
        if not item.will_move or item.destination_folder is None:
            continue

        source = item.file.path
        target_dir = root / item.destination_folder

        if source.parent == target_dir:
            result = MoveResult(
                item,
                "skipped",
                source,
                source,
                "すでに分類先のフォルダの中にあります",
            )
            _record_result(database, result, now)
            results.append(result)
            continue

        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            destination = _unique_destination(target_dir / source.name)
            if destination.name != source.name:
                note = "同じ名前のファイルがあるため番号を付けました"
            else:
                note = "移動しました"
            shutil.move(str(source), str(destination))
        except OSError as exc:
            result = MoveResult(item, "failed", source, None, f"移動できませんでした: {exc}")
            _record_result(database, result, now)
            results.append(result)
            continue

        result = MoveResult(item, "moved", source, destination, note)
        _record_result(database, result, now)
        results.append(result)

    return results


def summarize_results(results: list[MoveResult]) -> dict[str, int]:
    """状態ごとの件数を返す。"""
    counts = {"moved": 0, "skipped": 0, "failed": 0}
    for result in results:
        counts[result.status] = counts.get(result.status, 0) + 1
    return counts


def _unique_destination(destination: Path) -> Path:
    """同じ名前のファイルがあるときは「名前 (1).ext」のように番号を付ける。"""
    if not destination.exists():
        return destination

    counter = 1
    while True:
        candidate = destination.with_name(f"{destination.stem} ({counter}){destination.suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def _record_result(db_path: Path, result: MoveResult, now: datetime | None) -> None:
    """1件の結果を履歴データベースに保存する。"""
    add_history_entry(
        db_path,
        source_path=result.source_path,
        destination_path=result.destination_path,
        category=result.item.classification.category,
        status=result.status,
        note=result.note,
        moved_at=now,
    )
