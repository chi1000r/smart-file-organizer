"""CLI（commands.py）のテスト。"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from smart_file_organizer.cli.commands import app, format_size

runner = CliRunner()


def test_classify_shows_plan_without_moving_files(sample_folder: Path) -> None:
    before = sorted(p.relative_to(sample_folder).as_posix() for p in sample_folder.rglob("*"))

    result = runner.invoke(app, ["classify", str(sample_folder)])

    assert result.exit_code == 0
    assert "ドライラン" in result.stdout
    assert "ファイルはまだ移動されません" in result.stdout
    assert "[文書] 1 件" in result.stdout
    assert "[画像] 1 件" in result.stdout
    assert "[未分類] 2 件" in result.stdout
    assert "report.pdf" in result.stdout
    assert "移動先(予定): 文書/" in result.stdout
    assert "移動先(予定): 保留" in result.stdout
    assert "合計: 6 件（移動予定: 4 件 / 保留: 2 件）" in result.stdout

    after = sorted(p.relative_to(sample_folder).as_posix() for p in sample_folder.rglob("*"))
    assert before == after
    assert not (sample_folder / "文書").exists()


def test_classify_no_recursive(sample_folder: Path) -> None:
    result = runner.invoke(app, ["classify", str(sample_folder), "--no-recursive"])

    assert result.exit_code == 0
    assert "見つかったファイル: 5 件" in result.stdout
    assert "script.py" not in result.stdout


def test_classify_json_output(sample_folder: Path) -> None:
    result = runner.invoke(app, ["classify", str(sample_folder), "--json"])

    assert result.exit_code == 0
    data = json.loads(result.stdout)
    assert data["dry_run"] is True
    assert data["total"] == 6
    items = {item["name"]: item for item in data["items"]}
    assert items["report.pdf"]["category"] == "文書"
    assert items["report.pdf"]["destination"] == "文書/"
    assert items["notes.xyz"]["destination"] is None
    assert items["notes.xyz"]["will_move"] is False
    assert data["summary"]["未分類"] == 2


def test_classify_missing_folder_shows_error(tmp_path: Path) -> None:
    result = runner.invoke(app, ["classify", str(tmp_path / "no_such_folder")])

    assert result.exit_code == 1
    assert "エラー" in result.stdout or "エラー" in (result.stderr or "")


def test_classify_empty_folder(tmp_path: Path) -> None:
    result = runner.invoke(app, ["classify", str(tmp_path)])

    assert result.exit_code == 0
    assert "ファイルが見つかりませんでした" in result.stdout


def test_version_option() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "smart-file-organizer" in result.stdout


def test_format_size() -> None:
    assert format_size(0) == "0 B"
    assert format_size(1023) == "1023 B"
    assert format_size(1024) == "1.0 KB"
    assert format_size(1024 * 1024) == "1.0 MB"


def test_organize_cancelled_leaves_files_untouched(sample_folder: Path, tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    before = sorted(p.relative_to(sample_folder).as_posix() for p in sample_folder.rglob("*"))

    result = runner.invoke(app, ["organize", str(sample_folder), "--db", str(db_path)], input="n\n")

    assert result.exit_code == 0
    assert "キャンセル" in result.stdout
    after = sorted(p.relative_to(sample_folder).as_posix() for p in sample_folder.rglob("*"))
    assert before == after
    assert not db_path.exists()


def test_organize_confirmed_moves_files_and_saves_history(
    sample_folder: Path, tmp_path: Path
) -> None:
    db_path = tmp_path / "history.db"

    result = runner.invoke(app, ["organize", str(sample_folder), "--db", str(db_path)], input="y\n")

    assert result.exit_code == 0
    assert "整理の実行結果" in result.stdout
    assert "移動できたファイル: 4 件" in result.stdout
    assert (sample_folder / "文書" / "report.pdf").exists()
    assert (sample_folder / "画像" / "photo.JPG").exists()
    assert (sample_folder / "音声" / "song.mp3").exists()
    assert (sample_folder / "プログラム" / "script.py").exists()
    assert (sample_folder / "notes.xyz").exists()
    assert (sample_folder / "README").exists()
    assert db_path.exists()

    history_result = runner.invoke(app, ["history", "--db", str(db_path)])
    assert history_result.exit_code == 0
    assert "整理履歴" in history_result.stdout
    assert "report.pdf" in history_result.stdout


def test_organize_with_yes_option_does_not_ask(sample_folder: Path, tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"

    result = runner.invoke(app, ["organize", str(sample_folder), "--yes", "--db", str(db_path)])

    assert result.exit_code == 0
    assert "移動できたファイル: 4 件" in result.stdout
    assert (sample_folder / "文書" / "report.pdf").exists()


def test_history_without_entries(tmp_path: Path) -> None:
    result = runner.invoke(app, ["history", "--db", str(tmp_path / "no.db")])

    assert result.exit_code == 0
    assert "まだ履歴はありません" in result.stdout
