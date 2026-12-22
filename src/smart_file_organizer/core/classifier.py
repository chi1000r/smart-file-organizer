"""ファイルのカテゴリを判定する処理（分類器）。

- 拡張子によるルール分類（第2段階）
- 文書の中身をローカルAIで読んで、内容の分類（請求書・契約書など）に分ける分類（第4段階）

AI の分類に自信がないときは無理に決めず「保留」にする。
"""

from __future__ import annotations

from dataclasses import dataclass

from smart_file_organizer.ai.content_classifier import ContentClassifier
from smart_file_organizer.core.file_analyzer import extract_text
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
        subcategory: AI が内容から判断した分類（例: "請求書・領収書"）。ないときは None。
    """

    category: str
    confidence: float
    reason: str
    subcategory: str | None = None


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


def classify_file(
    file_info: FileInfo,
    *,
    content_classifier: ContentClassifier | None = None,
) -> ClassificationResult:
    """ファイル情報1件を分類する。

    content_classifier を渡すと、文書（拡張子が文書に該当するファイル）は
    本文をローカルAIで読んで、内容の分類（subcategory）まで判定する。
    本文を取り出せないときは、拡張子による分類のままにする。
    """
    base = classify_extension(file_info.extension)
    if content_classifier is None or base.category != "文書":
        return base

    text = extract_text(file_info.path)
    if not text:
        return ClassificationResult(
            category=base.category,
            confidence=base.confidence,
            reason=f"{base.reason}（本文を取り出せなかったため拡張子で分類しました）",
        )

    content = content_classifier.classify_text(text)
    if content.category is None:
        return ClassificationResult(
            category=UNCATEGORIZED,
            confidence=content.similarity,
            reason=content.reason,
        )
    return ClassificationResult(
        category="文書",
        confidence=content.similarity,
        reason=content.reason,
        subcategory=content.category,
    )
