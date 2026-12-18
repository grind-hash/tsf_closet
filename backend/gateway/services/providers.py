"""生成プロバイダー（selfhost / openrouter / novelai / nanogpt）の判定を一元化する。

IMAGE_PROVIDER / FEELING_PROVIDER / IMAGE_DESCRIPTION_PROVIDER は文字列設定で、
大文字小文字の揺れや未知の値がありうる。判定は必ずここを通し、各所で
``settings.*_provider`` を直接比較しない。値は ``StrEnum`` なので、既存の
``== "novelai"`` のような文字列比較や f-string への埋め込みもそのまま使える。
"""

from __future__ import annotations

import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from enum import StrEnum

from ..settings.config import settings
from .aux_text_routing import aux_text_provider_setting, in_aux_text_scope
from .lmstudio_config import lmstudio_text_configured
from .nanogpt_config import (
    nanogpt_configured,
    nanogpt_image_model_edits,
    nanogpt_text_model,
)
from .novelai_generation_guard import novelai_auto_generation_enabled

logger = logging.getLogger(__name__)


class Provider(StrEnum):
    SELFHOST = "selfhost"
    OPENROUTER = "openrouter"
    NOVELAI = "novelai"
    NANOGPT = "nanogpt"
    # 補助の文章生成の送り先としてだけ使う(route_text_provider が返す)。
    # 環境変数の IMAGE_PROVIDER / FEELING_PROVIDER などには指定できない
    LMSTUDIO = "lmstudio"


# 環境変数や上書き値で指定できるプロバイダー
_MAIN_PROVIDERS: tuple[Provider, ...] = (
    Provider.SELFHOST,
    Provider.OPENROUTER,
    Provider.NOVELAI,
    Provider.NANOGPT,
)
KNOWN_PROVIDERS: tuple[str, ...] = tuple(provider.value for provider in _MAIN_PROVIDERS)


def normalize_provider(
    value: object,
    *,
    default: Provider = Provider.SELFHOST,
    warn: bool = False,
) -> Provider:
    """設定値や上書き値を Provider に正規化する。未知の値は default に落とす。"""
    text = str(value or "").strip().lower()
    if text in KNOWN_PROVIDERS:
        return Provider(text)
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


def nanogpt_text_configured() -> bool:
    """NanoGPT の API キーが設定されているか(雛形のままの値は除く)。"""
    return nanogpt_configured()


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
    """補助の文章生成の送り先のうち、準備が済んでいて回せるプロバイダー。

    設定画面ではどの送り先も選べるが、ここに無いものは選んでいても回さない。
    """
    options: list[str] = []
    if openrouter_text_configured():
        options.append(Provider.OPENROUTER.value)
    # LM Studio は設定画面で準備する。つなぎ先とモデルが決まるまでは選んでも回さない
    if lmstudio_text_configured():
        options.append(Provider.LMSTUDIO.value)
    if selfhost_text_configured():
        options.append(Provider.SELFHOST.value)
    if nanogpt_text_configured():
        options.append(Provider.NANOGPT.value)
    return options


def aux_text_provider_details() -> dict[str, dict[str, object]]:
    """設定ファイルで準備する送り先の、いまの設定(設定画面の表示用)。

    API キーは返さない。models は、その送り先で補助の生成に使うモデル名。
    """
    return {
        Provider.OPENROUTER.value: {
            "models": [settings.openrouter_llm_model],
        },
        Provider.SELFHOST.value: {
            "base_url": settings.litellm_base_url,
            # 汎用の文章生成(タグへの変換・要約など)と、判定・計画などで別のモデルを使う
            "models": list(
                dict.fromkeys(
                    [settings.litellm_llm_model, settings.litellm_feeling_model]
                )
            ),
        },
        Provider.NANOGPT.value: {
            # 設定画面で選んだ文章モデル
            "models": [nanogpt_text_model().label],
        },
    }


def novelai_text_in_use() -> bool:
    """いまの構成で NovelAI へ文章生成を送ることがあるか。

    文章生成のプロバイダーが NovelAI のときに加え、画像が NovelAI のときも
    画像用のタグへの変換を NovelAI の文章 API で行う。ただし文章生成のプロバイダーが
    NanoGPT の構成では、その変換も NanoGPT で行う(route_text_provider)ので送らない。
    """
    text_provider = resolve_text_provider()
    if text_provider is Provider.NOVELAI:
        return True
    return (
        resolve_image_provider() is Provider.NOVELAI
        and text_provider is not Provider.NANOGPT
    )


def nanogpt_in_use() -> bool:
    """いまの構成で NanoGPT へ生成を送ることがあるか(利用状況の表示を出すか)。

    文章・画像・画像の説明のどれかが NanoGPT のときに加え、補助の文章生成の送り先に
    NanoGPT を選んでいて実際に回るとき。構造化判定を NanoGPT で呼ぶときも含む
    (判定も入力トークンの枠を使うため)。
    """
    return (
        resolve_text_provider() is Provider.NANOGPT
        or resolve_image_provider() is Provider.NANOGPT
        or resolve_image_description_provider() is Provider.NANOGPT
        or route_text_provider(Provider.NOVELAI, aux=True) is Provider.NANOGPT
        or (
            resolve_decision_transport() is DecisionTransport.NANOGPT
            and jev_judge_enabled()
        )
    )


def nanogpt_image_in_use() -> bool:
    """画像を NanoGPT で生成する構成か(NanoGPT 版)。

    画面は、この構成か nanogpt_text_in_use の構成のときに、NanoGPT の API キー利用の
    同意を確かめる。
    """
    return resolve_image_provider() is Provider.NANOGPT


def nanogpt_text_in_use() -> bool:
    """文章を NanoGPT で生成する構成か(NanoGPT 版と、絵だけ NovelAI で描く構成)。"""
    return resolve_text_provider() is Provider.NANOGPT


def nanogpt_prompt_chain_enabled() -> bool:
    """画像が NanoGPT で、選んだ画像モデルがいまの絵を元に描き変えられないか。

    そのときは絵を文章だけから描くので、手番ごとに「前回のプロンプト＋指示(＋いまの絵)」
    から完全なプロンプトを作り直す。
    """
    return (
        resolve_image_provider() is Provider.NANOGPT and not nanogpt_image_model_edits()
    )


def image_prompt_chain_enabled() -> bool:
    """絵のプロンプトを手番の状態として引き継ぐ構成か。

    NovelAI の Opus の構成(画像も画像の説明も NovelAI)と、NanoGPT の描き変えの
    できない画像モデル。ほかは、いまの絵を説明させて編集の指示文を作る。
    """
    return settings.is_novelai_opus_mode or nanogpt_prompt_chain_enabled()


def image_edit_supported() -> bool:
    """いまの画像の構成が、絵を入力にして描き変えられるか(衣装の画像を添えられるか)。"""
    provider = resolve_image_provider()
    if provider is Provider.NANOGPT:
        return nanogpt_image_model_edits()
    return True


def route_text_provider(provider: Provider, *, aux: bool = False) -> Provider:
    """文章生成の送り先を決める。

    補助の生成(aux=True か aux_text_scope の中)が NovelAI へ向かうときだけ、
    設定画面「補助の文章生成」で選んだ送り先を返す。選んでいない、または
    選んだ送り先の設定が無くなっているときは provider のまま(勝手に別の
    プロバイダーへは回さない)。

    文章生成のプロバイダーが NanoGPT の構成(絵だけ NovelAI で描く)では、画像が
    NovelAI のために NovelAI の文章 API へ向かう補助の生成(絵のタグづくり・実績の
    分類・性別適合の判定)も NanoGPT で行う。文章の送り先として選ばれているのが
    NanoGPT なので、「補助の文章生成」の設定によらない。
    """
    if provider is not Provider.NOVELAI or not (aux or in_aux_text_scope()):
        return provider
    if resolve_text_provider() is Provider.NANOGPT:
        return Provider.NANOGPT
    chosen = aux_text_provider_setting()
    if chosen and chosen in aux_text_provider_options():
        return Provider(chosen)
    return provider


# テストと、別のプロバイダーで行うプロンプトの形式確認のための上書き。
# キーは "main" / "aux" / "tag"。本番の設定では使わない
_text_limit_override: ContextVar[dict[str, bool] | None] = ContextVar(
    "novelai_text_limit_override", default=None
)


@contextmanager
def override_text_limits(
    *,
    main: bool | None = None,
    aux: bool | None = None,
    tag: bool | None = None,
) -> Iterator[None]:
    """この中だけ、NovelAI の文章の制限の判定を指定の値に固定する。

    実際の送り先を NovelAI にせずに、1 回の操作で 1 回の流れ(まとめたプロンプトなど)を
    通すために使う。None の項目は実際の設定で判定する。
    """
    current = dict(_text_limit_override.get() or {})
    for key, value in (("main", main), ("aux", aux), ("tag", tag)):
        if value is not None:
            current[key] = value
    token = _text_limit_override.set(current)
    try:
        yield
    finally:
        _text_limit_override.reset(token)


def _text_limit_overridden(key: str) -> bool | None:
    override = _text_limit_override.get()
    return None if override is None else override.get(key)


def novelai_main_text_limited() -> bool:
    """本文の生成が NovelAI へ向かい、1 回の操作で 1 回までに制限されるか。

    「NovelAI でも以前の動きを使う」が OFF で、文章生成のプロバイダーが NovelAI のとき。
    1 回の操作で本文を何回も作る流れ・本文のやり直しを 1 回にまとめる判定に使う。
    """
    overridden = _text_limit_overridden("main")
    if overridden is not None:
        return overridden
    return (
        not novelai_auto_generation_enabled()
        and resolve_text_provider() is Provider.NOVELAI
    )


def novelai_aux_text_limited() -> bool:
    """補助の生成も NovelAI へ向かい、本文と合わせて 1 回までに制限されるか。

    本文が制限されていて(novelai_main_text_limited)、補助の送り先を別のプロバイダーへ
    移していないとき。補助の生成を本文へまとめる・省く・別の操作へ回す判定に使う。
    """
    overridden = _text_limit_overridden("aux")
    if overridden is not None:
        return overridden
    return (
        novelai_main_text_limited()
        and route_text_provider(Provider.NOVELAI, aux=True) is Provider.NOVELAI
    )


def novelai_tag_text_limited() -> bool:
    """画像用のタグへの変換が NovelAI の文章 API へ向かい、制限されるか。

    画像と画像の説明がどちらも NovelAI の構成では、文章生成のプロバイダーに関係なく
    タグへの変換を NovelAI の文章 API で行う(llm_service.generate_novelai_image_prompt)。
    """
    overridden = _text_limit_overridden("tag")
    if overridden is not None:
        return overridden
    return (
        not novelai_auto_generation_enabled()
        and settings.is_novelai_opus_mode
        and route_text_provider(Provider.NOVELAI, aux=True) is Provider.NOVELAI
    )


def novelai_judge_text_limited() -> bool:
    """実績の分類・性別適合の判定が、制限つきで NovelAI の文章 API へ向かうか。

    この 2 つは画像が NovelAI なら NovelAI の文章 API を、それ以外は文章生成の
    プロバイダーを使う補助の生成。絵のタグづくりや本文と同じ操作の中で呼ぶので、
    制限つきで NovelAI へ向かう構成では LLM を呼ばず、規則で判定する。
    """
    overridden = _text_limit_overridden("aux")
    if overridden is not None:
        return overridden
    if novelai_auto_generation_enabled():
        return False
    base = (
        Provider.NOVELAI
        if resolve_image_provider() is Provider.NOVELAI
        else resolve_text_provider()
    )
    return route_text_provider(base, aux=True) is Provider.NOVELAI


def drawing_needs_click(override: object = None) -> bool:
    """絵を描く操作を 1 クリック 1 枚にするか。

    画像が NovelAI のとき(image_generation_needs_click)に加えて、絵のためのタグづくりが
    NovelAI の文章の制限に当たるとき(補助の生成も NovelAI へ向かう構成)も 1 枚ずつにする。
    画像が NovelAI 以外でも、絵を続けて描くとタグづくりが続けて NovelAI へ送られるため。
    """
    return image_generation_needs_click(override) or novelai_aux_text_limited()


def text_attempts(default: int, *, aux: bool = False) -> int:
    """やり直しを含めて、その生成を何回まで試すか。

    制限つきで NovelAI へ向かう生成は 1 回だけ試す(やり直しは 2 回目の生成になるため)。
    aux は補助の生成かどうか。それ以外は default のまま。
    """
    limited = novelai_aux_text_limited() if aux else novelai_main_text_limited()
    return 1 if limited else default


# 補助の生成を別のプロバイダーへ移せば、1 回の操作で NovelAI へ送る文章が本文の
# 1 回だけになるモード(画面の振り分けで使うキー)
NOVELAI_TEXT_MODES_AUX_FIXABLE: tuple[str, ...] = ("memory",)


def novelai_text_blocked_modes() -> list[str]:
    """いまの設定では止めるモード。

    NovelAI の API 方針(生成 1 回ごとに人の操作)に合わせ、1 回の操作で NovelAI の
    文章生成を 2 回以上送るモードを止める。「NovelAI でも以前の動きを使う」が ON の
    ときと、NovelAI で文章を生成していない構成、補助の生成を別のプロバイダーへ
    移した構成では何も止めない。
    """
    if novelai_auto_generation_enabled() or not novelai_text_in_use():
        return []
    if route_text_provider(Provider.NOVELAI, aux=True) is not Provider.NOVELAI:
        return []
    return list(NOVELAI_TEXT_MODES_AUX_FIXABLE)


def resolve_image_description_provider(override: object = None) -> Provider:
    """画像説明（Vision）のプロバイダー。IMAGE_DESCRIPTION_PROVIDER に従う。"""
    return normalize_provider(override or settings.image_description_provider)


class DecisionTransport(StrEnum):
    """構造化判定 (TypeSafe AI Jev などの判断専用モデル) の通り道。

    生成プロバイダー (Provider) とは独立した軸。判断専用モデルはテキストを生成せず
    chat/completions でも呼べないため、Provider には含めない。
    nanogpt は NANOGPT_API_KEY を使い、Jev 以外の判断専用モデルも JEV_MODEL で選べる。
    """

    OFF = "off"
    OPENROUTER = "openrouter"
    TYPESAFE = "typesafe"
    NANOGPT = "nanogpt"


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
    if transport is DecisionTransport.NANOGPT:
        return nanogpt_configured()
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
    """料金表示を出すべき構成か。従量課金の外部 API を 1 つでも使うなら True。

    構造化判定を NanoGPT で呼ぶ構成は含めない。NanoGPT の利用量と請求額は
    NanoGPT の利用状況 (nanogpt_usage) にまとめて出す。
    """
    return (
        resolve_image_provider() is Provider.OPENROUTER
        or resolve_image_description_provider() is Provider.OPENROUTER
        or resolve_text_provider() is Provider.OPENROUTER
        or route_text_provider(Provider.NOVELAI, aux=True) is Provider.OPENROUTER
        or (
            jev_judge_enabled()
            and resolve_decision_transport() is not DecisionTransport.NANOGPT
        )
    )
