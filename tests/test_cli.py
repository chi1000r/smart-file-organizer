"""CLI（commands.py）のテスト。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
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


def test_classify_fix_changes_destination(tmp_path: Path) -> None:
    (tmp_path / "memo.xyz").write_text("unknown", encoding="utf-8")

    result = runner.invoke(app, ["classify", str(tmp_path), "--fix"], input="1\n画像\n\n")

    assert result.exit_code == 0
    assert "分類結果の修正" in result.stdout
    assert "の移動先を「画像」にしました" in result.stdout
    assert "→ 移動先(予定): 画像/" in result.stdout


def test_organize_fix_then_confirm_moves_to_fixed_folder(tmp_path: Path) -> None:
    (tmp_path / "memo.xyz").write_text("unknown", encoding="utf-8")
    db_path = tmp_path / "history.db"

    result = runner.invoke(
        app,
        ["organize", str(tmp_path), "--fix", "--db", str(db_path)],
        input="1\n画像\n\ny\n",
    )

    assert result.exit_code == 0
    assert (tmp_path / "画像" / "memo.xyz").exists()


def test_classify_with_ai_uses_content_category(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from smart_file_organizer.ai.content_classifier import (
        ContentClassification,
        ContentClassifier,
    )

    (tmp_path / "invoice.txt").write_text("請求書 合計金額 1000円", encoding="utf-8")

    def fake_classify_text(self: ContentClassifier, text: str) -> ContentClassification:
        return ContentClassification(
            "請求書・領収書", 0.82, "本文が「請求書・領収書」に近い内容です（類似度 0.82）"
        )

    monkeypatch.setattr(ContentClassifier, "classify_text", fake_classify_text)

    result = runner.invoke(app, ["classify", str(tmp_path), "--ai"])

    assert result.exit_code == 0
    assert "文書/請求書・領収書/" in result.stdout
    assert "類似度 0.82" in result.stdout


def test_classify_with_ai_shows_error_when_ai_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from smart_file_organizer.ai.model import AIUnavailableError

    (tmp_path / "invoice.txt").write_text("請求書の文章です", encoding="utf-8")

    def broken_load_model(model_name: str = "") -> None:
        raise AIUnavailableError("ローカル AI の部品が入っていません")

    monkeypatch.setattr("smart_file_organizer.ai.embedding.load_model", broken_load_model)

    result = runner.invoke(app, ["classify", str(tmp_path), "--ai"])

    assert result.exit_code == 1
    assert "ローカル AI の部品が入っていません" in result.stdout or (
        "ローカル AI の部品が入っていません" in (result.stderr or "")
    )
