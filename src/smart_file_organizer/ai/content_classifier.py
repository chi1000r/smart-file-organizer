"""文書の本文から、内容の分類（請求書・契約書など）を判定する処理（第4段階）。

本文と、各分類の「見本の文」をベクトルにして、意味がどれくらい近いかを比べる。
一番近い分類でも基準の値より近くなければ、無理に決めず「判定できない」とする。
"""

from __future__ import annotations

from dataclasses import dataclass

from smart_file_organizer.ai.embedding import cosine_similarity, embed_texts

# 文書をさらに分ける「内容の分類」と、その見本の文。
# 見本の文は、AI が似ているかどうかを比べるための手がかりになる。
CONTENT_CATEGORY_EXAMPLES: dict[str, tuple[str, ...]] = {
    "契約書": (
        "業務委託契約書 第1条 契約期間 甲と乙は以下の条項について合意する 秘密保持",
        "利用規約 覚書 契約条件 当事者 条項 に基づき 乙は甲に対して",
    ),
    "請求書・領収書": (
        "請求書 御中 ご請求金額 合計金額 税込 お支払期限 お振込先 ご請求申し上げます",
        "領収書 合計 5,000円 上記正に領収いたしました 見積書 御見積金額 納品書",
    ),
    "報告書・レポート": ("報告書 調査結果 分析 考察 結論 データ 研究論文 レポート 報告いたします",),
    "マニュアル・説明書": (
        "取扱説明書 初期設定の手順 電源ボタンを押します 画面の指示に従い 設定メニューから選びます",
        "使い方 手順書 操作手順 設定方法 マニュアル ご確認ください",
    ),
    "議事録・メモ": (
        "定例会議 議事録 出席者 決定事項 次回日程 アクションアイテム 打ち合わせ",
        "メモ 覚え書き 思ったこと 考えたこと 連絡事項",
    ),
    "案内・通知": (
        "忘年会のお知らせ 日時 場所 会費 出欠のご連絡はまでに ご参加をお待ちしています",
        "イベントのご案内 招待状 社内通知 お知らせ 開催",
    ),
    "履歴書・経歴書": (
        "履歴書 氏名 生年月日 学歴 職歴 資格 自己PR 志望動機",
        "職務経歴書 プロフィール 入社 配属 退職",
    ),
}

# これより類似度が低いときは「判定できない（保留）」とする。
DEFAULT_AI_THRESHOLD = 0.5

# 本文が長いときは先頭のこの文字数だけを使う（計算を速く保つため）。
MAX_ANALYZE_CHARS = 2000


@dataclass(frozen=True)
class ContentClassification:
    """本文の内容から判定した結果。

    Attributes:
        category: 決められた内容の分類。自信がなければ None。
        similarity: 一番近かった分類との類似度（0.0〜1.0）。
        reason: 判定の理由を日本語で表したもの。
    """

    category: str | None
    similarity: float
    reason: str


class ContentClassifier:
    """文書の本文を、意味の近さで内容の分類に振り分けるクラス。"""

    def __init__(
        self,
        *,
        threshold: float = DEFAULT_AI_THRESHOLD,
        category_examples: dict[str, tuple[str, ...]] | None = None,
    ) -> None:
        self.threshold = threshold
        self.category_examples = dict(category_examples or CONTENT_CATEGORY_EXAMPLES)
        self._category_vectors: list[tuple[str, list[float]]] | None = None

    def _load_category_vectors(self) -> list[tuple[str, list[float]]]:
        """分類の見本の文をベクトルにする（初回の1回だけ計算する）。"""
        if self._category_vectors is None:
            pairs = [
                (name, example)
                for name, examples in self.category_examples.items()
                for example in examples
            ]
            vectors = embed_texts([example for _, example in pairs])
            self._category_vectors = [
                (name, vector) for (name, _), vector in zip(pairs, vectors, strict=True)
            ]
        return self._category_vectors

    def classify_text(self, text: str) -> ContentClassification:
        """本文に一番近い内容の分類を返す。

        一番近い分類でも類似度が threshold 未満なら、category は None にする。
        """
        stripped = text.strip()
        if not stripped:
            return ContentClassification(None, 0.0, "本文が空のため判定できませんでした")

        vectors = self._load_category_vectors()
        document_vector = embed_texts([stripped[:MAX_ANALYZE_CHARS]])[0]
        # 分類ごとに、見本の文のうち一番近いものとの類似度を採用する。
        best_by_category: dict[str, float] = {}
        for name, vector in vectors:
            similarity = cosine_similarity(document_vector, vector)
            if name not in best_by_category or similarity > best_by_category[name]:
                best_by_category[name] = similarity
        best_category, best_similarity = max(best_by_category.items(), key=lambda pair: pair[1])

        if best_similarity >= self.threshold:
            return ContentClassification(
                best_category,
                best_similarity,
                f"本文が「{best_category}」に近い内容です（類似度 {best_similarity:.2f}）",
            )
        return ContentClassification(
            None,
            best_similarity,
            "本文の内容は、どの分類にも十分近くありませんでした"
            f"（一番近いのは「{best_category}」 類似度 {best_similarity:.2f}）",
        )
