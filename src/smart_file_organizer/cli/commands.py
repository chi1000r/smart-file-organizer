"""コマンドライン（Typer）のコマンドと画面表示の定義。

- classify: 分類だけを表示するドライラン
- organize: 確認のあと、実際にファイルを移動して履歴を残す
- history: これまでの移動の履歴を表示する
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

import typer

from smart_file_organizer import __version__
from smart_file_organizer.core.classifier import CATEGORY_ORDER, UNCATEGORIZED
from smart_file_organizer.core.organizer import (
    MoveResult,
    PlanItem,
    build_plan,
    move_planned_files,
    summarize_plan,
    summarize_results,
)
from smart_file_organizer.core.scanner import scan_files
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
) -> None:
    """フォルダ内のファイルを拡張子で分類し、結果を表示します（ファイルは移動しません）。"""
    try:
        files = scan_files(folder, recursive=recursive)
    except (FileNotFoundError, NotADirectoryError, PermissionError) as exc:
        typer.echo(f"エラー: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    plan = build_plan(files)
    if json_output:
        typer.echo(json.dumps(plan_to_dict(folder, recursive, plan), ensure_ascii=False, indent=2))
        return

    typer.echo(format_plan(folder, recursive, plan))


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
        destination = (
            "なし（手動で確認してください）"
            if category == UNCATEGORIZED
            else f"{category}/ フォルダ"
        )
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
) -> None:
    """分類結果にしたがって、確認のあとファイルを移動し、履歴を保存します。"""
    try:
        files = scan_files(folder, recursive=recursive)
    except (FileNotFoundError, NotADirectoryError, PermissionError) as exc:
        typer.echo(f"エラー: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    plan = build_plan(files)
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
    typer.echo(format_results(results, db_path))


def format_results(results: list[MoveResult], db_path: Path) -> str:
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
            lines.append(
                f"  [{label}] {name} → {destination.parent.name}/{destination.name} — {result.note}"
            )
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
