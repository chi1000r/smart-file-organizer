"""コマンドライン（Typer）のコマンドと画面表示の定義。

- classify: 分類だけを表示するドライラン
- organize: 確認のあと、実際にファイルを移動して履歴を残す
- history: これまでの移動の履歴を表示する
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Annotated, Any

import typer

from smart_file_organizer import __version__
from smart_file_organizer.ai.content_classifier import ContentClassifier
from smart_file_organizer.ai.model import AIUnavailableError
from smart_file_organizer.core.classifier import CATEGORY_ORDER, UNCATEGORIZED, ClassificationResult
from smart_file_organizer.core.organizer import (
    MoveResult,
    PlanItem,
    build_plan,
    move_planned_files,
    summarize_plan,
    summarize_results,
)
from smart_file_organizer.core.scanner import FileInfo, scan_files
from smart_file_organizer.database.db import (
    MOVE_STATUS_LABELS,
    default_db_path,
    recent_history,
)

app = typer.Typer(
    help="フォルダ内のファイルを分類し、確認のあとで整理・移動します。",
    no_args_is_help=True,
    add_completion=False,
)


def _version_callback(value: bool) -> bool:
    if value:
        typer.echo(f"smart-file-organizer {__version__}")
        raise typer.Exit()
    return value


@app.callback()
def root(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_version_callback,
            is_eager=True,
            help="バージョンを表示して終了します。",
        ),
    ] = False,
) -> None:
    """Smart File Organizer のコマンドライン入口。"""


@app.command()
def classify(
    folder: Annotated[Path, typer.Argument(help="分類したいフォルダのパス")],
    recursive: Annotated[
        bool,
        typer.Option(
            "--recursive/--no-recursive",
            help="サブフォルダの中も探すかどうか（既定は探す）",
        ),
    ] = True,
    json_output: Annotated[bool, typer.Option("--json", help="結果を JSON 形式で出力する")] = False,
    ai: Annotated[
        bool,
        typer.Option(
            "--ai",
            help="文書の中身をローカル AI で読んで、内容の分類（請求書・契約書 など）も行います",
        ),
    ] = False,
    fix: Annotated[
        bool,
        typer.Option("--fix", help="表示された結果を見ながら、移動先を対話的に修正します"),
    ] = False,
) -> None:
    """フォルダ内のファイルを分類し、結果を表示します（ファイルは移動しません）。"""
    try:
        files = scan_files(folder, recursive=recursive)
    except (FileNotFoundError, NotADirectoryError, PermissionError) as exc:
        typer.echo(f"エラー: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    plan = _build_plan_or_exit(files, ai)
    if fix:
        plan = apply_manual_fixes(plan)
    if json_output:
        typer.echo(json.dumps(plan_to_dict(folder, recursive, plan), ensure_ascii=False, indent=2))
        return

    typer.echo(format_plan(folder, recursive, plan))


def _build_plan_or_exit(files: list[FileInfo], ai: bool) -> list[PlanItem]:
    """計画を作る。AI の部品が入っていないときは、理由を表示して終了する。"""
    content_classifier = ContentClassifier() if ai else None
    try:
        return build_plan(files, content_classifier=content_classifier)
    except AIUnavailableError as exc:
        typer.echo(f"エラー: {exc}", err=True)
        raise typer.Exit(code=1) from exc


def apply_manual_fixes(plan: list[PlanItem]) -> list[PlanItem]:
    """表示された計画を見ながら、移動先を対話的に修正する。"""
    if not plan:
        return plan

    items = list(plan)
    typer.echo("")
    typer.echo("--- 分類結果の修正 ---")
    _print_numbered_plan(items)
    while True:
        choice = typer.prompt(
            "修正したい番号を入力（終了するときは何も入力せず Enter）",
            default="",
            show_default=False,
        ).strip()
        if not choice:
            break
        if not choice.isdigit() or not 1 <= int(choice) <= len(items):
            typer.echo(f"1〜{len(items)} の番号を入力してください。")
            continue

        index = int(choice) - 1
        item = items[index]
        current = item.destination_folder or "保留"
        typer.echo(f"{index + 1}: {item.file.relative_path.as_posix()} の今の移動先: {current}")
        new_destination = typer.prompt(
            "新しい移動先のフォルダ名（例: 請求書、文書/契約書。保留にするなら「保留」）"
        ).strip()
        if not new_destination:
            typer.echo("変更しませんでした。")
            continue

        if new_destination == "保留":
            result = ClassificationResult(
                category=UNCATEGORIZED,
                confidence=0.0,
                reason="手動で「保留」にしました",
            )
            destination = None
        else:
            result = ClassificationResult(
                category=new_destination,
                confidence=1.0,
                reason="手動で移動先を修正しました",
            )
            destination = new_destination
        items[index] = replace(item, classification=result, destination_folder=destination)
        typer.echo(
            f"  → {item.file.relative_path.as_posix()} の移動先を「{new_destination}」にしました。"
        )
    return items


def _print_numbered_plan(plan: list[PlanItem]) -> None:
    """修正しやすいように、番号つきで計画を並べる。"""
    for number, item in enumerate(plan, start=1):
        if item.destination_folder is None:
            destination = "保留（移動しません）"
        else:
            destination = f"{item.destination_folder}/"
        typer.echo(f"  {number:>2}. {item.file.relative_path.as_posix()} → {destination}")


def format_size(size_bytes: int) -> str:
    """ファイルサイズを読みやすい単位に直す（例: 1536 → "1.5 KB"）。"""
    size = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size_bytes} B"


def format_plan(folder: Path, recursive: bool, plan: list[PlanItem]) -> str:
    """整理の計画を、画面に表示する文字列に整える。"""
    lines = [
        "=== Smart File Organizer（ドライラン） ===",
        f"対象フォルダ: {folder}",
        f"サブフォルダも検索: {'はい' if recursive else 'いいえ'}",
        f"見つかったファイル: {len(plan)} 件",
        "",
        "※ この画面は整理の「計画」です。ファイルはまだ移動されません。",
        "",
    ]

    if not plan:
        lines.append("ファイルが見つかりませんでした。")
        return "\n".join(lines)

    groups: dict[str, list[PlanItem]] = {}
    for item in plan:
        groups.setdefault(item.classification.category, []).append(item)

    order = {category: index for index, category in enumerate(CATEGORY_ORDER)}
    for category in sorted(groups, key=lambda name: (order.get(name, len(order)), name)):
        items = groups[category]
        lines.append(f"[{category}] {len(items)} 件")
        lines.extend(f"  {_format_item(item)}" for item in items)
        lines.append("")

    lines.append("--- まとめ ---")
    for category, count in summarize_plan(plan).items():
        if category == UNCATEGORIZED:
            destination = "なし（手動で確認してください）"
        else:
            destinations = sorted(
                {
                    item.destination_folder
                    for item in plan
                    if item.classification.category == category and item.destination_folder
                }
            )
            if len(destinations) == 1:
                destination = f"{destinations[0]}/ フォルダ"
            elif destinations:
                destination = f"{category}/ の中の {len(destinations)} 個のフォルダ"
            else:
                destination = f"{category}/ フォルダ"
        lines.append(f"  {category}: {count} 件 → 移動先(予定): {destination}")

    movable = sum(1 for item in plan if item.will_move)
    lines.append(
        f"  合計: {len(plan)} 件（移動予定: {movable} 件 / 保留: {len(plan) - movable} 件）"
    )
    return "\n".join(lines)


def _format_item(item: PlanItem) -> str:
    """1ファイル分の表示行を作る。"""
    info = item.file
    size = format_size(info.size_bytes)
    modified = info.modified_at.strftime("%Y-%m-%d %H:%M")
    if item.will_move:
        destination = f"移動先(予定): {item.destination_folder}/"
    else:
        destination = "移動先(予定): 保留"
    return (
        f"{info.relative_path.as_posix()} "
        f"({size}, {modified}) "
        f"→ {destination} | 確信度 {item.classification.confidence:.2f} "
        f"| {item.classification.reason}"
    )


def plan_to_dict(folder: Path, recursive: bool, plan: list[PlanItem]) -> dict[str, Any]:
    """計画を JSON に変換できる辞書にする。"""
    return {
        "folder": str(folder),
        "recursive": recursive,
        "dry_run": True,
        "total": len(plan),
        "items": [
            {
                "path": item.file.relative_path.as_posix(),
                "name": item.file.name,
                "extension": item.file.extension,
                "size_bytes": item.file.size_bytes,
                "modified_at": item.file.modified_at.isoformat(timespec="seconds"),
                "category": item.classification.category,
                "subcategory": item.classification.subcategory,
                "confidence": item.classification.confidence,
                "reason": item.classification.reason,
                "destination": (
                    f"{item.destination_folder}/" if item.destination_folder is not None else None
                ),
                "will_move": item.will_move,
            }
            for item in plan
        ],
        "summary": summarize_plan(plan),
    }


@app.command()
def organize(
    folder: Annotated[Path, typer.Argument(help="整理したいフォルダのパス")],
    recursive: Annotated[
        bool,
        typer.Option(
            "--recursive/--no-recursive",
            help="サブフォルダの中も探すかどうか（既定は探す）",
        ),
    ] = True,
    yes: Annotated[
        bool,
        typer.Option("--yes", "-y", help="確認の質問を省いて、そのまま移動する"),
    ] = False,
    db: Annotated[
        Path | None,
        typer.Option(
            "--db",
            help=(
                "履歴データベースの保存場所"
                "（省略時はホームフォルダの .smart-file-organizer/history.db）"
            ),
        ),
    ] = None,
    ai: Annotated[
        bool,
        typer.Option(
            "--ai",
            help="文書の中身をローカル AI で読んで、内容の分類（請求書・契約書 など）も行います",
        ),
    ] = False,
    fix: Annotated[
        bool,
        typer.Option("--fix", help="計画を見ながら、移動先を対話的に修正します"),
    ] = False,
) -> None:
    """分類結果にしたがって、確認のあとファイルを移動し、履歴を保存します。"""
    try:
        files = scan_files(folder, recursive=recursive)
    except (FileNotFoundError, NotADirectoryError, PermissionError) as exc:
        typer.echo(f"エラー: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    plan = _build_plan_or_exit(files, ai)
    typer.echo(format_plan(folder, recursive, plan))
    if fix:
        plan = apply_manual_fixes(plan)
        typer.echo("")
        typer.echo(format_plan(folder, recursive, plan))

    movable = [item for item in plan if item.will_move]
    if not movable:
        typer.echo("移動するファイルはありません。ファイルは何も変更していません。")
        return

    if not yes:
        typer.echo("")
        confirmed = typer.confirm(
            f"{len(movable)} 件のファイルを、上の計画のとおり移動します。よろしいですか？"
        )
        if not confirmed:
            typer.echo("移動をキャンセルしました。ファイルは何も変更していません。")
            return

    db_path = db if db is not None else default_db_path()
    results = move_planned_files(plan, folder, db_path)
    typer.echo("")
    typer.echo(format_results(results, db_path, folder))


def format_results(results: list[MoveResult], db_path: Path, folder: Path | None = None) -> str:
    """移動の実行結果を、画面に表示する文字列に整える。"""
    counts = summarize_results(results)
    lines = [
        "=== 整理の実行結果 ===",
        f"移動できたファイル: {counts['moved']} 件",
        f"スキップしたファイル: {counts['skipped']} 件",
        f"失敗したファイル: {counts['failed']} 件",
        "",
    ]
    for result in results:
        label = MOVE_STATUS_LABELS.get(result.status, result.status)
        name = result.source_path.name
        if result.status == "moved" and result.destination_path is not None:
            destination = result.destination_path
            shown = f"{destination.parent.name}/{destination.name}"
            if folder is not None:
                try:
                    shown = destination.relative_to(folder).as_posix()
                except ValueError:
                    shown = f"{destination.parent.name}/{destination.name}"
            lines.append(f"  [{label}] {name} → {shown} — {result.note}")
        else:
            lines.append(f"  [{label}] {name} — {result.note}")
    lines.append("")
    lines.append(f"履歴を保存しました: {db_path}")
    return "\n".join(lines)


@app.command()
def history(
    limit: Annotated[int, typer.Option("--limit", help="表示する件数（新しい順）")] = 20,
    db: Annotated[
        Path | None,
        typer.Option("--db", help="履歴データベースの保存場所（省略時はホームフォルダ）"),
    ] = None,
) -> None:
    """これまでに実行した整理（移動）の履歴を表示します。"""
    db_path = db if db is not None else default_db_path()
    entries = recent_history(db_path, limit=limit)
    if not entries:
        typer.echo(f"まだ履歴はありません（保存場所: {db_path}）。")
        return

    typer.echo(f"=== 整理履歴（新しい順・最大 {limit} 件） ===")
    for entry in entries:
        label = MOVE_STATUS_LABELS.get(entry.status, entry.status)
        destination = entry.destination_path if entry.destination_path else "-"
        typer.echo(f"{entry.moved_at} [{label}] {entry.source_path} → {destination}")
    typer.echo("")
    typer.echo(f"履歴の保存場所: {db_path}")


@app.command()
def gui() -> None:
    """画面（GUI）で操作します。"""
    try:
        from smart_file_organizer.gui.window import run_app
    except ImportError as exc:
        typer.echo(f"エラー: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    raise typer.Exit(code=run_app())
