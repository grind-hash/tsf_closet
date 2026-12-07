"""AI箱庭モードの API モデル。"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from ..consts.hakoniwa import (
    HAKONIWA_AFFINITY_MAX,
    HAKONIWA_AFFINITY_MIN,
    HAKONIWA_APPEARANCE_TEXT_MAX,
    HAKONIWA_CUSTOM_RULE_NAME_MAX,
    HAKONIWA_CUSTOM_RULE_TEXT_MAX,
    HAKONIWA_DIRECTED_EVENT_PARTNERS_MAX,
    HAKONIWA_DIRECTED_EVENT_TEXT_MAX,
    HAKONIWA_GENDER_LABEL_MAX,
    HAKONIWA_MANUAL_TAGS_INPUT_MAX,
    HAKONIWA_MAX_RESIDENTS,
    HAKONIWA_PERSONALITY_MAX,
    HAKONIWA_REALITY_TEXT_MAX,
    HAKONIWA_RESIDENT_NAME_MAX,
    HAKONIWA_RULE_APPEARANCE_TEXT_MAX,
    HAKONIWA_TRANSFORM_TEXT_MAX,
    HAKONIWA_WORLD_NAME_MAX,
)
from ..consts.hakoniwa_fusion import HAKONIWA_FUSION_INSTRUCTION_MAX
from ..consts.hakoniwa_play import (
    HAKONIWA_CHAT_MESSAGE_MAX,
    HAKONIWA_PLAYER_NAME_MAX,
    HAKONIWA_THEME_TEXT_MAX,
    HAKONIWA_WORLD_MEMO_MAX,
)
from ..consts.hakoniwa_random import (
    HAKONIWA_RANDOM_COUNT_DEFAULT,
    HAKONIWA_RANDOM_COUNT_MAX,
    HAKONIWA_RANDOM_COUNT_MIN,
)

Gender = Literal["female", "male"]
# 住民がほかの住民を呼ぶときのくせ(consts の HAKONIWA_ADDRESS_STYLES と同じ並び)
AddressStyle = Literal["given_chan", "given_san", "given", "family_san", "family"]


class HakoniwaLanguageRequest(BaseModel):
    language: str | None = Field(
        None, description="表示・生成の言語。未指定はユーザー設定"
    )


class HakoniwaCharacterEntry(BaseModel):
    character_preset_id: str = Field(
        ..., description="キャラクター画面で作ったキャラの id"
    )
    gender: Gender | None = Field(
        None, description="キャラクターの性別が未設定のときに使う性別"
    )


class HakoniwaRandomResident(BaseModel):
    """おまかせの住民の定義(作成画面のプレビューと、世界を作るときの入力)。"""

    name: str = Field(..., max_length=HAKONIWA_RESIDENT_NAME_MAX)
    gender: Gender
    age: str = ""
    job: str = ""
    personality: str = Field(..., max_length=HAKONIWA_PERSONALITY_MAX)
    pronoun: str = ""
    address_style: AddressStyle = Field(
        "given_san", description="ほかの住民を呼ぶときのくせ"
    )
    appearance_text: str = Field("", max_length=HAKONIWA_APPEARANCE_TEXT_MAX)
    base_tags: str = Field("", description="外見の英語タグ(画像生成用)")


class HakoniwaRandomResidentsRequest(HakoniwaLanguageRequest):
    count: int = Field(
        HAKONIWA_RANDOM_COUNT_DEFAULT,
        ge=HAKONIWA_RANDOM_COUNT_MIN,
        le=HAKONIWA_RANDOM_COUNT_MAX,
        description="組む人数(1人の入れ替えは 1)",
    )
    exclude_names: list[str] = Field(
        default_factory=list,
        max_length=HAKONIWA_MAX_RESIDENTS * 2,
        description="重ねない名前(ほかの住民の名前)",
    )


class HakoniwaRandomResidentsResponse(BaseModel):
    residents: list[HakoniwaRandomResident]
    source: Literal["llm", "template"] = Field(
        ..., description="llm: テキストモデルで作った / template: 語彙の組み合わせ"
    )
    cost_usd: float | None = None


class HakoniwaThemeInput(BaseModel):
    """実験テーマ。自由文があれば自由文、無ければプリセット。どちらも空ならテーマ無し。"""

    preset_id: str | None = Field(
        None, description="swap / dress / dissonance / transform / free"
    )
    text: str = Field("", max_length=HAKONIWA_THEME_TEXT_MAX)


class HakoniwaCreateRequest(HakoniwaLanguageRequest):
    name: str = Field(..., max_length=HAKONIWA_WORLD_NAME_MAX, description="世界の名前")
    preset_ids: list[str] = Field(
        default_factory=list,
        max_length=HAKONIWA_MAX_RESIDENTS,
        description="住民にするプリセットの id",
    )
    characters: list[HakoniwaCharacterEntry] = Field(
        default_factory=list,
        max_length=HAKONIWA_MAX_RESIDENTS,
        description="住民にする登録キャラクター",
    )
    dissonance_enabled: bool = Field(
        True, description="世界の違和感(住民が書き換えに気づいていく)を使うか"
    )
    player_presence: Literal["known", "hidden"] = Field(
        "known",
        description="住民とあなた。known=顔なじみ(最初から知られている) / hidden=見えない存在",
    )
    player_name: str = Field(
        "",
        max_length=HAKONIWA_PLAYER_NAME_MAX,
        description="住民がプレイヤーを呼ぶ名前(設定画面の既定。空なら名前で呼ばない)",
    )
    web_search_enabled: bool = Field(
        False, description="この世界でWeb検索を使うか(設定画面の既定)"
    )
    custom_residents: list[HakoniwaRandomResident] = Field(
        default_factory=list,
        max_length=HAKONIWA_MAX_RESIDENTS,
        description="おまかせの住民(作成画面で組んだ定義)",
    )
    experiment_theme: HakoniwaThemeInput | None = Field(
        None, description="実験テーマ。未指定はテーマ無し"
    )


class HakoniwaSettingsRequest(HakoniwaLanguageRequest):
    web_search_enabled: bool | None = Field(
        None, description="Web検索を使うか。未指定は変更しない"
    )
    image_model: str | None = Field(
        None, description="アバター生成の画像モデル。default はユーザー設定に従う"
    )
    dissonance_enabled: bool | None = Field(
        None, description="世界の違和感を使うか。未指定は変更しない"
    )
    player_presence: Literal["known", "hidden"] | None = Field(
        None, description="住民とあなた(known / hidden)。未指定は変更しない"
    )
    world_memo: str | None = Field(
        None,
        max_length=HAKONIWA_WORLD_MEMO_MAX,
        description="世界のメモ(全生成に最優先の指示として載せる)。未指定は変更しない",
    )
    experiment_theme: HakoniwaThemeInput | None = Field(
        None,
        description="実験テーマ。未指定は変更しない(両方空で送るとテーマ無し)",
    )
    player_name: str | None = Field(
        None,
        max_length=HAKONIWA_PLAYER_NAME_MAX,
        description=(
            "住民がプレイヤーを呼ぶときの名前(空なら名前で呼ばない)。未指定は変更しない"
        ),
    )


class HakoniwaRuleToggleRequest(HakoniwaLanguageRequest):
    active: bool
    area_id: str | None = Field(
        None, description="いま見ている場所。切り替え直後の反応の話し手をそこから選ぶ"
    )


class HakoniwaCustomRuleRequest(HakoniwaLanguageRequest):
    name: str = Field(..., max_length=HAKONIWA_CUSTOM_RULE_NAME_MAX)
    text: str = Field(..., max_length=HAKONIWA_CUSTOM_RULE_TEXT_MAX)
    appearance_text: str = Field(
        "",
        max_length=HAKONIWA_RULE_APPEARANCE_TEXT_MAX,
        description="掟が住民の見た目に与える変化の説明(任意。タグを作るときの元)",
    )
    appearance_tags: str = Field(
        "",
        max_length=HAKONIWA_MANUAL_TAGS_INPUT_MAX,
        description="掟の見た目のタグ(そのまま姿の生成に使う)。空なら見た目を変えない",
    )
    body_gender: Gender | None = Field(
        None,
        description="掟の姿で住民の体をこの性別にする。None は住民それぞれのまま(保存のたびに送る)",
    )


class HakoniwaMemoLookGroup(BaseModel):
    tags: str = Field(
        "",
        max_length=HAKONIWA_MANUAL_TAGS_INPUT_MAX,
        description="この性別の住民に足す見た目のタグ(空なら見た目は変えない)",
    )
    body_gender: Gender | None = Field(
        None, description="この性別の住民の体の性別(None は本来の性別のまま)"
    )


class HakoniwaMemoLookPlanRequest(HakoniwaLanguageRequest):
    force: bool = Field(
        False,
        description="確かめ済み・手で直した姿でも、LLM にメモから判断し直させる",
    )


class HakoniwaMemoLookEditRequest(HakoniwaLanguageRequest):
    female: HakoniwaMemoLookGroup | None = Field(
        None, description="本来は女性の住民の姿(null は変わらない)"
    )
    male: HakoniwaMemoLookGroup | None = Field(
        None, description="本来は男性の住民の姿(null は変わらない)"
    )


class HakoniwaLookRequest(HakoniwaLanguageRequest):
    regenerate: bool = Field(
        False, description="生成済みの住民も描き直す。false はまだの住民だけ"
    )
    resident_id: str | None = Field(
        None,
        description=(
            "この住民の姿だけを生成する(画面は1人ずつ呼んで進み具合を出す)。"
            "省略すると対象の住民全員を順に生成する"
        ),
    )


class HakoniwaResidentRequest(HakoniwaLanguageRequest):
    name: str = Field(..., max_length=HAKONIWA_RESIDENT_NAME_MAX)
    personality: str = Field(..., max_length=HAKONIWA_PERSONALITY_MAX)
    gender: Gender
    appearance_text: str = Field(
        "",
        max_length=HAKONIWA_APPEARANCE_TEXT_MAX,
        description="外見の説明(日本語の文章か英語のタグ)。画像タグは別に作る",
    )
    dress_text: str = Field(
        "",
        max_length=HAKONIWA_APPEARANCE_TEXT_MAX,
        description="ドレスの掟で着るドレス姿の説明(任意)",
    )
    address_style: AddressStyle | None = Field(
        None,
        description="ほかの住民を呼ぶときのくせ。未指定ならプリセットか既定のまま",
    )
    gender_label: str | None = Field(
        None,
        max_length=HAKONIWA_GENDER_LABEL_MAX,
        description="性別の呼び名(例: オトコのコ)。体の性別は gender。未指定なら今のまま、空で消す",
    )
    player_affinity: int | None = Field(
        None,
        ge=HAKONIWA_AFFINITY_MIN,
        le=HAKONIWA_AFFINITY_MAX,
        description="プレイヤーへの好感度。未指定なら今のまま(住民の編集だけで使う)",
    )
    affinities: dict[str, int] | None = Field(
        None,
        description="住民どうしの好感度 {相手の住民 id: 値}。相手側にも同じ値を付ける",
    )
    intimacy: dict[str, int] | None = Field(
        None,
        description='エッチの回数 {相手の住民 id | "player": 回数}。0で記録を消す',
    )
    base_tags: str = Field(
        "",
        max_length=HAKONIWA_MANUAL_TAGS_INPUT_MAX,
        description="いつもの姿の画像タグ(必須。そのまま姿の生成に使う)",
    )
    dress_tags: str = Field(
        "",
        max_length=HAKONIWA_MANUAL_TAGS_INPUT_MAX,
        description="ドレス姿の画像タグ。空ならドレス姿を生成するときにいつもの姿から考える",
    )


class HakoniwaRuleLookTagsRequest(HakoniwaLanguageRequest):
    name: str = Field("", max_length=HAKONIWA_CUSTOM_RULE_NAME_MAX)
    text: str = Field("", max_length=HAKONIWA_CUSTOM_RULE_TEXT_MAX)
    appearance_text: str = Field(
        "", max_length=HAKONIWA_RULE_APPEARANCE_TEXT_MAX, description="見た目の説明"
    )


class HakoniwaResidentTagsRequest(HakoniwaLanguageRequest):
    appearance_text: str = Field(
        ...,
        max_length=HAKONIWA_APPEARANCE_TEXT_MAX,
        description="外見(dress ならドレス姿)の説明。日本語の文章か英語のタグ",
    )
    gender: Gender
    dress: bool = Field(False, description="ドレスの掟で着るドレス姿のタグを作る")


class HakoniwaTagsResponse(BaseModel):
    tags: str
    cost_usd: float | None = None


class HakoniwaCharacterResidentRequest(HakoniwaLanguageRequest):
    character_preset_id: str
    gender: Gender | None = None


class HakoniwaTransformRequest(HakoniwaLanguageRequest):
    instruction: str = Field(..., min_length=1, max_length=HAKONIWA_TRANSFORM_TEXT_MAX)


class HakoniwaRealityRequest(HakoniwaLanguageRequest):
    instruction: str = Field(
        ...,
        min_length=1,
        max_length=HAKONIWA_REALITY_TEXT_MAX,
        description="その住民についての新しい世界の常識(例: 昔からグラビアアイドル)",
    )
    change_look: bool = Field(
        True, description="変身と同じ仕組みで、改変に合う姿も生成する"
    )


class HakoniwaFusionRequest(HakoniwaLanguageRequest):
    partner_ids: list[str] = Field(
        ...,
        max_length=HAKONIWA_MAX_RESIDENTS,
        description="一緒に融合する住民の id(パスの住民が中心)",
    )
    instruction: str = Field(
        "",
        max_length=HAKONIWA_FUSION_INSTRUCTION_MAX,
        description="混ぜ方や姿の希望(任意)",
    )
    weights: dict[str, int] | None = Field(
        None,
        description=(
            "住民 id ごとの割合(1〜100。合計は 100 にそろえ直す)。指定するなら融合する"
            "全員ぶん。省略すると均等"
        ),
    )


class HakoniwaMemoFusionPlanRequest(HakoniwaLanguageRequest):
    force: bool = Field(
        False,
        description="読み取り済みでも、目印の語が無くても、LLM にメモから読み取り直させる",
    )


class HakoniwaMemoFusionApplyRequest(HakoniwaLanguageRequest):
    index: int = Field(..., ge=0, description="memo_fusion.groups の index")


class HakoniwaDirectedEventRequest(HakoniwaLanguageRequest):
    instruction: str = Field(
        ..., min_length=1, max_length=HAKONIWA_DIRECTED_EVENT_TEXT_MAX
    )
    scope: Literal["solo", "selected", "room"] = Field(
        "solo",
        description="solo: 本人だけ / selected: 選んだ住民と / room: 同じ部屋の住民と",
    )
    partner_ids: list[str] = Field(
        default_factory=list,
        max_length=HAKONIWA_DIRECTED_EVENT_PARTNERS_MAX,
        description="selected のときに一緒に出る住民の id",
    )
    location: str | None = Field(
        None, max_length=40, description="出来事の場所の id(空ならおまかせ)"
    )


class HakoniwaContinueEventRequest(HakoniwaLanguageRequest):
    instruction: str = Field(
        ..., min_length=1, max_length=HAKONIWA_DIRECTED_EVENT_TEXT_MAX
    )


class HakoniwaReapplyRequest(HakoniwaLanguageRequest):
    image: str = Field(..., description="履歴の変身の画像ファイル名")


class HakoniwaAvatarRequest(HakoniwaLanguageRequest):
    variant: Literal["base", "dress"] = "base"


class HakoniwaFavoriteRequest(HakoniwaLanguageRequest):
    favorite: bool


class HakoniwaLine(BaseModel):
    speaker: str = Field(..., description="話す住民の id")
    text: str


class HakoniwaSceneSuggestion(BaseModel):
    level: str = Field(..., description="normal / strong")
    reason: str


class HakoniwaWebSource(BaseModel):
    title: str
    url: str


class HakoniwaWebSearch(BaseModel):
    query: str
    retrieved_at: str
    status: Literal["used", "unused", "no_results", "failed", "blocked"]
    sources: list[HakoniwaWebSource] = Field(default_factory=list)


class HakoniwaEventWithPlayer(BaseModel):
    gender: Gender = Field(..., description="この出来事でのあなたの性別")
    invite_kind: Literal["date", "intimate"]


class HakoniwaEvent(BaseModel):
    id: str
    day: int
    title: str
    narration: str
    lines: list[HakoniwaLine]
    participants: list[str]
    mood_delta: dict[str, int]
    affinity_delta: int
    source: str = Field(..., description="llm / template / player")
    web_search: HakoniwaWebSearch | None = None
    kind: str | None = Field(
        None,
        description=(
            "transform(変身の出来事)・reality(住民の改変)・directed(指示した出来事)・"
            "fusion(融合)・fusion_release(融合を解いた)など"
        ),
    )
    change_text: str | None = None
    instruction: str | None = Field(
        None, description="書き手が指示して起こした出来事(directed)の指示文"
    )
    location: str | None = Field(
        None, description="エリアの外で起きた出来事の場所(浴室・商店街など)"
    )
    continues: str | None = Field(
        None, description="続きとして起こした出来事の、元になった出来事の id"
    )
    favorite: bool = False
    area: str = Field("living", description="出来事の起きた場所")
    scene_image: str | None = Field(None, description="場面絵のファイル名")
    scene_image_url: str | None = None
    scene_suggestion: HakoniwaSceneSuggestion | None = Field(
        None, description="場面絵をすすめる理由(生成済みなら null)"
    )
    arc_id: str | None = Field(None, description="続きを描いた物語の弧の id")
    arc_climax: bool | None = Field(None, description="物語の弧の山場の出来事")
    bgm: str | None = Field(
        None,
        description="出来事を見せる間の BGM のキー(LLM が選んだときだけ。無ければふだんの曲)",
    )
    with_player: HakoniwaEventWithPlayer | None = Field(
        None,
        description='住民の誘いを受けてプレイヤーが加わった出来事(台詞の話し手 "player")',
    )
    intimate_pairs: list[list[str]] | None = Field(
        None, description="エッチの記録に数えた組"
    )
    looks_planned: bool = Field(
        False, description="出来事の結果として姿が変わった住民を、もう決めたか"
    )


class HakoniwaAdaptation(BaseModel):
    kind: str = Field(..., description="swap / transform")
    stage: int = Field(..., description="0 戸惑い〜3 受容(世界の側は 0 驚き〜3 定着)")


class HakoniwaRemnant(BaseModel):
    kind: str = Field(..., description="swap / transform")
    text: str
    days_left: int


class HakoniwaMemory(BaseModel):
    day: int
    kind: str
    text: str


class HakoniwaDissonance(BaseModel):
    enabled: bool
    value: int
    stage: str = Field(
        ..., description="stillness / stirring / probing / confrontation"
    )
    acknowledged: bool = Field(
        ...,
        description="住民が書き手(プレイヤー)を知っている(顔なじみの世界、または対面を経た公認)",
    )
    next_stage: str | None = None
    remaining: int | None = Field(None, description="次の段階までの残り")
    confrontation_pending: bool = Field(
        False,
        description=(
            "到達点に達していて、対面の出来事をまだ起こしていない"
            "(POST /confrontation で起こす)"
        ),
    )


class HakoniwaPendingReaction(BaseModel):
    """変身・改変・融合のあと、まだ生成していない周りの反応。"""

    id: str
    resident_id: str
    kind: Literal["transform", "reality", "fusion"]
    change_text: str = Field(
        ..., description="変身の指定・改変の文・融合の指示(融合は空のことがある)"
    )


class HakoniwaStoryArc(BaseModel):
    id: str
    kind: str = Field(..., description="investigation / swap / transform / bond")
    resident_ids: list[str]
    progress: int
    beats_to_climax: int
    status: str = Field(..., description="active / closed")
    started_day: int
    closed_day: int | None = None
    close_reason: str | None = Field(None, description="climax / resolved / faded")


class HakoniwaTransformation(BaseModel):
    description: str
    tags: str
    image: str
    image_url: str | None
    day: int
    kind: str | None = Field(
        None, description="reality は住民の改変で変えた姿(昔からそうだと受け止める)"
    )


class HakoniwaLayeredLook(BaseModel):
    kind: str = Field(..., description="combo / rule / dress")
    names: list[str] = Field(..., description="その姿を決めている掟の名前")
    ready: bool = Field(..., description="今の掟の見た目で、変身に重ねた姿を生成済みか")


class HakoniwaReality(BaseModel):
    id: str
    text: str = Field(..., description="その住民についての世界の常識")
    day: int


class HakoniwaIntimacy(BaseModel):
    count: int
    first_day: int | None = None


class HakoniwaFusionSource(BaseModel):
    """融合した住民が控えている、融合する直前の住民。"""

    id: str
    name: str
    weight: int = Field(..., description="融合した住民に占める割合(合計 100)")
    fused_day: int = Field(..., description="融合した日(その時点の姿を控えている)")
    avatar_url: str | None = Field(None, description="控えた時点の姿")
    members: list[str] = Field(
        default_factory=list,
        description=(
            "この住民自身が融合した住民のとき、中にいる元の住民(融合していない住民)の"
            "名前。融合していない住民なら空"
        ),
    )


class HakoniwaFusion(BaseModel):
    day: int
    origin: Literal["event", "memo"] = Field(
        ..., description="event=住民パネルからの指示 / memo=世界のメモ"
    )
    instruction: str
    story: str = Field("", description="1つの人生として語る、混ざった身の上")
    voice: str = Field("", description="話し方の要約")
    sources: list[HakoniwaFusionSource]
    memo_missing: bool = Field(
        False,
        description="世界のメモで起こした融合の記述が、いまのメモから無くなっている",
    )


class HakoniwaFormerResident(BaseModel):
    """いまは住民の一覧に居ない住民(融合で控えに回った・融合を解いて消えた)。"""

    id: str
    name: str
    avatar_url: str | None = None


class HakoniwaMemoFusionGroup(BaseModel):
    index: int
    names: list[str] = Field(..., description="メモが融合させる住民の名前")
    note: str = Field("", description="メモに書かれた、融合した住民の様子")
    resident_ids: list[str] = Field(
        default_factory=list, description="いまの住民に当てはめた、融合する住民の id"
    )
    weights: dict[str, int] = Field(
        default_factory=dict, description="メモに割合があったときの {住民 id: 割合}"
    )
    status: Literal["applied", "pending", "invalid"]
    reason: Literal["member_missing", "too_many_members", "in_swap"] | None = None


class HakoniwaMemoFusion(BaseModel):
    planned: bool = Field(
        ..., description="いまの世界のメモに融合の記述があるかを、もう読み取ったか"
    )
    groups: list[HakoniwaMemoFusionGroup] = Field(default_factory=list)


class HakoniwaResident(BaseModel):
    id: str
    source: str = Field(..., description="preset / character / custom")
    preset_id: str | None
    character_preset_id: str | None
    name: str
    gender: Gender
    gender_label: str = Field(
        "", description="性別の呼び名(例: オトコのコ)。空なら gender の表示"
    )
    body_gender: Gender = Field(..., description="いま見えている体の性別")
    age: str
    job: str
    personality: str
    pronoun: str
    address_style: AddressStyle = Field(
        "given_san", description="ほかの住民を呼ぶときのくせ"
    )
    addresses: dict[str, str] = Field(
        default_factory=dict,
        description="ほかの住民(id)をふだん何と呼ぶか(台詞で使う呼び方)",
    )
    appearance_text: str
    base_tags: str = Field(..., description="通常の姿の画像タグ")
    dress_text: str
    dress_tags: str
    mood: int
    affinities: dict[str, int]
    player_affinity: int = Field(
        0, description="プレイヤーへの好感度(-50..50)。会話の中身で動く"
    )
    intimacy: dict[str, HakoniwaIntimacy] = Field(
        default_factory=dict,
        description='エッチの記録 {相手の住民 id | "player": 回数と初めての日}',
    )
    transformation: HakoniwaTransformation | None
    transformation_history: list[HakoniwaTransformation]
    layered_look: HakoniwaLayeredLook | None = Field(
        None,
        description="変身より後に有効にした掟の姿(変身の上に重ねる)。無ければ null",
    )
    realities: list[HakoniwaReality] = Field(
        default_factory=list, description="住民の改変(古い順)"
    )
    swapped_with: str | None
    display_avatar_url: str | None = Field(..., description="いま表示する姿")
    display_kind: str = Field(
        ..., description="transform / combo / rule / dress / base"
    )
    display_owner_id: str = Field(
        ..., description="表示する姿の持ち主(入れ替わり中は相手)"
    )
    own_avatar_url: str | None
    avatar_url: str | None
    dress_avatar_url: str | None
    current_area: str = Field("living", description="いまいる場所")
    adaptation: HakoniwaAdaptation | None = Field(
        None, description="変身・入れ替わりへの本人の適応"
    )
    world_adaptation: HakoniwaAdaptation | None = Field(
        None, description="いまの姿への周囲(世界)の適応"
    )
    remnant: HakoniwaRemnant | None = Field(
        None, description="変身・入れ替わりが解けたあとの名残"
    )
    memories: list[HakoniwaMemory] = Field(
        default_factory=list, description="覚えている大きな出来事"
    )
    fusion: HakoniwaFusion | None = Field(
        None, description="融合した住民の、元の住民の控え(融合していなければ null)"
    )


class HakoniwaSynergy(BaseModel):
    with_id: str = Field(..., description="組み合わせる相手の掟")
    label: str
    hint: str
    active: bool = Field(..., description="両方とも有効で、相性が発動している")


class HakoniwaIntervention(BaseModel):
    selected: str = Field(..., description="次の「1日進める」で効かせる介入")
    choices: list[str] = Field(
        ..., description="いま選べる介入(見守る・後押し・書き換え)"
    )


class HakoniwaLookStatus(BaseModel):
    ready: int = Field(..., description="今の見た目で姿を生成済みの住民の数")
    stale: int = Field(..., description="見た目を変える前に生成した姿の住民の数")
    total: int
    pending: list[str] = Field(
        default_factory=list,
        description="まだ生成していないか、見た目を変える前の姿の住民の id(住民の並び順)",
    )
    resident_ids: list[str] = Field(
        default_factory=list,
        description="この姿になる住民の id(住民の並び順)。total はこの人数",
    )


class HakoniwaRuleCard(BaseModel):
    id: str
    name: str
    description: str
    custom: bool
    active: bool
    appearance_text: str | None = Field(None, description="見た目の説明(自作の掟)")
    appearance_tags: str | None = Field(
        None, description="見た目のタグ(自作の掟)。空なら見た目を変えない"
    )
    body_gender: Gender | None = Field(
        None, description="掟の姿の体の性別(自作の掟。None は住民それぞれのまま)"
    )
    look: HakoniwaLookStatus | None = Field(None, description="掟の姿の生成状況")
    synergies: list[HakoniwaSynergy] | None = Field(
        None, description="既定の掟どうしの相性"
    )


class HakoniwaComboLook(HakoniwaLookStatus):
    rule_ids: list[str]
    names: list[str] = Field(..., description="重なっている自作の掟の名前")
    includes_dress: bool


class HakoniwaMemoLookGroups(BaseModel):
    female: HakoniwaMemoLookGroup | None = Field(
        None, description="本来は女性の住民の姿(null は変わらない)"
    )
    male: HakoniwaMemoLookGroup | None = Field(
        None, description="本来は男性の住民の姿(null は変わらない)"
    )


class HakoniwaMemoLook(HakoniwaLookStatus):
    groups: HakoniwaMemoLookGroups = Field(
        ..., description="世界のメモが住民の本来の性別ごとに与える姿"
    )
    edited: bool = Field(False, description="プレイヤーが手で直した姿か")


class HakoniwaSlot(BaseModel):
    x: int
    y: int
    furniture_id: str | None


class HakoniwaArea(BaseModel):
    id: str
    name: str
    background_url: str
    slots: list[HakoniwaSlot]


class HakoniwaLocation(BaseModel):
    id: str
    name: str
    background_url: str | None = Field(
        None, description="ADV の背景にする同梱の画像(場面の絵が無いとき)"
    )


class HakoniwaFurniture(BaseModel):
    id: str
    name: str
    url: str


class HakoniwaAchievementUnlocked(BaseModel):
    """新しく達成した観察記録(通知用)。"""

    achievement_id: str
    name: str
    description: str
    icon: str
    category: str


class HakoniwaWorldResponse(BaseModel):
    web_search_enabled: bool = Field(False, description="この世界でWeb検索を使うか")
    web_search_configured: bool = Field(
        False, description="TavilyのAPIキーが設定済みか"
    )
    new_achievements: list[HakoniwaAchievementUnlocked] = Field(
        default_factory=list,
        description="この応答で新しく達成した観察記録(実績)。通知に使う",
    )
    id: str
    name: str
    day: int
    created_at: str | None
    updated_at: str | None
    background_url: str
    image_model: str
    image_model_effective: str
    image_model_default: str = Field(..., description="ユーザー設定の画像モデル")
    image_model_options: list[str]
    transparency: str = Field(
        ..., description="native(V5 の透過生成)/ removal(白背景を表示側で抜く)"
    )
    active_rules: list[str]
    swap_pair: list[str] | None
    rule_cards: list[HakoniwaRuleCard]
    residents: list[HakoniwaResident]
    events: list[HakoniwaEvent]
    areas: list[HakoniwaArea]
    locations: list[HakoniwaLocation] = Field(
        default_factory=list,
        description="出来事の場所(場面の絵の背景)。エリアとエリアの外の場所",
    )
    furniture_catalog: list[HakoniwaFurniture]
    last_digest: dict[str, Any] | None = Field(
        None, description="直近の1日のまとめ(種類と参照。文は表示側で組み立てる)"
    )
    dissonance: HakoniwaDissonance
    pending_reactions: list[HakoniwaPendingReaction] = Field(
        default_factory=list,
        description=(
            "変身・改変のあと、まだ見ていない周りの反応"
            "(POST /reactions/{reaction_id} で 1 件ずつ作る)"
        ),
    )
    story_arcs: list[HakoniwaStoryArc] = Field(
        default_factory=list, description="進行中と、最近閉じた物語の弧"
    )
    combo_look: HakoniwaComboLook | None = Field(
        None, description="見た目の掟が2つ以上重なっているときの複合の姿"
    )
    memo_look: HakoniwaMemoLook | None = Field(
        None,
        description="世界のメモが住民に与える姿(メモが姿を変えていなければ null)",
    )
    memo_look_planned: bool = Field(
        False, description="いまの世界のメモが姿に関わるかを、もう確かめたか"
    )
    memo_fusion: HakoniwaMemoFusion = Field(
        default_factory=lambda: HakoniwaMemoFusion(planned=True),
        description="世界のメモから読み取った融合の組",
    )
    former_residents: list[HakoniwaFormerResident] = Field(
        default_factory=list,
        description="いまは一覧に居ない住民の名前と顔(年代記などの表示用)",
    )
    world_memo: str = Field("", description="世界のメモ")
    player_name: str = Field(
        "", description="住民がプレイヤーを呼ぶときの名前(空なら名前で呼ばない)"
    )
    player_presence: Literal["known", "hidden"] = Field(
        "known", description="住民とあなた(known=顔なじみ / hidden=見えない存在)"
    )
    experiment_theme: HakoniwaThemeInput | None = Field(
        None, description="実験テーマ(テーマ無しは null)"
    )
    intervention: HakoniwaIntervention


class HakoniwaResidentPreview(BaseModel):
    id: str
    name: str
    avatar_url: str | None


class HakoniwaWorldSummary(BaseModel):
    id: str
    name: str
    day: int
    resident_count: int
    event_count: int
    created_at: str | None
    updated_at: str | None
    residents: list[HakoniwaResidentPreview]
    player_presence: Literal["known", "hidden"] = Field(
        "known", description="住民とあなた(一覧の絞り込みに使う)"
    )
    resident_names: list[str] = Field(
        default_factory=list,
        description="住民全員の名前(一覧の住民での絞り込みに使う。顔は先頭の数人だけ)",
    )


class HakoniwaWorldListResponse(BaseModel):
    worlds: list[HakoniwaWorldSummary]


class HakoniwaPreset(BaseModel):
    id: str
    gender: Gender
    name: str
    age: str
    job: str
    personality: str
    avatar_url: str
    dress_avatar_url: str


class HakoniwaCatalogRuleCard(BaseModel):
    id: str
    name: str
    description: str


class HakoniwaCatalogResponse(BaseModel):
    presets: list[HakoniwaPreset]
    rule_cards: list[HakoniwaCatalogRuleCard]
    background_url: str
    image_model_options: list[str]


class HakoniwaReactionLine(BaseModel):
    resident_id: str
    text: str


class HakoniwaRuleReaction(BaseModel):
    """掟を切り替えた直後の住民の反応(年代記には残さない)。"""

    card_id: str
    active: bool
    area: str | None = None
    lines: list[HakoniwaReactionLine]


class HakoniwaDayResponse(BaseModel):
    world: HakoniwaWorldResponse
    new_events: list[HakoniwaEvent]
    digest: dict[str, Any] | None = Field(None, description="その日のまとめ")
    reaction: HakoniwaRuleReaction | None = Field(
        None, description="掟の切り替え直後の反応(掟の切り替えのときだけ)"
    )
    cost_usd: float | None = None


class HakoniwaFurnitureRequest(HakoniwaLanguageRequest):
    area_id: str
    slot: int = Field(..., ge=0)
    furniture_id: str | None = Field(None, description="null で片付ける")


class HakoniwaResidentChangeResponse(BaseModel):
    world: HakoniwaWorldResponse
    resident_id: str


class HakoniwaGreetingResponse(BaseModel):
    resident_id: str
    text: str
    source: str = Field(..., description="llm / template")
    cost_usd: float | None = None


class HakoniwaImageResponse(BaseModel):
    world: HakoniwaWorldResponse
    cost_usd: float | None = None


class HakoniwaMemoLookPlanResponse(BaseModel):
    world: HakoniwaWorldResponse
    changes_look: bool = Field(
        ..., description="世界のメモが住民の姿を変えるか(どちらかの性別だけでも)"
    )
    cost_usd: float | None = None


class HakoniwaEventLookChange(BaseModel):
    resident_id: str
    description: str = Field(..., description="出来事のあとの姿の短い説明")


class HakoniwaEventLookPlanResponse(BaseModel):
    world: HakoniwaWorldResponse
    changes: list[HakoniwaEventLookChange] = Field(
        ..., description="出来事の結果として姿が変わる住民(誰も変わらなければ空)"
    )
    cost_usd: float | None = None


class HakoniwaLookResponse(BaseModel):
    world: HakoniwaWorldResponse
    generated: int = Field(..., description="姿を生成した住民の数")
    failed: int = Field(..., description="生成できなかった住民の数")
    cost_usd: float | None = None


class HakoniwaInterventionRequest(HakoniwaLanguageRequest):
    choice: str = Field(..., description="watch / nudge / rewrite / arc_boost など")


class HakoniwaTouchRequest(HakoniwaLanguageRequest):
    part: Literal["head", "chest", "lower"]


class HakoniwaTouchResponse(BaseModel):
    world: HakoniwaWorldResponse
    resident_id: str
    part: str
    text: str
    source: str = Field(..., description="llm / template")
    mood_delta: int
    cost_usd: float | None = None


class HakoniwaChatRequest(HakoniwaLanguageRequest):
    message: str = Field(..., max_length=HAKONIWA_CHAT_MESSAGE_MAX)
    allow_image: bool = Field(
        True,
        description="変身の指示なら、そのまま画像を生成してよいか(V5 の確認が要るなら false)",
    )
    confirmed_instruction: str | None = Field(
        None, description="確認のあと送り直すときの変身の指示(分類せずに変身する)"
    )
    message_recorded: bool = Field(
        False,
        description=(
            "送り直すとき、この発言と返事がもう会話に残っているか"
            "(真なら発言を二重に残さない)"
        ),
    )


class HakoniwaChatInvite(BaseModel):
    id: str
    kind: Literal["date", "intimate"]
    line: str = Field(..., description="住民の誘いの台詞")
    location: str | None = Field(None, description="誘った先の場所の id(無ければ null)")
    genders: list[Gender] = Field(
        ..., description="誘いを受けるときに選べるプレイヤーの性別"
    )
    status: Literal["open", "accepted", "declined"]
    event_id: str | None = Field(None, description="受けて起きた出来事の id")


class HakoniwaChatEntry(BaseModel):
    role: Literal["player", "resident", "system"]
    text: str
    kind: str | None = Field(
        None,
        description=(
            "alteration / alteration_reaction / greeting(一言) / touch(タッチの反応)"
        ),
    )
    source: str | None = None
    web_search: HakoniwaWebSearch | None = None
    affinity_delta: int | None = Field(
        None, description="この返事で動いたプレイヤーへの好感度(動かなければ無し)"
    )
    invite: HakoniwaChatInvite | None = Field(
        None, description="好感度が高い住民が返事に添えた誘い(デート・エッチ)"
    )


class HakoniwaInviteAcceptRequest(HakoniwaLanguageRequest):
    player_gender: Gender = Field(..., description="誘いを受けるあなたの性別")


class HakoniwaInviteResponse(BaseModel):
    world: HakoniwaWorldResponse
    history: list[HakoniwaChatEntry]
    new_events: list[HakoniwaEvent] = Field(
        default_factory=list, description="誘いを受けて年代記に積んだ出来事"
    )
    cost_usd: float | None = None


class HakoniwaChatAlteration(BaseModel):
    action: str = Field(..., description="transform / clear / none")
    instruction: str
    executed: bool
    needs_confirmation: bool = Field(
        ..., description="画像の生成の前に確認が要るので、まだ実行していない"
    )


class HakoniwaChatResponse(BaseModel):
    world: HakoniwaWorldResponse | None = Field(
        None, description="確認待ちで何も変えていないときは null"
    )
    reply: HakoniwaChatEntry | None
    history: list[HakoniwaChatEntry]
    alteration: HakoniwaChatAlteration
    new_events: list[HakoniwaEvent] = Field(
        default_factory=list, description="会話からの変身で年代記に積んだ出来事"
    )
    cost_usd: float | None = None


class HakoniwaFusionResponse(BaseModel):
    world: HakoniwaWorldResponse
    new_events: list[HakoniwaEvent]
    resident_id: str = Field(..., description="融合した住民の id")
    image_failed: bool = Field(
        False, description="立ち絵を作れなかった(融合は反映済み。あとで描き直せる)"
    )
    cost_usd: float | None = None


class HakoniwaFusionReleaseRequest(HakoniwaLanguageRequest):
    to_originals: bool = Field(
        False,
        description=(
            "false=1段だけ解く(融合する直前の住民が戻る) / "
            "true=重ねた融合をすべて解き、融合していない元の住民まで全員戻す"
        ),
    )


class HakoniwaFusionReleaseResponse(BaseModel):
    world: HakoniwaWorldResponse
    new_events: list[HakoniwaEvent]
    resident_ids: list[str] = Field(..., description="戻った住民の id")


class HakoniwaReactionResponse(BaseModel):
    """「反応を見る」の結果。会話の中での変身なら、反応を足した会話の履歴も返す。"""

    world: HakoniwaWorldResponse
    new_events: list[HakoniwaEvent]
    resident_id: str
    history: list[HakoniwaChatEntry] | None = Field(
        None, description="会話の中での変身のときの、反応を足した会話の履歴"
    )
    cost_usd: float | None = None


class HakoniwaChatHistoryResponse(BaseModel):
    resident_id: str
    history: list[HakoniwaChatEntry]
