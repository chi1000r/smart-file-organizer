"""拡張子からファイルのカテゴリを判定する処理（分類器）。

第2段階では「拡張子によるルール分類」だけを行う。
第4段階で、ファイルの中身を読んで意味から分類する AI 分類をここに追加する。
"""

from __future__ import annotations

from dataclasses import dataclass

from smart_file_organizer.core.scanner import FileInfo

UNCATEGORIZED = "未分類"

# 画面に表示するときのカテゴリの並び順。未分類は最後に表示する。
CATEGORY_ORDER: tuple[str, ...] = (
    "文書",
    "画像",
    "動画",
    "音声",
    "圧縮ファイル",
    "プログラム",
    "実行ファイル",
    UNCATEGORIZED,
)

# カテゴリごとの拡張子リスト。新しい拡張子を増やしたいときはここに追記する。
CATEGORY_EXTENSIONS: dict[str, tuple[str, ...]] = {
    "文書": (
        ".txt",
        ".md",
        ".pdf",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".ppt",
        ".pptx",
        ".odt",
        ".ods",
        ".odp",
        ".rtf",
        ".csv",
        ".epub",
    ),
    "画像": (
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".bmp",
        ".webp",
        ".tif",
        ".tiff",
        ".svg",
        ".heic",
        ".psd",
        ".raw",
    ),
    "動画": (".mp4", ".mov", ".avi", ".mkv", ".wmv", ".webm", ".flv", ".m4v", ".mpg", ".mpeg"),
    "音声": (".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma", ".mid", ".midi"),
    "圧縮ファイル": (".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".lzh"),
    "プログラム": (
        ".py",
        ".js",
        ".mjs",
        ".ts",
        ".tsx",
        ".jsx",
        ".java",
        ".c",
        ".h",
        ".cpp",
        ".hpp",
        ".cs",
        ".go",
        ".rs",
        ".rb",
        ".php",
        ".swift",
        ".kt",
        ".html",
        ".css",
        ".scss",
        ".json",
        ".xml",
        ".yaml",
        ".yml",
        ".toml",
        ".ini",
        ".sql",
        ".sh",
        ".ps1",
        ".bat",
        ".cmd",
    ),
    "実行ファイル": (".exe", ".msi", ".dll", ".com", ".apk", ".appimage", ".deb", ".rpm"),
}

# 逆引き用の表（拡張子 → カテゴリ）を起動時に1回だけ作る。
_EXTENSION_TO_CATEGORY: dict[str, str] = {
    extension: category
    for category, extensions in CATEGORY_EXTENSIONS.items()
    for extension in extensions
}


@dataclass(frozen=True)
class ClassificationResult:
    """1つのファイルの分類結果。

    Attributes:
        category: 分類したカテゴリ。判断できないときは「未分類」。
        confidence: 確信度（0.0〜1.0）。ルール分類は 1.0、判断できないものは 0.0。
        reason: そのカテゴリにした理由（画面に表示する日本語の説明）。
    """

    category: str
    confidence: float
    reason: str


def classify_extension(extension: str) -> ClassificationResult:
    """拡張子からカテゴリを判定する。

    拡張子は大文字小文字を区別しない（".PDF" と ".pdf" は同じ扱い）。
    """
    normalized = extension.lower()
    category = _EXTENSION_TO_CATEGORY.get(normalized)
    if category is not None:
        return ClassificationResult(
            category=category,
            confidence=1.0,
            reason=f"拡張子「{normalized}」は「{category}」に該当します",
        )

    if normalized:
        reason = f"拡張子「{normalized}」に対応する分類ルールがありません"
    else:
        reason = "拡張子がないため、ルールでは分類できません"
    return ClassificationResult(category=UNCATEGORIZED, confidence=0.0, reason=reason)


def classify_file(file_info: FileInfo) -> ClassificationResult:
    """ファイル情報1件を分類する。"""
    return classify_extension(file_info.extension)
