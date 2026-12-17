"""NanoGPT の利用状況とモデル一覧の API モデル。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class NanoGPTQuota(BaseModel):
    """枠 1 つ分。読めなかった値は None。"""

    used: int | None = None
    limit: int | None = None
    remaining: int | None = None
    # リセットされる時刻(エポックからのミリ秒)
    reset_at: int | None = None


class NanoGPTLedger(BaseModel):
    """このサーバーが起動してから NanoGPT で生成した分の合計。"""

    # 起動のたびに変わる。画面はこれを見て、起動し直しをまたいで合計を続ける
    boot_id: str
    # 従量課金に換算した参考額(USD)
    reference_usd: float = 0.0
    # NanoGPT が実際に請求した額(USD)。サブスクリプションの枠内は 0
    charged_usd: float = 0.0
    text_requests: int = 0
    images: int = 0


class NanoGPTUsageResponse(BaseModel):
    # いまの構成で NanoGPT へ生成を送ることがあるか
    in_use: bool = False
    # NANOGPT_API_KEY が設定されているか
    configured: bool = False
    # サブスクリプションが有効か
    active: bool = False
    state: str | None = None
    weekly_input_tokens: NanoGPTQuota | None = None
    daily_images: NanoGPTQuota | None = None
    billing_mode: str | None = None
    # キーがサブスクリプション専用(残高を使わない)か。分からなければ None
    subscription_only: bool | None = None
    # キーが従量課金専用か。分からなければ None。このキーでは、文章は対象のモデルでも
    # 生成のたびに残高から支払われ(週の枠を使わない)、画像は対象のモデルなら 1 日の枠を使う
    payg_only: bool | None = None
    # 選んでいる画像モデルがサブスクリプションの対象か。対象外のモデルは 1 日の枠を使わず、
    # 1 枚ごとに残高から支払われる
    image_model_included: bool = True
    # 数えられなかった枠がある
    degraded: bool = False
    # NanoGPT から読めた時刻(エポック秒)。まだ読めていなければ None
    fetched_at: float | None = None
    # 直近の問い合わせの失敗の種類(nanogpt_client.NanoGPTError.kind)。無ければ None
    error: str | None = None
    ledger: NanoGPTLedger


class NanoGPTTextModelEntry(BaseModel):
    id: str
    label: str
    # サブスクリプションの入力トークンの数え方(2 なら 2 倍で数える)
    input_multiplier: int = 1
    # いまの絵を読む生成に使うか
    vision: bool = False
    # 従量課金の単価(USD / 100 万トークン)
    prompt_usd: float = 0.0
    completion_usd: float = 0.0
    # 受け付ける項目を実機で確かめたモデルか。False は NanoGPT の一覧から選んだモデル
    verified: bool = True
    # サブスクリプションの対象か。一覧を読めておらず、分からなければ None
    included: bool | None = True


class NanoGPTImageModelEntry(BaseModel):
    id: str
    label: str
    # 従量課金の単価(USD / 枚)
    usd_per_image: float = 0.0
    # いまの絵を入力にして描き変えられるか
    edit: bool = False
    # 受け付ける項目を実機で確かめたモデルか。False は NanoGPT の一覧から選んだモデル
    verified: bool = True
    # サブスクリプションの対象か。対象外のモデルは 1 枚ごとに残高から支払われる。
    # 一覧を読めておらず、分からなければ None
    included: bool | None = True


class NanoGPTModelsResponse(BaseModel):
    # 確認済みのモデル、続けて自分で選んだモデル(verified が False)
    text_models: list[NanoGPTTextModelEntry] = Field(default_factory=list)
    image_models: list[NanoGPTImageModelEntry] = Field(default_factory=list)
    default_text_model: str
    default_image_model: str
    # 絵を読む生成に使うモデルの ID(選んだ文章モデルが読めないときの代わり)
    vision_model: str


class NanoGPTCatalogTextEntry(NanoGPTTextModelEntry):
    """モデルを探す画面の 1 行(文章)。"""

    # サブスクリプションの対象か
    included: bool = True
    # 選べるか。選べないときは reason に理由
    # (price / not_included。services/nanogpt_catalog と nanogpt_usage を参照)
    selectable: bool = True
    reason: str | None = None


class NanoGPTCatalogImageEntry(NanoGPTImageModelEntry):
    """モデルを探す画面の 1 行(画像)。"""

    included: bool = True
    # reason は price / sizes / needs_image / vector / not_included
    selectable: bool = True
    reason: str | None = None


class NanoGPTCatalogResponse(BaseModel):
    """NanoGPT のモデル一覧の全件。kind で求めたほうだけが入る。"""

    text_models: list[NanoGPTCatalogTextEntry] = Field(default_factory=list)
    image_models: list[NanoGPTCatalogImageEntry] = Field(default_factory=list)
    # NanoGPT から読めた時刻(エポック秒)。読めていなければ None(確認済みのモデルだけが入る)
    fetched_at: float | None = None
    # 直近の読み直しに失敗した(fetched_at があれば、前に読めた一覧を返している)
    failed: bool = False
