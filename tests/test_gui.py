"""GUI（gui/window.py）のテスト。

PySide6 が入っていない環境では自動的に飛ばされる。
画面を開かずに確かめるため、QT_QPA_PLATFORM=offscreen を使う。
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from smart_file_organizer.gui.window import COL_DESTINATION, MainWindow  # noqa: E402


@pytest.fixture(scope="module")
def qapp() -> Iterator[QtWidgets.QApplication]:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    yield app


@pytest.fixture()
def work_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "work"
    folder.mkdir()
    (folder / "report.pdf").write_text("dummy", encoding="utf-8")
    (folder / "photo.jpg").write_bytes(b"\xff\xd8\xff")
    (folder / "memo.xyz").write_text("unknown", encoding="utf-8")
    return folder


def test_classify_shows_plan_in_table(qapp: None, work_folder: Path, tmp_path: Path) -> None:
    window = MainWindow(db_path=tmp_path / "history.db")
    window.folder_edit.setText(str(work_folder))

    assert window.run_classify() is True

    assert window.plan_table.rowCount() == 3
    paths = [window.plan_table.item(row, 0).text() for row in range(3)]
    assert "report.pdf" in paths
    assert "memo.xyz" in paths
    # 分類はまだファイルを動かさない
    assert not (work_folder / "文書").exists()


def test_edit_destination_then_execute_moves_and_records_history(
    qapp: None, work_folder: Path, tmp_path: Path
) -> None:
    db_path = tmp_path / "history.db"
    window = MainWindow(db_path=db_path)
    window.folder_edit.setText(str(work_folder))
    window.run_classify()

    # memo.xyz（保留）を「画像」に直す
    for row in range(window.plan_table.rowCount()):
        if window.plan_table.item(row, 0).text() == "memo.xyz":
            window.plan_table.item(row, COL_DESTINATION).setText("画像")

    plan = window.collect_plan()
    results = window.execute_organize(plan)

    assert len(results) == 3
    assert (work_folder / "画像" / "memo.xyz").exists()
    assert (work_folder / "文書" / "report.pdf").exists()
    assert window.history_table.rowCount() == 3
    assert db_path.exists()


def test_organize_click_cancelled_leaves_files(
    qapp: None, work_folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        QtWidgets.QMessageBox,
        "question",
        lambda *args, **kwargs: QtWidgets.QMessageBox.StandardButton.No,
    )
    window = MainWindow(db_path=tmp_path / "history.db")
    window.folder_edit.setText(str(work_folder))
    window.run_classify()

    window.on_organize_clicked()

    assert "キャンセル" in window.status_label.text()
    assert not (work_folder / "文書").exists()


def test_organize_click_confirmed_moves_files(
    qapp: None, work_folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        QtWidgets.QMessageBox,
        "question",
        lambda *args, **kwargs: QtWidgets.QMessageBox.StandardButton.Yes,
    )
    monkeypatch.setattr(QtWidgets.QMessageBox, "information", lambda *args, **kwargs: None)
    window = MainWindow(db_path=tmp_path / "history.db")
    window.folder_edit.setText(str(work_folder))
    window.run_classify()

    window.on_organize_clicked()

    assert "移動できたファイル: 2 件" in window.status_label.text()
    assert (work_folder / "文書" / "report.pdf").exists()
    assert (work_folder / "memo.xyz").exists()


def test_missing_folder_shows_error(
    qapp: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    messages: list[str] = []
    monkeypatch.setattr(
        QtWidgets.QMessageBox, "warning", lambda *args, **kwargs: messages.append(args[2])
    )
    window = MainWindow(db_path=tmp_path / "history.db")
    window.folder_edit.setText(str(tmp_path / "no_such_folder"))

    assert window.run_classify() is False
    assert messages
