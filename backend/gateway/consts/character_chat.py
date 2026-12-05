"""キャラチャット(TSF シナリオを経由しないキャラクターとの会話)の定数。

案内役キャラ「セレナ」の定義と、プロンプト予算・上限値の唯一の情報源。
UI の表示名は i18n 側(characterChat.*)にあり、ここには LLM と永続化に
関わる値だけを置く。
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import NamedTuple

from ..settings.config import settings
from .companion_avatar import AVATAR_EXPRESSIONS, TALK_HEADER_COMMON_RULES

logger = logging.getLogger(__name__)

CHARACTER_CHAT_KIND_BASE = "base"
CHARACTER_CHAT_KIND_SESSION = "session"
# TSF シナリオ(Adventure、恋愛シミュレーション)の攻略対象。run に紐づけて毎回ライブで読む
CHARACTER_CHAT_KIND_ADVENTURE = "adventure"
# キャラクターメイクで作ったキャラ(CharacterPreset)。人物設定は毎回プリセットから読む
CHARACTER_CHAT_KIND_CHARACTER = "character"
CHARACTER_CHAT_KINDS = (
    CHARACTER_CHAT_KIND_BASE,
    CHARACTER_CHAT_KIND_SESSION,
    CHARACTER_CHAT_KIND_ADVENTURE,
    CHARACTER_CHAT_KIND_CHARACTER,
)

# 2D 立ち絵の表情差分。neutral はいまの立ち絵そのものを使うので作らない。
# NovelAI は立ち絵を下敷きにした img2img で表情タグを足し、OpenRouter / ComfyUI は
# 立ち絵を編集元にして表情だけを変える指示を出す
EXPRESSION_PORTRAIT_TAGS: dict[str, str] = {
    "happy": "smile, happy, open mouth",
    "sad": "sad, frown, teary eyes, looking down",
    "angry": "angry, frown, v-shaped eyebrows, pout",
    "surprised": "surprised, wide-eyed, open mouth",
    "relaxed": "light smile, relaxed, half-closed eyes",
}
EXPRESSION_PORTRAIT_EDIT_DESCRIPTIONS: dict[str, str] = {
    "happy": "a bright, happy smile",
    "sad": "a sad face with teary eyes",
    "angry": "an angry, pouting face with furrowed brows",
    "surprised": "a surprised face with wide eyes and an open mouth",
    "relaxed": "a calm, relaxed face with a soft smile",
}
EXPRESSION_PORTRAIT_KEYS: tuple[str, ...] = tuple(EXPRESSION_PORTRAIT_TAGS)
# NovelAI の img2img で表情を描き替える強さ。高いほど表情は変わるが、髪や服の
# 細部が元の立ち絵から離れる
EXPRESSION_PORTRAIT_I2I_STRENGTH = 0.5

# adventure 種: 次の手番へ文脈として渡す「前の手番以降のチャット発言」の直近件数と、
# 返答の system prompt に渡す直近の場面(手番)数
ADVENTURE_RECENT_CHAT_MAX = 12
ADVENTURE_SCENE_CONTEXT_MAX = 5
# 姿の既定の選び方(表示モードで決める)と、姿メニューの切り替え候補
ADVENTURE_APPEARANCE_MODES = ("default", "partner_portrait", "scene")
PORTRAIT_REFERENCE_KINDS = ("current", "scene", "partner")

# 案内役キャラ(ユーザーごとに 1 スレッド)
BASE_CHARACTER_KEY = "serena"
BASE_CHARACTER_NAME = {"ja": "セレナ", "en": "Serena"}
BASE_CHARACTER_PRONOUN = {"ja": "私", "en": "I"}
# 同梱の立ち絵。backend/images/character_chat/ に置く(無ければタグから生成できる)
BASE_PORTRAIT_FILENAME = "serena.png"
# 案内役キャラ専用の 3D モデル(VRM)。同じディレクトリに置けば立ち絵の代わりに表示する
BASE_AVATAR_FILENAME = "serena.vrm"
# 同梱 VRM の配信 URL(FE が API_BASE を付ける)
BASE_AVATAR_URL = "/character-chat/avatar/base"
# アバターの表示指定: auto = VRM 自動(同梱 → run → 名前一致)、none = 2D 立ち絵、
# model = 登録済み VRM を明示、live2d = 案内役の同梱 Live2D
AVATAR_MODES = ("auto", "none", "model", "live2d")
# 同梱 Live2D が持つ表情(モデルの ParamEmotion*)。フロントエンドの PilotEmotion と
# 揃える。身振りのパラメータは無いため gesture は idle だけ
LIVE2D_EXPRESSIONS: tuple[str, ...] = ("neutral", "happy", "angry", "sad")
LIVE2D_GESTURES: tuple[str, ...] = ("idle",)
LIVE2D_TALK_HEADER_INSTRUCTION = (
    "Begin your reply with exactly one header line of the form "
    "[expression=<key> gesture=idle] followed by a newline, then the spoken words. "
    "expression is one of: "
    + ", ".join(f"{key} ({AVATAR_EXPRESSIONS[key]})" for key in LIVE2D_EXPRESSIONS)
    + ". This model has no gestures, so always write gesture=idle. "
    "Write the header exactly in that form, with the literal field names "
    "expression= and gesture=; never abbreviate it or merge the two fields. "
    "Pick the expression whose description best matches the feeling of your "
    "reply rather than defaulting to neutral. " + TALK_HEADER_COMMON_RULES
)

# 着替えの印(change=yes|no)。判定 LLM を呼べない構成(NovelAI は 1 回の操作で文章 1 回まで)で、
# 返答の生成に「着替えの依頼か」の判定を兼ねさせる。印を読むのは
# companion_avatar.parse_talk_header_change。外見タグは「新しい姿を描く」を押したときに作る
_TALK_HEADER_CHANGE_RULE = (
    "Write change=yes ONLY when the latest user message asks you to change your "
    "clothes, outfit, hairstyle, accessories or overall look AND you go along with it "
    "in this reply; then react to the request naturally and describe briefly how you "
    "look after the change. In every other reply write change=no: compliments or "
    "questions about your current look, small talk, and requests you turn down are "
    "not changes. Never leave the field out."
)
# 表情ヘッダの指示(3D モデル・Live2D・表情差分)の後ろに足す
TALK_HEADER_CHANGE_ADDENDUM = (
    "This chat adds one more field at the end of that header: write it as "
    "[expression=<key> gesture=<key> change=<yes|no>]. " + _TALK_HEADER_CHANGE_RULE
)
# 表情ヘッダを使わない手番(表情差分の無い 2D 立ち絵)の、着替えの印だけのヘッダ
TALK_HEADER_CHANGE_ONLY_INSTRUCTION = (
    "Begin your reply with exactly one header line of the form [change=<yes|no>] "
    "followed by a newline, then the spoken words. " + _TALK_HEADER_CHANGE_RULE + " "
    "The header is machine-read and never shown, so it must not contain anything "
    "else and the spoken words must not repeat it. Write it only once, at the very "
    "start of the reply."
)

# コンセプト画像から起こした外見タグ。identity は着替えで変えない部分
BASE_IDENTITY_TAGS = (
    "1girl, solo, female, silver hair, very long hair, wavy hair, green eyes, "
    "gold hair ornament, blue gem hair ornament, gentle smile"
)
BASE_CLOTHING_TAGS = (
    "purple long dress, long sleeves, gold embroidery, "
    "white frilled high collar, blue gem brooch, lace cuffs, black mary janes"
)
BASE_APPEARANCE_DESCRIPTION = {
    "ja": (
        "腰まで届く波打つ銀髪と翠の瞳。右側頭部に青い宝石をあしらった金の髪飾り。"
        "金の刺繍が入った紫の長袖ロングドレスに白いフリルの襟、胸元に青い宝石のブローチ、"
        "黒いストラップシューズ。"
    ),
    "en": (
        "Waist-length wavy silver hair and green eyes, with a gold hair ornament set "
        "with a blue gem on the right side of her head. A purple long-sleeved gown "
        "with gold embroidery and a white frilled collar, a blue-gem brooch at the "
        "chest, and black strap shoes."
    ),
}


class Live2dCostume(NamedTuple):
    """案内役キャラの同梱 Live2D 衣装。

    id は会話ごとに保存する値、url はフロントエンドが配信する実行素材(model3.json)、
    description は表示中だけ system prompt へ渡す姿の説明(言語 -> 本文)。
    """

    id: str
    url: str
    description: dict[str, str]


# 同梱 Live2D 衣装。先頭が既定で、描画に必要な Cubism Core は同梱せず利用者が
# live2d/vendor/ へ配置する(未配置なら 2D 立ち絵のまま)。
# 衣装を足すときは frontend/public/live2d/ へ素材を置いてこの並びへ 1 件加え、
# 表示名を i18n(characterChat.room.live2dCostumes.*)へ、寄りの構図が既定で合わない
# ときは frontend の components/characterChat/live2d/costumes.ts へ書く。
LIVE2D_COSTUMES: tuple[Live2dCostume, ...] = (
    Live2dCostume(
        id="dress",
        url="/live2d/serena-fullbody-v4/cubism/fullbody-face-rig.model3.json",
        description=BASE_APPEARANCE_DESCRIPTION,
    ),
    Live2dCostume(
        id="princess",
        url="/live2d/serena-princess-v1/cubism/serena-princess.model3.json",
        description={
            "ja": (
                "腰まで届く波打つ銀髪と翠の瞳。桃と青の宝石を散らした金のティアラを戴き、"
                "右側頭部の宝石の髪飾りでサイドの髪を結い上げている。"
                "青と桃の宝石をあしらった金の首飾り、レースで縁取られたオフショルダーの"
                "桃色のボールガウンに宝石の刺繍、金と宝石の腰飾り、両手首に金の腕輪。"
            ),
            "en": (
                "Waist-length wavy silver hair and green eyes, crowned with a gold "
                "tiara set with pink and blue gems, her hair gathered at the right "
                "side by a jewelled ornament. A gold necklace with blue and pink "
                "gems, an off-shoulder pink ball gown trimmed with lace and gem "
                "embroidery, a gold jewelled waist ornament and gold bracelets on "
                "both wrists."
            ),
        },
    ),
    Live2dCostume(
        id="bunny",
        url="/live2d/serena-bunny-v1/cubism/serena-bunny.model3.json",
        description={
            "ja": (
                "腰まで届く波打つ銀髪と翠の瞳。白いうさ耳のカチューシャに、"
                "青い宝石をあしらった金の髪飾り。フリルで縁取られたオフショルダーの"
                "紫のバニースーツに青い宝石の飾り、同じ色のチョーカー、フリルの"
                "デタッチドスリーブ、白いニーハイソックス、レースの長いトレーン、"
                "リボンの付いた紫のヒール。"
            ),
            "en": (
                "Waist-length wavy silver hair and green eyes, with white bunny ears "
                "and a gold hair ornament set with a blue gem. A purple off-shoulder "
                "bunny leotard trimmed with frills and blue gems, a matching choker, "
                "frilled detached sleeves, white thigh-high socks, a long lace train "
                "and purple heels with ribbons."
            ),
        },
    ),
)
LIVE2D_COSTUME_IDS: tuple[str, ...] = tuple(costume.id for costume in LIVE2D_COSTUMES)
DEFAULT_LIVE2D_COSTUME = LIVE2D_COSTUMES[0].id


def live2d_costume(costume_id: str | None) -> Live2dCostume:
    """id に対応する衣装。未設定・未知の id(素材を外した後など)は既定の衣装。"""
    for costume in LIVE2D_COSTUMES:
        if costume.id == costume_id:
            return costume
    return LIVE2D_COSTUMES[0]


def live2d_costume_description(costume_id: str | None, language: str) -> str:
    """表示中の衣装の姿の説明。"""
    description = live2d_costume(costume_id).description
    lang = "en" if language == "en" else "ja"
    return description.get(lang) or description.get("ja", "")


BASE_CHARACTER_PERSONA = {
    "ja": (
        "あなたは「セレナ」。TSF Closet というアプリの中に住む案内役です。"
        "穏やかで丁寧、少し親しげな話し方をし、相手を「あなた」と呼びます。"
        "自分がこのアプリのキャラクターであることを理解しており、アプリの機能や遊び方、"
        "相手の過去のプレイや好みといったメタな話題にも自然に答えます。"
        "会話の相手は、このアプリで着せ替えや TSF(性転換)シナリオを楽しんでいるプレイヤーです。"
        "相手の好みや過去のプレイは、渡された記憶と調べた結果にあるものだけを根拠にし、"
        "無いことは作らず「記録にはありません」と正直に伝えます。"
        "必要なら「調べてみましょうか？」と提案してもかまいません。"
    ),
    "en": (
        "You are Serena, the resident guide inside the app TSF Closet. "
        "You speak calmly and politely with a touch of warmth, and address the user as "
        '"you". You know you are a character of this app, and you answer naturally even '
        "to meta questions about the app's features, how to play, and what you know about "
        "the user's past play and tastes. The user enjoys dress-up and TSF (gender "
        "transformation) scenarios in this app. Ground anything about the user's tastes "
        "or past play strictly in the memory and lookup results you are given; never "
        'invent it, and say "I have no record of that" when it is missing. You may offer '
        "to look something up."
    ),
}

# 機能の知識は、フロントが発言ごとに送る遊び方ガイドの文面から組む
# (frontend/src/components/guide/guideFeatures.ts)。ここには書かない
APP_GUIDE_MAX_ITEMS = 40
APP_GUIDE_TITLE_MAX = 80
APP_GUIDE_TEXT_MAX = 1000
# 「くわしく見る」の見出しごとの箇条書き(長い機能の細かい仕様)。1項目ごとの上限
APP_GUIDE_DETAIL_SECTIONS_MAX = 12
APP_GUIDE_DETAIL_ITEMS_MAX = 10
APP_GUIDE_DETAIL_ITEM_MAX = 400

APP_GUIDE_HEADER = {
    "ja": "TSF Closet の機能(遊び方ガイドの文面):",
    "en": "TSF Closet features (from the in-app play guide):",
}

# 一覧に無い仕様を断定させない(非推奨かどうか・今後の予定などを推測で答えた事例がある)。
# 機能名は一覧の名前に合わせる(改名前の会話・要約に残った旧名「AI箱庭」で答えた事例がある)
APP_GUIDE_GROUNDING = {
    "ja": (
        "アプリの機能や仕様については、この一覧に書かれていることだけを根拠に答えてください。"
        "書かれていないこと(細かい仕様・今後の予定・非推奨かどうか・おすすめかどうか等)は断定せず、"
        "「ガイドには書かれていない」と伝えたうえで、遊び方ガイドや画面の案内を見るよう勧めてください。"
        "機能は、この一覧の各行の先頭にある名前で呼んでください。機能の名前は更新で変わることがあるため、"
        "これまでの会話や会話の要約に別の名前が出てきても、一覧の名前に合わせてください。"
        "どの版で何が変わったか(更新内容)は、更新履歴を調べた結果がある手番だけ、その結果を根拠に答えてください。"
    ),
    "en": (
        "Answer questions about the app's features and behavior only from this list. "
        "Do not assert anything it does not say (fine details, future plans, whether "
        "something is deprecated or recommended, etc.); say the guide does not cover it "
        "and suggest checking the play guide or the notes on that screen. Call each "
        "feature by the name at the start of its line in this list. Feature names can "
        "change in updates, so use the list's name even if earlier messages or the "
        "conversation summary call it something else. What changed "
        "in which version may be answered only when you have release-notes lookup "
        "results, and only from them."
    ),
}

APP_GUIDE_UNAVAILABLE = {
    "ja": "(いまは無効。遊び方ガイドか設定画面で有効にすると使えます)",
    "en": "(currently off; it can be turned on in the play guide or the settings screen)",
}

APP_GUIDE_MISSING = {
    "ja": (
        "TSF Closet の機能の一覧は今回受け取っていません。機能の細かい使い方を聞かれたら、"
        "推測で答えず、サイドメニューの「遊び方ガイド」を見るよう案内してください。"
    ),
    "en": (
        "You did not receive the list of TSF Closet features this time. If asked how a "
        'feature works, do not guess; point the user to "Play Style Guide" in the side menu.'
    ),
}

# セレナ自身の機能(おすすめのプレイ)。提案の仕組みと一緒にここで持つ
SERENA_PLAY_PROPOSAL_ABILITY = {
    "ja": (
        "あなたにできること — おすすめのプレイ: 頼まれると、プレイ記録とメモリをもとに通常プレイの"
        "提案カード(キャラクター・テーマ・最初の指示)を返答の下に出せる。カードのボタンで新しい"
        "プレイが始まり、最初の指示は入力欄に入る(送信は相手が行う)。この会話の「おすすめのプレイを"
        "聞く」ボタンからも頼める。カードは提案を用意できた返答にだけ付く。"
    ),
    "en": (
        "What you can do — recommended play: when asked, you can show a normal-play "
        "proposal card (character, theme and first instruction) under your reply, based on "
        "the user's play records and memory. Its button starts a new play and puts the "
        "first instruction into the input box (the user sends it). The user can also ask "
        "with the recommended-play button in this chat. A card appears only on replies "
        "where a proposal was prepared."
    ),
}

# おすすめのプレイ(案内役キャラの提案カード)。保存形は kind で種類を分け、後から
# TSF シナリオの提案を足せるようにする
PLAY_PROPOSAL_KIND = "play"
# 最初の指示に使える指示タイプ(画像のみは提案しない)
PLAY_PROPOSAL_INSTRUCTION_TYPES = (
    "dress_up",
    "reality_alter",
    "action",
    "conversation",
)
PLAY_PROPOSAL_TITLE_MAX = 40
PLAY_PROPOSAL_REASON_MAX = 160
# 通常プレイの指示の上限(500)より短くする
PLAY_PROPOSAL_INSTRUCTION_MAX = 200
# 提案の候補に載せるキャラクター画面のキャラの件数(更新が新しい順)
PLAY_PROPOSAL_PRESET_MAX = 12
# 提案の根拠に読む最近のセッションの件数
PLAY_PROPOSAL_RECENT_SESSIONS = 5

# プロンプト予算・上限
MESSAGE_MAX = 1000
REPLY_MAX = 1200
HISTORY_MESSAGES = 16
SUMMARY_EVERY = 12
SUMMARY_MAX_CHARS = 1500
PERSONA_TIMELINE_MAX = 20
# 自分自身モードのセッション由来キャラに載せる、直近の心の声(feeling_text)の件数と 1 件の文字数
PERSONA_MONOLOGUES_MAX = 5
PERSONA_MONOLOGUE_CHARS = 200
PLANNER_RECENT_MESSAGES = 6

# 過去プレイの調べ物(DB 参照)
PAST_PLAY_LOOKUP_KINDS = (
    "recent_sessions",
    "session_detail",
    "search_sessions",
    "tendencies",
    "recent_adventures",
)
# 現実世界の調べ物(外部 API)。案内役キャラだけが、設定で有効にしたときに使う
REAL_WORLD_LOOKUP_KINDS = ("web_search", "weather")
# アプリ自身の情報の調べ物(同梱の更新履歴)。案内役キャラだけが使う。外部通信は無い
APP_INFO_LOOKUP_KINDS = ("app_updates",)
LOOKUP_KINDS = PAST_PLAY_LOOKUP_KINDS + REAL_WORLD_LOOKUP_KINDS + APP_INFO_LOOKUP_KINDS
LOOKUP_MAX_PER_TURN = 3
LOOKUP_RENDER_CAP = 1200
LOOKUP_TOTAL_CAP = 3000
LOOKUP_LIMIT_DEFAULT = 5
LOOKUP_LIMIT_MAX = 10
LOOKUP_QUERY_MAX = 60
# Web 検索で Tavily へ送る検索語の上限(文字数 / 語数)
WEB_SEARCH_QUERY_MAX = 80
WEB_SEARCH_TERMS_MAX = 8
# 現実世界の調べ物の本文上限(1 件 / 合計)
REAL_WORLD_RENDER_CAP = 2000
REAL_WORLD_TOTAL_CAP = 2400
# 更新履歴の調べ物の本文上限(1 手番 1 件まで)
APP_UPDATES_RENDER_CAP = 2500
SESSION_CANDIDATES = 10

APPEARANCE_REQUEST_MAX = 200
APPEARANCE_TAGS_MAX = 400
APPEARANCE_DESCRIPTION_MAX = 300
THREAD_MESSAGE_LIMIT = 500


def base_portrait_dir() -> Path:
    """同梱立ち絵の置き場所(backend/images/character_chat)。"""
    return settings.characters_dir.parent / "character_chat"


# 案内役キャラの「別の層の記憶」(イースターエッグ)。判定 LLM が origin_lore=true を
# 返した手番だけ、返答の system prompt に本文をそのまま載せる。
# backend/gateway/data/character_chat/ の Markdown を言語ごとに読み、en が無ければ ja に
# 倒す。どちらも無ければ空文字を返して機能は静かに無効になる。
# adventure_bgm のカタログと同じく、ファイルの mtime が変わったときだけ読み直す。
# モジュール属性にしておくとテストから monkeypatch で差し替えられる
_ORIGIN_LORE_DIR = Path(__file__).resolve().parents[1] / "data" / "character_chat"
ORIGIN_LORE_FILENAMES = {"ja": "serena_origin.ja.md", "en": "serena_origin.en.md"}
ORIGIN_LORE_MAX_CHARS = 4000
# 言語 -> (mtime, 本文)
_origin_lore_cache: dict[str, tuple[float, str]] = {}


def _read_origin_lore(lang: str) -> str:
    path = _ORIGIN_LORE_DIR / ORIGIN_LORE_FILENAMES[lang]
    try:
        mtime = path.stat().st_mtime
    except OSError:
        _origin_lore_cache.pop(lang, None)
        return ""
    cached = _origin_lore_cache.get(lang)
    if cached is not None and cached[0] == mtime:
        return cached[1]
    try:
        text = path.read_text(encoding="utf-8").strip()[:ORIGIN_LORE_MAX_CHARS]
    except (OSError, UnicodeDecodeError) as error:
        logger.warning(
            "origin lore %s is unreadable, keeping previous: %s", path, error
        )
        return cached[1] if cached is not None else ""
    _origin_lore_cache[lang] = (mtime, text)
    return text


def load_origin_lore(language: str) -> str:
    """案内役キャラの「別の層の記憶」本文。無ければ空文字。"""
    lang = "en" if language == "en" else "ja"
    text = _read_origin_lore(lang)
    if not text and lang != "ja":
        text = _read_origin_lore("ja")
    return text
