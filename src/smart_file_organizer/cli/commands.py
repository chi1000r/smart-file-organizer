"""コマンドライン（Typer）のコマンドと画面表示の定義。

今の段階では「ドライラン」だけを提供する。ファイルの移動は行わない。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

import typer

from smart_file_organizer import __version__
from smart_file_organizer.core.classifier import CATEGORY_ORDER, UNCATEGORIZED
from smart_file_organizer.core.organizer import PlanItem, build_plan, summarize_plan
from smart_file_organizer.core.scanner import scan_files

app = typer.Typer(
    help="フォルダ内のファイルを分類し、整理の計画を表示します（ドライラン）。",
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
