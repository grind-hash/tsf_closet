"""
Achievement Classifier - LLMを使用した変身指示の分類

ユーザーの変身指示テキストを分析し、以下のカテゴリに分類:
- CROSS_DRESS: 異性装（元の性別と異なる服装）
- GENDER_CHANGE: 性別変更/女体化（身体的変化）
- REALITY_ALTER: 現実改変（認識・記憶・歴史の改変）
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime

from .aux_text_routing import aux_text_generation
from .cost_tracker import record_cost
from .llm_service import LLMServiceError, llm_service
from .providers import Provider, resolve_image_provider, resolve_text_provider

logger = logging.getLogger(__name__)


# =============================================================================
# 分類カテゴリ定義
# =============================================================================

VALID_CATEGORIES = {"CROSS_DRESS", "GENDER_CHANGE", "REALITY_ALTER"}

# 分類プロンプト
CLASSIFICATION_SYSTEM_PROMPT = """あなたは優秀な分類者です。キャラクターの元の性別とユーザーのクエリを元に、どのカテゴリに分類されるかを判断してください。

【分類カテゴリ】
- CROSS_DRESS: 異性装（元の性別とは異なる性別の服装を着用）
- GENDER_CHANGE: 性別変更/女体化（身体的な性別の変化）
- REALITY_ALTER: 現実改変（周囲の認識や記憶、歴史の改変）
- NONE: 上記に該当しない

該当するカテゴリをカンマ区切りで返してください。複数該当する場合はすべて返してください。
何も該当しない場合はNONEとだけ返してください。

例:
- 入力「女性用の服に着替える」→ 出力「CROSS_DRESS」
- 入力「女体化する」→ 出力「GENDER_CHANGE」
- 入力「女体化して周囲に女性として認識される」→ 出力「GENDER_CHANGE, REALITY_ALTER」
- 入力「普通の服に着替える」→ 出力「NONE」"""


@dataclass
class ClassificationResult:
    """分類結果"""

    categories: list[str]  # 該当カテゴリのリスト
    raw_response: str  # LLMの生の応答（デバッグ用）
    provider: str  # 使用したプロバイダー
    classified_at: datetime  # 分類実行日時


# =============================================================================
# 分類関数
# =============================================================================


def parse_classification(response: str) -> list[str]:
    """
    LLM応答をパースしてカテゴリリストを抽出

    Args:
        response: LLMからの応答文字列

    Returns:
        有効なカテゴリのリスト（該当なしの場合は空リスト）

    Examples:
        >>> parse_classification("GENDER_CHANGE, REALITY_ALTER")
        ["GENDER_CHANGE", "REALITY_ALTER"]
        >>> parse_classification("NONE")
        []
        >>> parse_classification("gender_change")
        ["GENDER_CHANGE"]
    """
    if not response:
        return []

    # カンマ区切りでパースし、各カテゴリを正規化
    categories = [c.strip().upper() for c in response.split(",")]

    # 有効なカテゴリのみをフィルタリング
    valid_cats = [c for c in categories if c in VALID_CATEGORIES]

    return valid_cats


# 体そのものの性別が変わる指示の語(GENDER_CHANGE)
_GENDER_CHANGE_KEYWORDS: tuple[str, ...] = (
    "女体化",
    "女性化",
    "男体化",
    "男性化",
    "性転換",
    "性別を変",
    "性別が変",
    "性別変更",
    "女の子になる",
    "女の子にな",
    "女の子にする",
    "女の子にし",
    "女性になる",
    "女性にな",
    "女性にする",
    "女性にし",
    "女になる",
    "女にな",
    "女にする",
    "女にし",
    "男の子にな",
    "男の子にし",
    "男性にな",
    "男性にし",
    "男にな",
    "男にし",
    "女の体",
    "女の身体",
    "女性の体",
    "女性の身体",
    "男の体",
    "男の身体",
    "男性の体",
    "男性の身体",
    "胸が膨ら",
    "胸を膨ら",
    "おっぱいが",
    "ts化",
    "tsf",
    "gender swap",
    "genderswap",
    "gender bend",
    "genderbend",
    "feminiz",
    "masculiniz",
    "turn into a girl",
    "turn into a woman",
    "turn into a boy",
    "turn into a man",
    "becomes a girl",
    "becomes a woman",
    "becomes a boy",
    "becomes a man",
)
# 周囲の認識・記憶・常識・歴史が書き換わる指示の語(REALITY_ALTER)
_REALITY_ALTER_KEYWORDS: tuple[str, ...] = (
    "現実改変",
    "現実を改変",
    "現実が改変",
    "認識",
    "記憶",
    "常識",
    "歴史",
    "世界が",
    "世界を",
    "世界中",
    "世界線",
    "周囲",
    "周りの人",
    "みんなが",
    "みんなも",
    "皆が",
    "誰もが",
    "誰も疑",
    "当たり前",
    "当然のこと",
    "最初から",
    "元から",
    "もともと",
    "生まれつき",
    "ことになっている",
    "ことになった",
    "として扱",
    "として認識",
    "戸籍",
    "reality",
    "everyone believes",
    "everyone thinks",
    "everyone remembers",
    "always been",
    "memory",
    "memories",
    "common sense",
)
# 異性装の判定の前に除く語。服ではなく体の変化や人そのものを指す語で、性別適合の
# 規則は服の語として数えてしまう(「女の子の服」は服の語なので残す)
_NOT_CLOTHING_PATTERN = re.compile(r"女体化|女性化|女の子(?!の服)|(?<!魔法)少女|男の子")


def classify_for_achievement_by_rule(query: str, gender: str = "man") -> list[str]:
    """変身指示を、LLM を呼ばずに語の一致で実績カテゴリへ分ける。

    実績の分類が制限つきで NovelAI の文章 API へ向かう構成で使う。異性装は性別適合の
    規則(元の性別と合わない服の語)で、性別変更と現実改変は語の一覧で判定する。
    語に出ない言い回しは拾えないので、LLM の分類より数えもれが出る。
    """
    from .gender_congruence import evaluate_gender_congruence_rule

    text = (query or "").casefold()
    if not text.strip():
        return []
    categories: list[str] = []
    clothing_text = _NOT_CLOTHING_PATTERN.sub(" ", text)
    if (
        evaluate_gender_congruence_rule(
            instruction=clothing_text, original_gender=gender
        ).fit
        == "incongruent"
    ):
        categories.append("CROSS_DRESS")
    if any(keyword in text for keyword in _GENDER_CHANGE_KEYWORDS):
        categories.append("GENDER_CHANGE")
    if any(keyword in text for keyword in _REALITY_ALTER_KEYWORDS):
        categories.append("REALITY_ALTER")
    return categories


@aux_text_generation
async def classify_for_achievement(
    query: str,
    gender: str = "man",
    provider: str | None = None,
) -> ClassificationResult:
    """
    変身指示テキストを実績カテゴリに分類

    Args:
        query: ユーザーの変身指示テキスト
        gender: キャラクターの元の性別 ("man" or "woman")
        provider: LLMプロバイダー（省略時は設定値）

    Returns:
        ClassificationResult - 分類結果

    Raises:
        LLMServiceError: LLM呼び出しに失敗した場合
    """
    # ユーザープロンプトを構築
    user_prompt = f"キャラクターの元の性別: {gender}\nユーザーの変身指示: {query}"

    logger.debug(f"Classification request: gender={gender}, query={query}")

    try:
        # プロバイダー選択ロジック
        # NovelAIモード時はNovelAIのテキストモデルを使用
        effective_provider = provider
        if effective_provider is None:
            if resolve_image_provider() == Provider.NOVELAI:
                effective_provider = Provider.NOVELAI
            else:
                effective_provider = resolve_text_provider()

        # LLMによる分類を実行
        result = await llm_service.generate_feeling(
            system_prompt=CLASSIFICATION_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            provider_override=effective_provider,
        )
        record_cost(getattr(result, "cost_usd", None))

        # 応答をパース
        categories = parse_classification(result.content)

        logger.info(
            f"Classification result: categories={categories}, "
            f"raw={result.content.strip()}, provider={result.provider}"
        )

        return ClassificationResult(
            categories=categories,
            raw_response=result.content.strip(),
            provider=result.provider,
            classified_at=datetime.now(),
        )

    except LLMServiceError as e:
        logger.error(f"Classification LLM error: {e}")
        raise
    except Exception as e:
        logger.error(f"Classification unexpected error: {e}")
        raise LLMServiceError(f"Classification failed: {e}") from e
