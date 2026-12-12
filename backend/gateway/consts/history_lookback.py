"""History lookback count boundaries for spec 004.

Used by SettingsModel and prompt-building services to determine how many
recent history entries are referenced in LLM prompts.
"""

from __future__ import annotations

HISTORY_LOOKBACK_DEFAULT: int = 15
HISTORY_LOOKBACK_MIN: int = 5
HISTORY_LOOKBACK_MAX: int = 40

# 履歴の欄ごとの文字数の上限。超えた分は古い方から落とす(直近の 1 行は切って残す)。
# 指示 1 件は最大 4000 字まで書けるため、件数だけでは文脈からあふれうる
HISTORY_LOOKBACK_TIMELINE_MAX_CHARS: int = 6000
HISTORY_LOOKBACK_CONVERSATION_MAX_CHARS: int = 10000

# 履歴に残るが、プレイヤーの指示ではない行(件数に数えない)
HISTORY_PLACEHOLDER_INSTRUCTIONS: frozenset[str] = frozenset(
    {"初期状態", "(初期状態)", "🎨 画質改善", "画質改善"}
)

__all__ = [
    "HISTORY_LOOKBACK_DEFAULT",
    "HISTORY_LOOKBACK_MIN",
    "HISTORY_LOOKBACK_MAX",
    "HISTORY_LOOKBACK_TIMELINE_MAX_CHARS",
    "HISTORY_LOOKBACK_CONVERSATION_MAX_CHARS",
    "HISTORY_PLACEHOLDER_INSTRUCTIONS",
]
