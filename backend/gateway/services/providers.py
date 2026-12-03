"""生成プロバイダー（selfhost / openrouter / novelai）の判定を一元化する。

IMAGE_PROVIDER / FEELING_PROVIDER / IMAGE_DESCRIPTION_PROVIDER は文字列設定で、
大文字小文字の揺れや未知の値がありうる。判定は必ずここを通し、各所で
``settings.*_provider`` を直接比較しない。値は ``StrEnum`` なので、既存の
``== "novelai"`` のような文字列比較や f-string への埋め込みもそのまま使える。
"""

from __future__ import annotations

import logging
import os
from enum import StrEnum

from ..settings.config import settings
from .aux_text_routing import aux_text_provider_setting, in_aux_text_scope
from .novelai_generation_guard import novelai_auto_generation_enabled

logger = logging.getLogger(__name__)


class Provider(StrEnum):
    SELFHOST = "selfhost"
    OPENROUTER = "openrouter"
    NOVELAI = "novelai"


KNOWN_PROVIDERS: tuple[str, ...] = tuple(provider.value for provider in Provider)


def normalize_provider(
    value: object,
    *,
    default: Provider = Provider.SELFHOST,
    warn: bool = False,
) -> Provider:
    """設定値や上書き値を Provider に正規化する。未知の値は default に落とす。"""
    text = str(value or "").strip().lower()
    try:
        return Provider(text)
    except ValueError:
        if warn and text:
            logger.warning(
                "Unknown provider '%s', falling back to '%s'", value, default.value
            )
        return default


def resolve_image_provider(override: object = None) -> Provider:
    """画像生成のプロバイダー。override が無ければ IMAGE_PROVIDER に従う。"""
    return normalize_provider(override or settings.image_provider)


def image_generation_needs_click(override: object = None) -> bool:
    """画像を 1 クリック 1 枚で描くか(NovelAI のとき)。

    NovelAI は生成ごとに人の操作を求めるため、自動生成・まとめて生成・LLM の判断による
    生成をせず、「描く」ボタンを押したときだけ 1 枚描く(novelai_generation_guard 参照)。
    設定画面で「NovelAI でも以前の動きを使う」を ON にしているときは False。
    """
    return (
        resolve_image_provider(override) == Provider.NOVELAI
        and not novelai_auto_generation_enabled()
    )


def resolve_text_provider(override: object = None) -> Provider:
    """テキスト生成（心境・Adventure・補助判定）のプロバイダー。FEELING_PROVIDER に従う。"""
    return normalize_provider(override or settings.feeling_provider)


# 配布用の設定ファイルの雛形に入っている、未記入を表す値
_OPENROUTER_KEY_PLACEHOLDER = "your_api_key_here"


def openrouter_text_configured() -> bool:
    """OpenRouter の API キーが設定されているか(雛形のままの値は除く)。"""
    key = str(settings.openrouter_api_key or "").strip()
    return bool(key) and key != _OPENROUTER_KEY_PLACEHOLDER


def selfhost_text_configured() -> bool:
    """自分のサーバー(LiteLLM)を文章生成に使える構成か。

    LITELLM_BASE_URL には既定値があるため、値の有無ではなく、環境変数で明示
    されているか、文章生成のプロバイダーに selfhost を選んでいるかで判定する。
    """
    return (
        bool(os.getenv("LITELLM_BASE_URL", "").strip())
        or resolve_text_provider() is Provider.SELFHOST
    )


def aux_text_provider_options() -> list[str]:
    """補助の文章生成の送り先として選べるプロバイダー(設定済みのものだけ)。"""
    options: list[str] = []
    if openrouter_text_configured():
        options.append(Provider.OPENROUTER.value)
    if selfhost_text_configured():
        options.append(Provider.SELFHOST.value)
    return options


def novelai_text_in_use() -> bool:
    """いまの構成で NovelAI へ文章生成を送ることがあるか。

    文章生成のプロバイダーが NovelAI のときに加え、画像が NovelAI のときも
    画像用のタグへの変換を NovelAI の文章 API で行う。
    """
    return (
        resolve_text_provider() is Provider.NOVELAI
        or resolve_image_provider() is Provider.NOVELAI
    )


def route_text_provider(provider: Provider, *, aux: bool = False) -> Provider:
    """文章生成の送り先を決める。

    補助の生成(aux=True か aux_text_scope の中)が NovelAI へ向かうときだけ、
    設定画面「補助の文章生成」で選んだ送り先を返す。選んでいない、または
    選んだ送り先の設定が無くなっているときは provider のまま(勝手に別の
    プロバイダーへは回さない)。
    """
    if provider is not Provider.NOVELAI or not (aux or in_aux_text_scope()):
        return provider
    chosen = aux_text_provider_setting()
    if chosen and chosen in aux_text_provider_options():
        return Provider(chosen)
    return provider


# 補助の生成を別のプロバイダーへ移せば、1 回の操作で NovelAI へ送る文章が本文の
# 1 回だけになるモード(画面の振り分けで使うキー)
NOVELAI_TEXT_MODES_AUX_FIXABLE: tuple[str, ...] = (
    "game",
    "adventure",
    "characterChat",
    "memory",
)
# 1 回の操作で本文を何回も作る、または操作なしで本文を作るモード。補助を移しても
# NovelAI へ何回も送るため、「以前の動き」を ON にしたときだけ使える
NOVELAI_TEXT_MODES_MULTI_MAIN: tuple[str, ...] = ("salon", "hakoniwa")


def novelai_text_blocked_modes() -> list[str]:
    """いまの設定では止めるモード。

    NovelAI の API 方針(生成 1 回ごとに人の操作)に合わせ、1 回の操作で NovelAI の
    文章生成を 2 回以上送るモードを止める。「NovelAI でも以前の動きを使う」が ON の
    ときと、NovelAI で文章を生成していない構成では何も止めない。
    """
    if novelai_auto_generation_enabled() or not novelai_text_in_use():
        return []
    aux_moved = route_text_provider(Provider.NOVELAI, aux=True) is not Provider.NOVELAI
    main_on_novelai = resolve_text_provider() is Provider.NOVELAI
    blocked: list[str] = []
    if not aux_moved:
        blocked.extend(NOVELAI_TEXT_MODES_AUX_FIXABLE)
    if not aux_moved or main_on_novelai:
        blocked.extend(NOVELAI_TEXT_MODES_MULTI_MAIN)
    return blocked


def resolve_image_description_provider(override: object = None) -> Provider:
    """画像説明（Vision）のプロバイダー。IMAGE_DESCRIPTION_PROVIDER に従う。"""
    return normalize_provider(override or settings.image_description_provider)


class DecisionTransport(StrEnum):
    """構造化判定 (TypeSafe AI Jev) の通り道。

    生成プロバイダー (Provider) とは独立した軸。Jev はテキストを生成せず
    chat/completions でも呼べないため、Provider には含めない。
    """

    OFF = "off"
    OPENROUTER = "openrouter"
    TYPESAFE = "typesafe"


# 判定結果を実際の挙動へ反映してよい対象の識別子
JEV_TARGETS: tuple[str, ...] = (
    "congruence",
    "chat_lookup",
    "search_policy",
    "tags",
)


def resolve_decision_transport(override: object = None) -> DecisionTransport:
    """Jev の呼び出し経路。JEV_PROVIDER に従い、未知の値は off に落とす。"""
    text = str(override or settings.jev_provider or "").strip().lower()
    try:
        return DecisionTransport(text)
    except ValueError:
        if text:
            logger.warning("Unknown JEV_PROVIDER '%s', treating as off", text)
        return DecisionTransport.OFF


def jev_judge_enabled() -> bool:
    """Jev を呼んでよいか。

    API キーがあることは利用の根拠にしない。JEV_PROVIDER が明示的に設定され、
    かつ選んだ経路のキーが揃っているときだけ True を返す。
    """
    transport = resolve_decision_transport()
    if transport is DecisionTransport.OPENROUTER:
        return bool(settings.openrouter_api_key)
    if transport is DecisionTransport.TYPESAFE:
        return bool(settings.typesafe_api_key)
    return False


def jev_live(target: str) -> bool:
    """この判定対象で Jev の答えを実際の挙動へ反映してよいか。

    JEV_LIVE_TARGETS が空なら全てシャドー(ログのみ)。``all`` で全対象を反映する。
    """
    raw = str(settings.jev_live_targets or "").strip().lower()
    if not raw:
        return False
    if raw == "all":
        return True
    wanted = {item.strip() for item in raw.split(",") if item.strip()}
    return target in wanted


def cost_tracking_enabled() -> bool:
    """料金表示を出すべき構成か。従量課金の外部 API を 1 つでも使うなら True。"""
    return (
        resolve_image_provider() is Provider.OPENROUTER
        or resolve_image_description_provider() is Provider.OPENROUTER
        or resolve_text_provider() is Provider.OPENROUTER
        or route_text_provider(Provider.NOVELAI, aux=True) is Provider.OPENROUTER
        or jev_judge_enabled()
    )
