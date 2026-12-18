"""NanoGPT(文章・画像のプロバイダー)のモデルと既定値。

単価と入力トークンの倍率は NanoGPT のモデル一覧(/api/v1/models?detailed=true)から
読み直す。ここの値は、一覧を読めないときの控え(GLM は 2026-12-07、ほかは 2026-12-08 時点)。
画像モデルが受け付ける項目は実機で確かめた:
- chroma: seed・negative_prompt・入力画像を送ると 400 で断られる
- z-image-turbo: seed は効く。negative_prompt は受け付けるが絵は変わらない
- hidream: seed は効く。指定と少し違う大きさ(832x1248 → 816x1264)で返る
- qwen-image: 入力画像(imageDataUrl)を元に描き変えられる。2 枚(imageDataUrls)渡すと
  2 枚目の服を 1 枚目の人物に着せられる
"""

from __future__ import annotations

from dataclasses import dataclass, field

# 生成の出力の上限の下限。呼び出し側の値は NovelAI 向けに小さいことがあるため、
# これより小さい指定は引き上げる(OpenRouter・LM Studio と同じ扱い)
NANOGPT_MIN_MAX_TOKENS = 4096
# 何も指定しなくても思考するモデルで、出力の上限に足す数。思考は出力トークンに数えられる
# ので、足さないと長い出力が途中で切れる(サブスクリプションの枠が数えるのは入力だけ)
NANOGPT_THINKING_EXTRA_TOKENS = 4096
# 内容フィルターに途中で止められた生成(ストリームなし)をやり直す回数。
# HTTP は 200 のまま finish_reason が content_filter になり、そこまでの文章だけが返る。
# GLM 5.4 の成人向けの心境で 44 回中 11 回(2026-12-10)。同じ入力でも回によって通る
NANOGPT_TEXT_FILTER_RETRIES = 2

# 本文・判定・タグへの変換などの文章生成に送る temperature。
# 何も送らない(提供元の既定)と、GLM 5.4 が日本語の文の途中で英語や中国語へ切り替わる
# ことがある(「地面を directly 感じる」「这是现実じゃない」など)。
# プロンプトに具体例つきの禁止文を足しても減らなかったので、生成の引数で抑える。
# 通常プレイの心境で、混入のあった回は 36 回中 7 回から 35 回中 1 回(簡体字 1 字)になった。
# JSON の形式の崩れは、送っても送らなくても 10 回中 1 回で変わらない。
# 絵を読む生成と、画像用プロンプトの作り直し・英文化には送らない(確かめていない)
NANOGPT_TEXT_TEMPERATURE = 0.7

# 同時に送る数。サブスクリプションの文章は同時 16 件・毎分 60 件まで
NANOGPT_TEXT_CONCURRENCY = 8
NANOGPT_IMAGE_CONCURRENCY = 4
# 構造化判定(判断専用モデル)を同時に送る数。文章の生成を待たせないよう別枠にする
# (文章の 8 と合わせても上限の 16 に収まる)
NANOGPT_DECISION_CONCURRENCY = 4
# 429 のときに待つ秒数の上限(Retry-After がこれより長ければ待たずに失敗にする)
NANOGPT_RETRY_AFTER_MAX_SECONDS = 20.0
# 構造化判定で 429 のときに待つ秒数の上限。判定は従来の経路へ倒せるので長く待たない
NANOGPT_DECISION_RETRY_AFTER_MAX_SECONDS = 2.0

# 絵を読ませるときに添える画像の長辺(px)
NANOGPT_VISION_MAX_SIDE = 768
# 描き変えの元として送る画像の長辺(px)。データ URL は 4 MB まで
NANOGPT_EDIT_SOURCE_MAX_SIDE = 1536

# 描き変えに衣装の参照(2 枚目の画像)を添えたときに、指示文の末尾へ足す一文
NANOGPT_EDIT_REFERENCE_NOTE = (
    "Take the outfit from the second image and keep the person, pose and "
    "background of the first image."
)

# 利用状況を NanoGPT へ問い合わせ直すまでの秒数(生成が無いあいだ)
NANOGPT_USAGE_MAX_AGE_SECONDS = 300.0
# 続けて問い合わせない最短の間隔
NANOGPT_USAGE_MIN_INTERVAL_SECONDS = 5.0
# モデル一覧(単価・倍率)を読み直すまでの秒数
NANOGPT_CATALOG_MAX_AGE_SECONDS = 6 * 60 * 60.0


@dataclass(frozen=True)
class NanoGPTTextModel:
    id: str
    label: str
    # サブスクリプションの入力トークンの数え方(2 なら 2 倍で数える)
    input_multiplier: int
    # いまの絵を読む生成に使うか。画像を読めても、成人向けの絵で確かめていないモデルは
    # False にして NANOGPT_VISION_MODEL に読ませる
    vision: bool
    # 従量課金の単価(USD / 100 万トークン)
    prompt_usd: float
    completion_usd: float
    # 何も指定しなくても思考するか(出力の上限を NANOGPT_THINKING_EXTRA_TOKENS だけ広げる)
    thinks: bool = False


# GLM 以外は、アプリの生成 15 種(箱庭の出来事・会話・タグづくり、TSFシナリオの判定など)を
# 3 回ずつ流して確かめた(2026-12-08)。成人向けの指示を断らず、JSON の通りは GLM 5.4 と同等。
# - deepseek の 2 つと gemma は思考せず、GLM 5.4 の半分以下の時間で返る
# - mimo は何も指定しなくても思考する(1 回で最大 2100 トークンほど)。速さは GLM 5.4 と同程度
# - mimo と gemma は画像を読める(絵を添えたプロンプトづくりは 3 回とも読めた)が、
#   成人向けの絵では確かめていないので vision は False
NANOGPT_TEXT_MODELS: tuple[NanoGPTTextModel, ...] = (
    NanoGPTTextModel("z-ai/glm-5.4", "GLM 5.4", 2, True, 1.4, 4.4),
    NanoGPTTextModel("z-ai/glm-5.3", "GLM 5.3", 1, False, 0.6, 1.1),
    NanoGPTTextModel("z-ai/glm-4.7", "GLM 4.7", 1, False, 0.4004, 1.9292),
    NanoGPTTextModel("z-ai/glm-4.6", "GLM 4.6", 1, False, 0.55, 2.2),
    NanoGPTTextModel(
        "deepseek/deepseek-v4-pro-0813", "DeepSeek V4 Pro", 2, False, 0.66, 2.5
    ),
    NanoGPTTextModel(
        "deepseek/deepseek-v4-flash", "DeepSeek V4 Flash", 1, False, 0.14, 0.28
    ),
    NanoGPTTextModel(
        "xiaomi/mimo-v2.6-pro", "MiMo V2.6 Pro", 1, False, 0.435, 0.87, thinks=True
    ),
    NanoGPTTextModel("google/gemma-4-31b-it", "Gemma 4 31B", 1, False, 0.11, 0.33),
)
# 構造化判定(判断専用モデル)の入力の単価(USD / 100 万トークン)。出力は無料。
# サブスクリプションの対象のモデルだけを載せる(2026-12-18 の /api/v1/decision-models)。
# 参考額の計算にだけ使う。請求額は応答の usage.cost から取る
NANOGPT_DECISION_PROMPT_USD: dict[str, float] = {
    "typesafe/jev-1.13": 0.042,
    "typesafe/jev-1.14": 0.042,
    "typesafe/jev-latest": 0.042,
    "eu-jev/eu-jeff-1.0.0": 0.0416435,
    "eu-jev/eu-jeff-latest": 0.0416435,
    "jaredpalmer/kev-9b": 0.03,
    "jaredpalmer/kev-4b": 0.042,
    "perplexity-ai/pplx-decider-v1.3": 0.02,
    "perplexity/pplx-decider-v1.2": 0.02,
    "liquid/d1": 0.04,
    "nvidia/nemotron-3.5-decision-8b": 0.05,
    "vllm-sr/decision-medium": 0.06,
    "vllm-sr/decision-small": 0.02,
}
# 上の一覧に無い判断専用モデルの参考額に使う単価
NANOGPT_DECISION_FALLBACK_PROMPT_USD = 0.042

# 既定は GLM 5.3。GLM 5.4 は成人向けの本文を内容フィルターに途中で止められやすい
# (同じ入力のストリーム 24 回で GLM 5.4 は 5 回、GLM 5.3 は 0 回。2026-12-10)。
# JSON を書かせる生成を GLM 5.3 がどれだけ守るかは未計測
NANOGPT_DEFAULT_TEXT_MODEL = "z-ai/glm-5.3"

# 画像サイズのプリセット名(NovelAI・ComfyUI と同じ名前)
NANOGPT_SIZE_PRESETS: tuple[str, ...] = ("portrait", "landscape", "square")
NANOGPT_DEFAULT_SIZE_PRESET = "portrait"


@dataclass(frozen=True)
class NanoGPTPromptStyle:
    """タグの並びではなく、書き出しを決めた英文の説明で描かせるモデルの書き方。"""

    # 説明の書き出し。画風をここで決める
    lead: str
    # 成人向け(nsfw タグつき)のプロンプトの書き出し
    nsfw_lead: str
    # 説明の締めに足す画風の文
    tail: str


# chroma はタグの並びだけを渡すと、3D 寄りの塗りや紙に描いたスケッチのように画風がぶれる。
# 書き出しを決めた英文の説明にすると 2D のアニメ調で安定する(実機 2026-12-07)。
# 締めの文が無いと、漫画のコマ割りやつやのある塗りになることがあった。
# 成人向けの書き出しは、実機で通った形に合わせる
NANOGPT_CHROMA_PROMPT_STYLE = NanoGPTPromptStyle(
    lead="A 2D Japanese anime illustration of",
    nsfw_lead="Not Safe for Work, A 2D Japanese anime illustration of nsfw,",
    tail="Clean line art, flat cel shading, 2D anime style.",
)


@dataclass(frozen=True)
class NanoGPTImageModel:
    id: str
    label: str
    # 従量課金の単価(USD / 枚)
    usd_per_image: float
    # いまの絵を入力にして描き変えられるか
    edit: bool
    # seed を送ってよいか(送れないモデルへ送ると 400)
    seed: bool
    # プロンプトの長さの上限(文字)
    max_prompt_chars: int
    # プリセット名 -> API へ送る size("1024x1536" のような画素数か、"1k" のような段階)
    sizes: dict[str, str] = field(default_factory=dict)
    # 英文の説明で描かせるモデルの書き方。None ならタグの並びのまま送る
    prompt_style: NanoGPTPromptStyle | None = None
    # プリセット名 -> API へ送る aspect_ratio("2:3" など)。大きさを段階と縦横比で
    # 決めるモデルだけが持つ。空なら送らない
    aspect_ratios: dict[str, str] = field(default_factory=dict)


NANOGPT_IMAGE_MODELS: tuple[NanoGPTImageModel, ...] = (
    NanoGPTImageModel(
        "chroma",
        "Chroma",
        0.0255,
        edit=False,
        seed=False,
        max_prompt_chars=3000,
        sizes={
            "portrait": "1024x1536",
            "landscape": "1536x1024",
            "square": "1024x1024",
        },
        prompt_style=NANOGPT_CHROMA_PROMPT_STYLE,
    ),
    NanoGPTImageModel(
        "z-image-turbo",
        "Z-Image Turbo",
        0.0119,
        edit=False,
        seed=True,
        max_prompt_chars=1200,
        sizes={
            "portrait": "1024*1536",
            "landscape": "1536*1024",
            "square": "1024*1024",
        },
    ),
    NanoGPTImageModel(
        "qwen-image",
        "Qwen Image",
        0.02,
        edit=True,
        seed=True,
        max_prompt_chars=3000,
        sizes={
            "portrait": "768x1024",
            "landscape": "1024x768",
            "square": "1024x1024",
        },
    ),
    NanoGPTImageModel(
        "hidream",
        "HiDream",
        0.0153,
        edit=False,
        seed=True,
        max_prompt_chars=3000,
        sizes={
            "portrait": "832x1248",
            "landscape": "1248x832",
            "square": "1024x1024",
        },
    ),
)
NANOGPT_DEFAULT_IMAGE_MODEL = "chroma"
# いまの絵を元に描き変える生成(表情だけを変える立ち絵など)に使うモデル。選んだ画像
# モデルが描き変えられないときも、この生成だけはこのモデルで行う
NANOGPT_EDIT_IMAGE_MODEL = "qwen-image"

# 画風を書いていないプロンプトの先頭に足す語。NovelAI と違い、画風を書かないと
# 写真のような絵になるモデルがある
NANOGPT_STYLE_PREFIX = "anime style illustration"

# いまの絵を添えて次のプロンプトを作らせるときに、タグづくりの指示の末尾へ足す規則
NANOGPT_PROMPT_CHAIN_RULE = """

## Image model (NanoGPT)
- The image model draws from this text alone. It never sees the previous picture.
- Write every visible detail that has to stay the same as tags: hair color and style, eye color, body type, each piece of clothing, accessories, pose and background.
- Carry over everything the instruction does not change, so the next picture shows the same person in the same place.
- Plain comma-separated tags only. Do not use weights such as 1.5::tag:: or emphasis braces.
- Keep the output format described above exactly."""

NANOGPT_PROMPT_CHAIN_IMAGE_RULE = """
- The attached image is the picture as it is now. Read the current look, pose and background from it.
- When the attached image and the previous prompt disagree, trust the image."""

# タグを英文の説明へ直させる指示。{lead} は書き出し、{max_chars} は長さの上限。
# 書き出しと成人向けの印は Python が決め、ここでは本文だけを書かせる
NANOGPT_PROSE_SYSTEM = """You rewrite an image prompt written as comma-separated tags into an English description for a text-to-image model that reads natural language.

Rules:
- Start with exactly: "{lead}"
- Describe in this order: each person (man or woman, hair, eyes, body), the clothing, the pose, action and expression, then the background.
- Keep every detail in the tags. Do not add details that are not in the tags, and do not drop any.
- Say nothing about what the tags leave out. Never write that something is not specified.
- The image model does not know tag vocabulary. Replace Japanese and booru terms (such as gakuran, ahoge, zettai ryouiki) with plain English words that describe how they look.
- Count tags such as 1man or 2women mean that many adult men or women.
- When the tags are split into parts such as "Character 1 (left): ...", describe each character in turn and say where each one is.
- 2 to 5 sentences, under {max_chars} characters. No lists, no tags, no quotation marks, no line breaks.
- Output the description only."""

# 成人向け(nsfw タグつき)のときに足す規則。控えめに言い換えた説明では、絵に描かれない
NANOGPT_PROSE_NSFW_RULE = """
- This is an adult illustration. Name nudity, body parts, sexual acts and positions plainly in English. Do not tone them down, hint at them or leave them out."""

# 英文の説明の長さの上限(文字)
NANOGPT_PROSE_MAX_CHARS = 700

# モデル名の長さの上限(users の列の長さ)
NANOGPT_MODEL_MAX_LENGTH = 100

# 上の一覧に無いモデル(NanoGPT の一覧から選んだ、実機で確かめていないモデル)を、
# 文章・画像それぞれで残しておく数。超えたら古いものから外す
NANOGPT_CUSTOM_MODELS_MAX = 8
# 確かめていない画像モデルで、NanoGPT の一覧にプロンプトの長さの上限が無いときの上限(文字)
NANOGPT_UNVERIFIED_MAX_PROMPT_CHARS = 1200
# 確かめていない画像モデルの大きさを選ぶときの、長辺の上限(px)。これ以下の大きさを優先する
# (大きさで単価が変わるモデルがあり、2048 以上は高い)
NANOGPT_UNVERIFIED_MAX_SIDE = 1536
# 同じく画素数の上限。比が同じ候補からは、これ以下でいちばん大きいものを選ぶ
NANOGPT_UNVERIFIED_MAX_PIXELS = 1024 * 1536
# 確かめていない画像モデルの大きさを選ぶときに近づける、長辺 / 短辺の比(縦長・横長)
NANOGPT_UNVERIFIED_ASPECT = 1.5
# 大きさを段階("1k" "2k" …)と縦横比で決める画像モデルで、選んでよい段階の上限(k)。
# いちばん小さい段階を選び、これより大きい段階しか無いモデルは選べなくする
# (段階が上がると単価も画像の容量も大きくなる)
NANOGPT_UNVERIFIED_MAX_TIER = 2.0


def find_text_model(model_id: object) -> NanoGPTTextModel | None:
    text = str(model_id or "").strip()
    return next((item for item in NANOGPT_TEXT_MODELS if item.id == text), None)


def find_image_model(model_id: object) -> NanoGPTImageModel | None:
    text = str(model_id or "").strip()
    return next((item for item in NANOGPT_IMAGE_MODELS if item.id == text), None)
