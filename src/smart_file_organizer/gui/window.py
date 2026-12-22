"""PySide6 で作る画面（GUI）（第5段階）。

フォルダ選択・分類結果の一覧・整理の実行・設定・履歴を1つの画面にまとめる。

画面から使う処理は、コマンドライン版と同じ関数（build_plan / move_planned_files /
recent_history など）を呼び出している。画面は「入力と表示」だけを担当する。
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (
        QApplication,
        QCheckBox,
        QFileDialog,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QMainWindow,
        QMessageBox,
        QPushButton,
        QTableWidget,
        QTableWidgetItem,
        QTabWidget,
        QVBoxLayout,
        QWidget,
    )
except ImportError as exc:  # PySide6 が入っていない環境
    raise ImportError(
        "画面操作には PySide6 が必要です。"
        '仮想環境を有効にして `pip install -e ".[gui]"` を実行してください。'
    ) from exc

from smart_file_organizer import __version__
from smart_file_organizer.ai.content_classifier import ContentClassifier
from smart_file_organizer.ai.model import MODEL_NAME, AIUnavailableError
from smart_file_organizer.core.organizer import (
    MoveResult,
    PlanItem,
    build_plan,
    move_planned_files,
    summarize_results,
)
from smart_file_organizer.core.scanner import scan_files
from smart_file_organizer.database.db import (
    MOVE_STATUS_LABELS,
    default_db_path,
    recent_history,
)

PLAN_COLUMNS = ("ファイル", "カテゴリ", "移動先（予定）", "確信度", "理由")
HISTORY_COLUMNS = ("日時", "状態", "移動前", "移動後")
COL_DESTINATION = 2
PENDING_TEXT = "保留"


class MainWindow(QMainWindow):
    """アプリのメイン画面。"""

    def __init__(self, *, db_path: Path | None = None) -> None:
        super().__init__()
        self.setWindowTitle("Smart File Organizer")
        self.resize(1000, 660)
        self._plan: list[PlanItem] = []
        self._db_path = Path(db_path) if db_path is not None else default_db_path()
        self._build_ui()
        self.refresh_history()

    # ---------- 画面の組み立て ----------

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # フォルダの選択
        folder_row = QHBoxLayout()
        folder_row.addWidget(QLabel("フォルダ:"))
        self.folder_edit = QLineEdit()
        folder_row.addWidget(self.folder_edit, 1)
        choose_button = QPushButton("フォルダを選ぶ...")
        choose_button.clicked.connect(self.choose_folder)
        folder_row.addWidget(choose_button)
        layout.addLayout(folder_row)

        # オプション
        options_row = QHBoxLayout()
        self.recursive_check = QCheckBox("サブフォルダの中も探す")
        self.recursive_check.setChecked(True)
        options_row.addWidget(self.recursive_check)
        self.ai_check = QCheckBox("ローカルAIで内容分類する（--ai）")
        options_row.addWidget(self.ai_check)
        options_row.addStretch(1)
        layout.addLayout(options_row)

        # 操作ボタンと状態表示
        actions_row = QHBoxLayout()
        classify_button = QPushButton("分類する（ドライラン）")
        classify_button.clicked.connect(self.run_classify)
        actions_row.addWidget(classify_button)
        organize_button = QPushButton("整理を実行する")
        organize_button.clicked.connect(self.on_organize_clicked)
        actions_row.addWidget(organize_button)
        actions_row.addStretch(1)
        layout.addLayout(actions_row)

        self.status_label = QLabel(
            "フォルダを選んで「分類する（ドライラン）」を押してください。ファイルはまだ移動しません。"
        )
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        # タブ（分類結果・履歴・設定）
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_plan_tab(), "分類結果")
        self.tabs.addTab(self._build_history_tab(), "履歴")
        self.tabs.addTab(self._build_settings_tab(), "設定")
        layout.addWidget(self.tabs, 1)

    def _build_plan_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(
            QLabel(
                "「移動先（予定）」のマスは直接書き換えられます。保留にするときは「保留」と入力します。"
            )
        )
        self.plan_table = QTableWidget(0, len(PLAN_COLUMNS))
        self.plan_table.setHorizontalHeaderLabels(list(PLAN_COLUMNS))
        self.plan_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.plan_table.verticalHeader().setVisible(False)
        layout.addWidget(self.plan_table)
        return widget

    def _build_history_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        refresh_button = QPushButton("履歴を読み込み直す")
        refresh_button.clicked.connect(self.refresh_history)
        layout.addWidget(refresh_button)
        self.history_table = QTableWidget(0, len(HISTORY_COLUMNS))
        self.history_table.setHorizontalHeaderLabels(list(HISTORY_COLUMNS))
        self.history_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        self.history_table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.Stretch
        )
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.history_table)
        return widget

    def _build_settings_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel("履歴データベースの保存場所:"))
        self.db_edit = QLineEdit(str(self._db_path))
        layout.addWidget(self.db_edit)
        layout.addWidget(QLabel(f"使用する AI モデル: {MODEL_NAME}（ローカルで動きます）"))
        layout.addWidget(
            QLabel(
                "AI を使うときは、メインの画面の「ローカルAIで内容分類する」にチェックを入れます。"
            )
        )
        layout.addWidget(QLabel(f"バージョン: {__version__}"))
        layout.addStretch(1)
        return widget

    # ---------- フォルダ選択 ----------

    def choose_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "フォルダを選ぶ")
        if chosen:
            self.folder_edit.setText(chosen)

    # ---------- 分類（ドライラン） ----------

    def run_classify(self) -> bool:
        """フォルダを調べて分類し、結果を表に表示する。"""
        folder = self._current_folder()
        if folder is None:
            return False

        try:
            files = scan_files(folder, recursive=self.recursive_check.isChecked())
        except (FileNotFoundError, NotADirectoryError, PermissionError) as exc:
            self._show_error(str(exc))
            return False

        content_classifier = ContentClassifier() if self.ai_check.isChecked() else None
        try:
            plan = build_plan(files, content_classifier=content_classifier)
        except AIUnavailableError as exc:
            self._show_error(str(exc))
            return False

        self._plan = plan
        self._fill_plan_table(plan)
        self.status_label.setText(
            f"{len(plan)} 件を分類しました。内容を確認し、必要なら「移動先（予定）」を直してから"
            "「整理を実行する」を押してください。"
        )
        return True

    def _fill_plan_table(self, plan: list[PlanItem]) -> None:
        self.plan_table.setRowCount(len(plan))
        for row, item in enumerate(plan):
            values = (
                item.file.relative_path.as_posix(),
                item.classification.category,
                item.destination_folder if item.destination_folder else PENDING_TEXT,
                f"{item.classification.confidence:.2f}",
                item.classification.reason,
            )
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if column != COL_DESTINATION:
                    cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.plan_table.setItem(row, column, cell)

    def collect_plan(self) -> list[PlanItem]:
        """表に入力された「移動先（予定）」を読み取って、計画を作り直す。"""
        items: list[PlanItem] = []
        for row, item in enumerate(self._plan):
            cell = self.plan_table.item(row, COL_DESTINATION)
            text = cell.text().strip().rstrip("/") if cell is not None else ""
            destination = None if not text or text == PENDING_TEXT else text
            items.append(replace(item, destination_folder=destination))
        return items

    # ---------- 整理の実行 ----------

    def on_organize_clicked(self) -> None:
        """「整理を実行する」ボタンが押されたときの処理。確認のうえ実行する。"""
        if not self._plan:
            self._show_error("先に「分類する（ドライラン）」を押してください。")
            return

        plan = self.collect_plan()
        movable = [item for item in plan if item.will_move]
        if not movable:
            QMessageBox.information(self, "Smart File Organizer", "移動するファイルはありません。")
            return

        answer = QMessageBox.question(
            self,
            "移動の確認",
            f"{len(movable)} 件のファイルを、表のとおりに移動します。よろしいですか？",
        )
        if answer != QMessageBox.StandardButton.Yes:
            self.status_label.setText("移動をキャンセルしました。ファイルは何も変更していません。")
            return

        self.execute_organize(plan)

    def execute_organize(self, plan: list[PlanItem]) -> list[MoveResult]:
        """計画にしたがって実際に移動し、状態表示と履歴を更新する。"""
        folder = self._current_folder()
        if folder is None:
            return []
        results = move_planned_files(plan, folder, self._current_db_path())
        counts = summarize_results(results)
        summary = (
            f"移動できたファイル: {counts['moved']} 件 / "
            f"スキップ: {counts['skipped']} 件 / 失敗: {counts['failed']} 件"
        )
        self.status_label.setText(summary)
        self.refresh_history()
        return results

    # ---------- 履歴 ----------

    def refresh_history(self) -> None:
        """保存されている履歴を表に読み込む。"""
        entries = recent_history(self._current_db_path(), limit=200)
        self.history_table.setRowCount(len(entries))
        for row, entry in enumerate(entries):
            values = (
                entry.moved_at,
                MOVE_STATUS_LABELS.get(entry.status, entry.status),
                entry.source_path,
                entry.destination_path or "-",
            )
            for column, value in enumerate(values):
                self.history_table.setItem(row, column, QTableWidgetItem(value))

    # ---------- 小さな共通処理 ----------

    def _current_folder(self) -> Path | None:
        text = self.folder_edit.text().strip()
        if not text:
            self._show_error("フォルダが選ばれていません。先にフォルダを選んでください。")
            return None
        folder = Path(text)
        if not folder.is_dir():
            self._show_error(f"フォルダが見つかりません: {folder}")
            return None
        return folder

    def _current_db_path(self) -> Path:
        text = self.db_edit.text().strip() if hasattr(self, "db_edit") else ""
        return Path(text) if text else self._db_path

    def _show_error(self, message: str) -> None:
        QMessageBox.warning(self, "Smart File Organizer", message)


def run_app() -> int:
    """GUI アプリを起動する。"""
    app = QApplication.instance() or QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return int(app.exec())


def main() -> None:
    """GUI を起動する（`smart-file-organizer-gui` コマンドの入口）。"""
    raise SystemExit(run_app())


if __name__ == "__main__":
    main()
