"""設定（ユーザー設定・自分自身モードのプロフィール）の API モデル。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ..consts.history_lookback import (
    HISTORY_LOOKBACK_DEFAULT,
    HISTORY_LOOKBACK_MAX,
    HISTORY_LOOKBACK_MIN,
)
from ..consts.language import DEFAULT_LANGUAGE, LanguageCode
from ..consts.lmstudio import LMSTUDIO_VALUE_MAX_LENGTH
from ..consts.nanogpt import (
    NANOGPT_DEFAULT_IMAGE_MODEL,
    NANOGPT_DEFAULT_TEXT_MODEL,
    NANOGPT_MODEL_MAX_LENGTH,
)
from ..consts.novelai_models import (
    DEFAULT_NSFW_IMAGE_MODEL,
    DEFAULT_SFW_IMAGE_MODEL,
    NsfwImageModel,
    SfwImageModel,
)
from ..consts.novelai_text_models import DEFAULT_NOVELAI_TEXT_MODEL, NovelAITextModel

# 補助の文章生成の送り先。"default" は変えない
AuxTextProviderChoice = Literal[
    "default", "openrouter", "lmstudio", "selfhost", "nanogpt"
]


class UserSettingsModel(BaseModel):
    nsfw_mode: bool = False
    difficulty: Literal["easy", "normal", "hard"] = "normal"
    language: LanguageCode = DEFAULT_LANGUAGE


class UserSettingsResponse(BaseModel):
    nsfw_mode: bool
    difficulty: str
    bloom_calc_method: str = "legacy"
    feeling_mode: str = "legacy"
    gender_congruence_llm_enabled: bool = False
    language: LanguageCode
    novelai_text_model: str = DEFAULT_NOVELAI_TEXT_MODEL
    novelai_image_model: str = DEFAULT_NSFW_IMAGE_MODEL
    novelai_curated_image_model: str = DEFAULT_SFW_IMAGE_MODEL
    tts_enabled: bool = False
    tts_use_gpu: bool = False
    tts_engine_dir: str | None = None
    tts_engine_port: int | None = None
    tts_model_dir: str | None = None
    tts_speaker_id: str | None = None
    tts_style_id: str | None = None
    tts_output_format: Literal["wav"] = "wav"
    history_lookback_count: int = HISTORY_LOOKBACK_DEFAULT
    novelai_auto_generation: bool = False
    # 設定「NovelAI でも以前の動きを使う」を画面に出すか(読み取り専用)。
    # novelai_generation_guard.NOVELAI_PREVIOUS_BEHAVIOR_AVAILABLE を参照
    novelai_auto_generation_available: bool = False
    # 補助の文章生成の送り先。"default" は変えない
    aux_text_provider: AuxTextProviderChoice = "default"
    # LM Studio を動かす場所。"local" は同じ PC、"remote" は LAN 内の別の PC
    lmstudio_mode: Literal["local", "remote"] = "local"
    # "remote" のときのつなぎ先(スキーム + ホスト + ポート)
    lmstudio_base_url: str = ""
    # 準備で決めたモデル。空なら準備がまだ
    lmstudio_model: str = ""
    # 設定画面でトークンを入れてあるか。トークンの中身は返さない
    lmstudio_api_key_set: bool = False
    # NanoGPT で使う文章モデルと画像モデル(確認済みの一覧か、自分で選んだモデルの ID)
    nanogpt_text_model: str = NANOGPT_DEFAULT_TEXT_MODEL
    nanogpt_image_model: str = NANOGPT_DEFAULT_IMAGE_MODEL
    # いまの構成で NanoGPT へ生成を送ることがあるか(読み取り専用)。利用状況の表示に使う
    nanogpt_in_use: bool = False
    # 画像を NanoGPT で生成する構成か(読み取り専用)。API キー利用の同意を確かめる対象
    nanogpt_image_in_use: bool = False
    # 文章を NanoGPT で生成する構成か(読み取り専用)。絵だけ NovelAI で描く構成でも真。
    # こちらも API キー利用の同意を確かめる対象
    nanogpt_text_in_use: bool = False
    # NANOGPT_API_KEY が設定されているか(読み取り専用)。値そのものは返さない
    nanogpt_configured: bool = False
    # いまの画像の構成が、絵を入力にして描き変えられるか(読み取り専用)。
    # False なら衣装の画像を添えられない(providers.image_edit_supported を参照)
    image_edit_supported: bool = True
    # 補助の文章生成の送り先のうち、準備が済んでいて回せるプロバイダー(読み取り専用)。
    # 無いものは選んでいても回さず、補助も NovelAI で行う
    aux_text_provider_options: list[str] = Field(default_factory=list)
    # 設定ファイルで準備する送り先(openrouter / selfhost)の、いまのモデル名など(読み取り専用)
    aux_text_provider_details: dict[str, dict[str, object]] = Field(
        default_factory=dict
    )
    # いまの構成で NovelAI へ文章生成を送ることがあるか(読み取り専用)。
    # False なら「補助の文章生成」は効かない
    novelai_text_in_use: bool = False
    # いまの設定で止めるモード(1 回の操作で NovelAI の文章生成を何回も送るもの)。
    # 読み取り専用。providers.novelai_text_blocked_modes を参照
    novelai_text_blocked_modes: list[str] = Field(default_factory=list)
    # 本文の生成が NovelAI へ向かい、1 回の操作で 1 回までに制限されるか(読み取り専用)。
    # providers.novelai_main_text_limited を参照
    novelai_main_text_limited: bool = False
    # 補助の生成も NovelAI へ向かい、本文と合わせて 1 回までに制限されるか(読み取り専用)。
    # providers.novelai_aux_text_limited を参照
    novelai_aux_text_limited: bool = False
    # ENABLE_PROMPT_PREVIEW。環境変数由来の読み取り専用で DB には持たない。
    # 開発者にしか意味がない案内(リポジトリ内のパス等)の出し分けに使う
    enable_prompt_preview: bool = False
    # キャラチャットの Web 検索・天気に必要な TAVILY_API_KEY / WEATHER_LOCATION が
    # サーバーに設定されているか。環境変数由来の読み取り専用で、値そのものは返さない
    web_search_configured: bool = False
    weather_configured: bool = False


class UserSettingsUpdateRequest(BaseModel):
    nsfw_mode: bool | None = None
    difficulty: Literal["easy", "normal", "hard"] | None = None
    bloom_calc_method: Literal["legacy", "new"] | None = None
    # new/experimental は誤保存互換。正規化後は legacy | gender_aware
    feeling_mode: Literal["legacy", "gender_aware", "new", "experimental"] | None = None
    gender_congruence_llm_enabled: bool | None = None
    language: LanguageCode | None = None
    novelai_text_model: NovelAITextModel | None = None
    novelai_image_model: NsfwImageModel | None = None
    novelai_curated_image_model: SfwImageModel | None = None
    tts_enabled: bool | None = None
    tts_use_gpu: bool | None = None
    tts_engine_dir: str | None = None
    # 音声合成エンジンの待ち受けポート。未指定なら AIVIS_ENGINE_BASE_URL のポートを使う。
    tts_engine_port: int | None = Field(default=None, ge=1, le=65535)
    tts_model_dir: str | None = None
    tts_speaker_id: str | None = None
    tts_style_id: str | None = None
    tts_output_format: Literal["wav"] | None = None
    history_lookback_count: int | None = Field(
        default=None, ge=HISTORY_LOOKBACK_MIN, le=HISTORY_LOOKBACK_MAX
    )
    novelai_auto_generation: bool | None = None
    aux_text_provider: AuxTextProviderChoice | None = None
    lmstudio_mode: Literal["local", "remote"] | None = None
    # 空文字は消す。受け付けるのは同じ PC か LAN 内を指す URL だけ
    lmstudio_base_url: str | None = Field(
        default=None, max_length=LMSTUDIO_VALUE_MAX_LENGTH
    )
    lmstudio_model: str | None = Field(
        default=None, max_length=LMSTUDIO_VALUE_MAX_LENGTH
    )
    # 書き込み専用。空文字は消す
    lmstudio_api_key: str | None = Field(
        default=None, max_length=LMSTUDIO_VALUE_MAX_LENGTH
    )
    # 確認済みの一覧にも NanoGPT の一覧にも無い ID、選べないモデルの ID は 400
    nanogpt_text_model: str | None = Field(
        default=None, max_length=NANOGPT_MODEL_MAX_LENGTH
    )
    nanogpt_image_model: str | None = Field(
        default=None, max_length=NANOGPT_MODEL_MAX_LENGTH
    )


class SelfProfileGenerateRequest(BaseModel):
    input_text: str


class SelfProfileSaveRequest(BaseModel):
    display_name: str = ""
    personality: str = ""
    reaction_style: str = "default"
    pronoun: str = "僕"
    gender: str = "man"
    interests: list[str] = []
    tsf_attitude: str = ""
    raw_input: str = ""
