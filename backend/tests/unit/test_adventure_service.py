import json
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import delete, select

from gateway.consts.adventure_romance import (
    ROMANCE_AFFECTION_START,
    ROMANCE_ALTER_DAYS_MAX,
    ROMANCE_INITIAL_MONEY,
)
from gateway.consts.adventure_turns import (
    ADVENTURE_ALTER_TURNS_MAX,
    ADVENTURE_TURNS_DEFAULT,
    ADVENTURE_TURNS_MAX,
    ADVENTURE_TURNS_MIN,
)
from gateway.databases.models import (
    AdventureRun,
    AdventureTurn,
    History,
    Session,
    User,
)
from gateway.services import adventure_service as adventure_module
from gateway.services import nanogpt_config
from gateway.services import novelai_generation_guard as generation_guard
from gateway.services.adventure_romance import (
    apply_romance_outcome,
    clamp_romance_max_turns,
)
from gateway.services.adventure_service import (
    PRESETS,
    SCENARIO_TEMPLATES,
    AdventureChoice,
    AdventureDirectorOutput,
    AdventureError,
    AdventureImagePromptOutput,
    AdventureResolutionOutput,
    AdventureRomanceResolutionOutput,
    AdventureService,
    AdventureVisualOutput,
    AdventureVisualState,
    _appearance_diverged,
    _apply_time_limit_alteration,
    _apply_visual_style_to_state,
    _authored_scene_tags,
    _character_reference_strength,
    _choice_label_key,
    _compose_scene_base_tags,
    _default_ending_title,
    _equipment_clothing_state_tags,
    _equipment_negative_tags,
    _equipment_score_choices,
    _equipment_wear_choice_label,
    _identity_tags_only,
    _last_equipment_action,
    _lean_state_for_llm,
    _merge_scene_tags,
    _normalize_reality_rules,
    _partner_appearance_diverged,
    _previous_choice_labels,
    _progressive_reality_rules,
    _resolve_outfit_choice,
    _romance_partner_scene_reference,
    _romance_replay_player_selection,
    _romance_template_player_appearance,
    _run_setup_inputs,
    _sanitize_choices,
    _strip_clothing_tags_for_equipment_scenario,
    _template_visual_style,
    _wardrobe_context,
    clamp_generated_max_turns,
)
from gateway.services.session import DEFAULT_USER_ID
from gateway.settings.config import settings as app_settings


@pytest.fixture(autouse=True)
def _novelai_providers(monkeypatch):
    """本ファイルの既存テストはNovelAI経路を前提に書かれている。

    Adventureはグローバルのprovider設定に従うようになったため、
    既定(selfhost)のままだと別経路へ分岐してしまう。novelaiへ固定し、
    他プロバイダーの経路は個別テストで明示的に切り替える。
    """
    monkeypatch.setattr(app_settings, "image_provider", "novelai")
    monkeypatch.setattr(app_settings, "feeling_provider", "novelai")
    # 既存テストは手番・開幕で絵を続けて描き、文章も何回か生成する動き(設定
    # 「NovelAI でも以前の動きを使う」が ON のとき)を前提にしている。
    # 1 枚ずつ描く動き・文章を 1 回にまとめる動きは個別テストで確かめる。
    # 配布するものではこの設定を選べないので、選べる作りにしたうえで ON にする
    monkeypatch.setattr(generation_guard, "NOVELAI_PREVIOUS_BEHAVIOR_AVAILABLE", True)
    monkeypatch.setattr(generation_guard, "_auto_generation", True)
    monkeypatch.setattr(adventure_module, "drawing_needs_click", lambda *_args: False)


class FakeDatabase:
    """async_session_factory の代替。登録した ORM オブジェクトを get() で返すだけの疑似セッション。

    ``records`` のキーは ``(model, record_id)``。``record_id`` が ``None`` の登録は
    その model の任意の id に一致する (完全一致の登録を優先する)。
    """

    def __init__(
        self,
        records: dict[tuple[type, str | None], object] | None = None,
        *,
        commits: list[str] | None = None,
        execute_result: object = None,
    ) -> None:
        self._records = dict(records or {})
        self._commits = commits
        self._execute_result = execute_result

    async def __aenter__(self):
        return self

    async def __aexit__(self, _exc_type, _exc, _traceback):
        return None

    async def get(self, model, record_id):
        if (model, record_id) in self._records:
            return self._records[(model, record_id)]
        return self._records.get((model, None))

    async def scalar(self, _statement):
        return None

    async def execute(self, _statement):
        return self._execute_result

    def add(self, _record):
        return None

    async def commit(self):
        if self._commits is not None:
            self._commits.append("commit")

    async def refresh(self, _record):
        return None


def fake_database_factory(
    records: dict[tuple[type, str | None], object] | None = None,
    *,
    commits: list[str] | None = None,
    execute_result: object = None,
):
    """``async_session_factory`` の差し替えに渡す引数なしファクトリを返す。"""
    return lambda: FakeDatabase(records, commits=commits, execute_result=execute_result)


def make_image_prompt_content(*, with_guard: bool = False) -> str:
    return __import__("json").dumps(
        {
            "scene_tags": "luxury building entrance, night, warm lighting",
            "player_tags": "mature woman, navy evening dress, elegant",
            "npc_tags": ["middle-aged man, security guard uniform, white gloves"]
            if with_guard
            else [],
        }
    )


def make_romance_image_prompt_content(*, with_partner: bool) -> str:
    return json.dumps(
        {
            "scene_tags": "night club interior, dim lighting",
            "player_tags": "young man, white t-shirt",
            "npc_tags": ["succubus dancer, revealing stage outfit"]
            if with_partner
            else [],
        }
    )


def make_romance_scene_state(partner_path) -> str:
    return json.dumps(
        {
            "use_precise_reference": True,
            "partner_image_path": str(partner_path),
            "sim": {"partner_name": "リリス"},
            "visual_state": {
                "location": "ナイトクラブ",
                "appearance": "黒髪の青年",
                "clothing": "白いTシャツ",
                "surroundings": "会員制クラブのバー",
                "main_characters": [
                    {
                        "name": "リリス",
                        "description": "サキュバスのダンサー",
                        "clothing": "ステージ衣装",
                    }
                ],
            },
        },
        ensure_ascii=False,
    )


def make_output(
    *,
    completed: list[str],
    location: str = "hall",
    clothing: str = "",
    ending: str = "continue",
) -> AdventureDirectorOutput:
    return AdventureDirectorOutput(
        narrative="状況が進展した。",
        choices=[
            AdventureChoice(id="a", label="調べる"),
            AdventureChoice(id="b", label="話す"),
            AdventureChoice(id="c", label="移動する"),
        ],
        discovered_clues=["招待状"],
        completed_milestones=completed,
        visual_state=AdventureVisualState(
            location=location,
            appearance="開始時の姿",
            clothing=clothing,
            main_characters=["案内人"],
        ),
        ending_status=ending,
    )


def make_run(*, turn_count: int = 0, max_turns: int = 8) -> SimpleNamespace:
    milestones = PRESETS["infiltration"]["milestones"]
    return SimpleNamespace(
        preset="infiltration",
        state_json=(
            '{"milestones": '
            + __import__("json").dumps(milestones, ensure_ascii=False)
            + ', "completed_milestones": [], "clues": [], '
            '"visual_state": {"location": "entrance", '
            '"appearance": "開始時の姿", "main_characters": []}}'
        ),
        max_turns=max_turns,
        turn_count=turn_count,
    )


def make_romance_run(*, turn_count: int = 0, max_turns: int = 14) -> SimpleNamespace:
    state = {
        "milestones": PRESETS["romance"]["milestones"],
        "completed_milestones": [],
        "clues": [],
        "visual_state": {
            "location": "campus",
            "appearance": "開始時の姿",
            "main_characters": [],
        },
        "sim": {
            "total_days": max_turns // 2,
            "affection": 10,
            "money": 5000,
            "partner_name": "美咲",
            "job": {"name": "カフェ", "wage": 3000},
            "gift_catalog": [],
            "hidden_preferences": {
                "liked_gift_ids": [],
                "disliked_gift_ids": [],
                "likes_hint": "",
                "dislikes_hint": "",
            },
            "given_gifts": [],
            "confessed": False,
        },
    }
    return SimpleNamespace(
        preset="romance",
        state_json=__import__("json").dumps(state, ensure_ascii=False),
        max_turns=max_turns,
        turn_count=turn_count,
    )


def test_all_milestones_force_success() -> None:
    service = AdventureService()
    milestone_ids = [item["id"] for item in PRESETS["infiltration"]["milestones"]]

    state, status, visual_changed, clothing_changed = service._merge_output(
        make_run(), make_output(completed=milestone_ids), 3
    )

    assert status == "success"
    assert state["completed_milestones"] == sorted(milestone_ids)
    assert visual_changed is True
    assert clothing_changed is False


def test_turn_limit_uses_partial_and_failure_endings() -> None:
    service = AdventureService()
    partial_state, partial_status, _, _ = service._merge_output(
        make_run(turn_count=7), make_output(completed=["gain_access"]), 8
    )
    _, failure_status, _, _ = service._merge_output(
        make_run(turn_count=7), make_output(completed=[]), 8
    )

    assert partial_status == "partial"
    assert partial_state["ending_summary"] == "状況が進展した。"
    assert failure_status == "failure"


def test_explicit_failure_ends_before_turn_limit() -> None:
    service = AdventureService()
    output = make_output(completed=[], ending="failure")
    output.ending_summary = "重大な違反により任務を続行できなくなった。"

    state, status, _, _ = service._merge_output(make_run(), output, 2)

    assert status == "failure"
    assert state["ending_summary"] == output.ending_summary


def test_bgm_validator_keeps_known_keys_and_degrades_unknown() -> None:
    """不正な bgm は検証エラー(修復リトライ)へ落とさず None(据え置き)にする。"""
    choices = json.dumps(
        [
            {"id": "a", "label": "調べる"},
            {"id": "b", "label": "話す"},
            {"id": "c", "label": "移動する"},
        ],
        ensure_ascii=False,
    )

    valid = AdventureResolutionOutput.model_validate_json(
        '{"choices": ' + choices + ', "bgm": " ROYAL "}'
    )
    assert valid.bgm == "royal"

    # ファイル名など許可リスト外の値は None(据え置き)へ劣化する
    unknown = AdventureResolutionOutput.model_validate_json(
        '{"choices": ' + choices + ', "bgm": "scene04_royal.ogg"}'
    )
    assert unknown.bgm is None

    missing = AdventureResolutionOutput.model_validate_json(
        '{"choices": ' + choices + "}"
    )
    assert missing.bgm is None


def test_bgm_reason_validator_degrades_instead_of_raising() -> None:
    """選曲理由は長すぎても非文字列でも検証エラーへ落とさない。"""
    choices = json.dumps(
        [
            {"id": "a", "label": "調べる"},
            {"id": "b", "label": "話す"},
            {"id": "c", "label": "移動する"},
        ],
        ensure_ascii=False,
    )

    valid = AdventureResolutionOutput.model_validate_json(
        '{"choices": ' + choices + ', "bgm": "bar", "bgm_reason": " 酒場の場面のため "}'
    )
    assert valid.bgm_reason == "酒場の場面のため"

    overlong = AdventureResolutionOutput.model_validate(
        {"choices": json.loads(choices), "bgm": "bar", "bgm_reason": "あ" * 300}
    )
    assert overlong.bgm_reason is not None
    assert len(overlong.bgm_reason) == 200

    non_string = AdventureResolutionOutput.model_validate(
        {"choices": json.loads(choices), "bgm": "bar", "bgm_reason": 123}
    )
    assert non_string.bgm_reason is None

    missing = AdventureResolutionOutput.model_validate(
        {"choices": json.loads(choices), "bgm": "bar"}
    )
    assert missing.bgm_reason is None


def test_merge_output_writes_bgm_and_keeps_previous_when_missing() -> None:
    service = AdventureService()
    output = make_output(completed=[])
    output.bgm = "bar"
    output.bgm_reason = "酒場での会話が続くため"

    state, _, _, _ = service._merge_output(make_run(), output, 1)
    assert state["bgm"] == "bar"
    assert state["bgm_reason"] == "酒場での会話が続くため"

    # 据え置きターン(bgm=None)ではキーと理由をペアで維持する
    followup = make_output(completed=[])
    assert followup.bgm is None
    state, _, _, _ = service._merge_output(
        make_run(), followup, 2, state_override=state
    )
    assert state["bgm"] == "bar"
    assert state["bgm_reason"] == "酒場での会話が続くため"

    # キー更新時は理由も同時に書き換わる(理由欠落なら None で上書き)
    changed = make_output(completed=[])
    changed.bgm = "daily"
    state, _, _, _ = service._merge_output(make_run(), changed, 3, state_override=state)
    assert state["bgm"] == "daily"
    assert state["bgm_reason"] is None


def test_turn_prompts_carry_bgm_policy() -> None:
    service = AdventureService()

    resolution_prompt = service._resolution_system_prompt("ja")
    assert '"bgm"' in resolution_prompt
    assert '"bgm_reason"' in resolution_prompt
    assert "current_bgm" in resolution_prompt
    assert "private_action" in resolution_prompt
    # 序盤の小イベントを important_event 扱いしないための好感度参照ルール
    assert "state.sim.affection" in resolution_prompt

    director_prompt = service._director_system_prompt("ja")
    assert '"bgm"' in director_prompt
    assert '"bgm_reason"' in director_prompt
    assert "private_action" in director_prompt
    assert "state.sim.affection" in director_prompt


def test_disguise_preset_uses_identity_without_inherited_memory() -> None:
    preset = PRESETS["disguise"]

    assert "開始時点ですでに特定人物の姿へ変身している" in preset["guidance"]
    assert "開始スナップショットと完全に同一" in preset["guidance"]
    assert "髪色、髪型、目の色、体格" in preset["guidance"]
    assert "記憶" in preset["guidance"]
    assert "観察" in preset["guidance"]
    assert preset["milestones"][0]["id"] == "learn_identity"

    system_prompt = AdventureService()._director_system_prompt("ja")
    assert "another person's memories" in system_prompt
    assert "immutable identity signature" in system_prompt
    assert "hair color, hair length, hairstyle" in system_prompt


def test_turn_output_cannot_replace_locked_starting_appearance() -> None:
    service = AdventureService()
    run = make_run()
    state = __import__("json").loads(run.state_json)
    state["appearance_lock"] = "1girl, short black hair, black eyes"
    run.state_json = __import__("json").dumps(state, ensure_ascii=False)
    output = make_output(completed=[])
    output.visual_state.appearance = "blonde hair, long hair, blue eyes"

    merged, _, _, _ = service._merge_output(run, output, 1)

    assert merged["visual_state"]["appearance"] == (
        "1girl, short black hair, black eyes"
    )
    assert output.visual_state.appearance == "1girl, short black hair, black eyes"


def test_romance_preset_defines_dating_milestones() -> None:
    preset = PRESETS["romance"]
    assert [item["id"] for item in preset["milestones"]] == [
        "become_friends",
        "mutual_interest",
        "mutual_love",
        "start_dating",
    ]
    assert "romance_resolution" in preset["guidance"]
    # 1回の入力=半日分の場面という粒度の説明
    assert "半日" in preset["guidance"]
    assert "朝〜夕方" in preset["guidance"]
    assert "夕方〜就寝前" in preset["guidance"]


def test_romance_prompts_carry_romance_guidance_only_when_enabled() -> None:
    service = AdventureService()
    narrative_prompt = service._narrative_system_prompt("ja", romance=True)
    assert "romance simulation" in narrative_prompt
    # スナップショットの人物は攻略対象であり、主人公とは別人として扱う
    assert "partner" in narrative_prompt
    assert "never the player" in narrative_prompt
    assert "romance simulation" not in service._narrative_system_prompt("ja")
    romance_resolution_prompt = service._resolution_system_prompt("ja", romance=True)
    assert "affection_set" in romance_resolution_prompt
    assert "affection_set" not in service._resolution_system_prompt("ja")
    # 会話の採点基準と、交際宣言の機械可読フィールド
    assert "rubric" in romance_resolution_prompt
    assert "start_dating" in romance_resolution_prompt
    # 専用ボタン(バイト/ギフト/属性付与/告白)と重複する選択肢の抑止
    assert "never duplicate the dedicated action buttons" in romance_resolution_prompt
    assert "never duplicate the dedicated action buttons" in narrative_prompt
    # 1ターン=半日の粒度指示は romance 有効時だけ載る
    assert "half-day slot" in narrative_prompt
    assert "half-day slot" not in service._narrative_system_prompt("ja")
    assert "next_slot" in romance_resolution_prompt
    assert "next_slot" not in service._resolution_system_prompt("ja")
    romance_visual_prompt = service._visual_system_prompt("ja", romance=True)
    assert "partner is an NPC" in romance_visual_prompt
    assert "partner is an NPC" not in service._visual_system_prompt("ja")
    # 主人公が別性別で描かれないよう、player_tags へ性別トークンの復唱を要求する
    assert "sex tokens" in romance_visual_prompt


def test_romance_template_player_appearance_adds_gender_tags() -> None:
    boy = SimpleNamespace(
        base_tags="short black hair, black eyes, white t-shirt, black shorts",
        description="普通の男の子。",
        gender="man",
    )
    girl = SimpleNamespace(
        base_tags="brown hair, medium hair, shorts",
        description="",
        gender="woman",
    )
    already_tagged = SimpleNamespace(
        base_tags="1girl, twin tails",
        description="",
        gender="man",
    )
    unknown_gender = SimpleNamespace(
        base_tags="silver hair",
        description="",
        gender="",
    )

    assert _romance_template_player_appearance(boy) == (
        "male, 1boy, short black hair, black eyes, white t-shirt, black shorts"
    )
    assert _romance_template_player_appearance(girl) == (
        "female, 1girl, brown hair, medium hair, shorts"
    )
    # 既に性別トークンを含む場合は二重に足さない
    assert _romance_template_player_appearance(already_tagged) == "1girl, twin tails"
    assert _romance_template_player_appearance(unknown_gender) == "silver hair"


def test_romance_overrides_llm_milestone_and_ending_claims() -> None:
    service = AdventureService()
    run = make_romance_run()
    state = __import__("json").loads(run.state_json)
    # LLM が架空の達成と即クリアを申告しても Python 算出値で置き換える
    output = make_output(completed=["start_dating"], ending="success")
    apply_romance_outcome(
        state,
        output,
        {"kind": "talk", "money_delta": 0, "affection_delta": 0},
        SimpleNamespace(
            affection_delta=2,
            affection_set=100,
            updated_liked_gift_ids=[],
            updated_disliked_gift_ids=[],
        ),
    )
    merged, status, _, _ = service._merge_output(run, output, 1, state_override=state)

    assert merged["sim"]["affection"] == 12
    assert merged["completed_milestones"] == []
    assert status == "continue"


def test_romance_confession_success_ends_run_with_all_milestones() -> None:
    run = make_romance_run(turn_count=5)
    state = __import__("json").loads(run.state_json)
    state["sim"]["affection"] = 80
    output = make_output(completed=[])
    apply_romance_outcome(
        state,
        output,
        {"kind": "confess", "success": True, "money_delta": 0, "affection_delta": 0},
        None,
    )
    merged, status, _, _ = AdventureService()._merge_output(
        run, output, 6, state_override=state
    )

    assert status == "success"
    assert merged["sim"]["confessed"] is True
    assert set(merged["completed_milestones"]) == {
        "become_friends",
        "mutual_interest",
        "mutual_love",
        "start_dating",
    }


def test_romance_turn_limit_ends_partial_with_romance_titles() -> None:
    run = make_romance_run(turn_count=13)
    state = __import__("json").loads(run.state_json)
    state["sim"]["affection"] = 30
    output = make_output(completed=[])
    apply_romance_outcome(
        state,
        output,
        {"kind": "talk", "money_delta": 0, "affection_delta": 0},
        SimpleNamespace(
            affection_delta=0,
            affection_set=None,
            updated_liked_gift_ids=[],
            updated_disliked_gift_ids=[],
        ),
    )
    _, status, _, _ = AdventureService()._merge_output(
        run, output, 14, state_override=state
    )

    assert status == "partial"
    assert _default_ending_title("romance", "success") == "交際成立"
    assert _default_ending_title("romance", "partial") == "想いは届きかけた"
    assert _default_ending_title("romance", "failure") == "恋は実らなかった"
    assert _default_ending_title("infiltration", "failure") == "ミッション失敗"


@pytest.mark.asyncio
@pytest.mark.parametrize("preset", list(PRESETS))
async def test_generate_setup_uses_selected_mission_preset(
    monkeypatch, tmp_path, preset
) -> None:
    service = AdventureService()
    generated = AsyncMock(
        return_value=SimpleNamespace(
            content=__import__("json").dumps(
                {
                    "setting": "閉館後の企業資料館",
                    "objective": "8手以内に保管庫から青い契約書を確保して正門を出る",
                    "constraints": ["警備員が巡回している", "社員証は使用できない"],
                },
                ensure_ascii=False,
            )
        )
    )
    monkeypatch.setattr(
        service,
        "_build_snapshot",
        AsyncMock(
            return_value=(
                {"attributes": ["変身後の姿"], "character_name": "水瀬ユウヤ"},
                tmp_path / "source.png",
                "変身後の姿",
                False,
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"language": "ja", "novelai_text_model": "glm-4-6"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text", generated
    )

    setup = await service.generate_setup(
        source_session_id="session-1", source_history_id=None, preset=preset
    )

    prompt = __import__("json").loads(generated.await_args.args[1])
    assert prompt["preset"] == preset
    if preset == "romance":
        # 変身前の主人公名(character_name)を攻略対象の名前として流用させない
        assert "character_name" not in prompt["source_snapshot"]
    else:
        assert prompt["source_snapshot"]["character_name"] == "水瀬ユウヤ"
    assert (
        prompt["mission_definition"]["default_objective"]
        == PRESETS[preset]["objective"]
    )
    assert setup["objective"] == "8手以内に保管庫から青い契約書を確保して正門を出る"
    assert len(setup["constraints"]) == 2
    assert "observable end condition" in service._setup_system_prompt("ja")
    # romance は日数×2 の偶数ターンへ丸めるため既定 15 は 14 になる
    expected_budget = (
        clamp_romance_max_turns(ADVENTURE_TURNS_DEFAULT)
        if preset == "romance"
        else ADVENTURE_TURNS_DEFAULT
    )
    assert prompt["max_turns"] == expected_budget


@pytest.mark.asyncio
async def test_generate_setup_passes_requested_turn_budget(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    generated = AsyncMock(
        return_value=SimpleNamespace(
            content=__import__("json").dumps(
                {
                    "setting": "閉館後の企業資料館",
                    "objective": "25手以内に保管庫から青い契約書を確保して正門を出る",
                    "constraints": ["警備員が巡回している"],
                },
                ensure_ascii=False,
            )
        )
    )
    monkeypatch.setattr(
        service,
        "_build_snapshot",
        AsyncMock(
            return_value=(
                {"attributes": ["変身後の姿"]},
                tmp_path / "source.png",
                "変身後の姿",
                False,
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"language": "ja", "novelai_text_model": "glm-4-6"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text", generated
    )

    await service.generate_setup(
        source_session_id="session-1",
        source_history_id=None,
        preset="infiltration",
        max_turns=25,
    )

    prompt = __import__("json").loads(generated.await_args.args[1])
    system_prompt = generated.await_args.args[0]
    assert prompt["max_turns"] == 25
    assert "a 25-turn objective-based adventure game" in system_prompt
    assert "within 25 turns" in system_prompt
    assert "eight" not in system_prompt


def test_generated_turn_budget_is_clamped_to_supported_range() -> None:
    assert clamp_generated_max_turns(99) == ADVENTURE_TURNS_MAX
    assert clamp_generated_max_turns(1) == ADVENTURE_TURNS_MIN
    assert clamp_generated_max_turns(ADVENTURE_TURNS_DEFAULT) == ADVENTURE_TURNS_DEFAULT


@pytest.mark.asyncio
async def test_authored_template_list_uses_current_language(monkeypatch) -> None:
    service = AdventureService()
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"language": "ja"}),
    )

    templates = await service.list_templates()

    template_definition = SCENARIO_TEMPLATES["princess_locked_room"]
    assert template_definition["start_state"] == {
        "clothing": "none",
        "allow_clothing_changes": True,
        "appearance_policy": "preserve_until_rule_event",
    }
    assert template_definition["rule"]["type"] == "equipment_score"
    assert (
        next(
            item["labels"]["ja"]
            for item in template_definition["rule"]["items"]
            if item["id"] == "dress"
        )
        == "エレガントなプリンセスドレス"
    )

    assert templates == [
        {
            "id": "princess_locked_room",
            "preset": "escape",
            "title": "女装してプリンセスにならないと出られない部屋",
            "synopsis": SCENARIO_TEMPLATES["princess_locked_room"]["synopsis"]["ja"],
            "setting": SCENARIO_TEMPLATES["princess_locked_room"]["setting"]["ja"],
            "objective": SCENARIO_TEMPLATES["princess_locked_room"]["objective"]["ja"],
            "constraints": SCENARIO_TEMPLATES["princess_locked_room"]["constraints"][
                "ja"
            ],
            "max_turns": SCENARIO_TEMPLATES["princess_locked_room"]["max_turns"],
            "content_rating": "mature",
        }
    ]


def test_princess_room_template_defines_luxurious_visual_style() -> None:
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    visual_style = _template_visual_style(template)

    assert visual_style is not None
    assert "豪邸" in template["setting"]["ja"]
    assert "密室" not in template["setting"]["ja"]
    assert "luxurious mansion dressing room" in template["setting"]["en"].lower()
    assert visual_style["location"]["ja"] == "豪邸の豪華な衣装部屋"
    assert "chandelier" in visual_style["scene_tags"].lower()
    assert "ball gown" in visual_style["scene_tags"].lower()
    assert "basement" not in visual_style["scene_tags"].lower()
    assert "locker" not in visual_style["scene_tags"].lower()
    assert "luxurious palace dressing room" in _authored_scene_tags(template=template)


def test_merge_scene_tags_prefers_authored_base() -> None:
    authored = "luxurious palace dressing room, crystal chandelier"
    generated = "dim cold room, fluorescent lights"
    merged = _merge_scene_tags(authored, generated)

    assert merged.startswith(authored)
    assert "dim cold room" in merged
    assert _merge_scene_tags(authored, authored + ", open door") == (
        authored + ", open door"
    )


def test_apply_visual_style_overrides_location_and_surroundings() -> None:
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    visual_state = AdventureVisualState(
        location="寒い密室",
        appearance="1girl",
        surroundings="コンクリートの壁",
    )

    _apply_visual_style_to_state(visual_state, _template_visual_style(template), "ja")

    assert visual_state.location == "豪邸の豪華な衣装部屋"
    assert "シャンデリア" in visual_state.surroundings
    assert "ドレス" in visual_state.surroundings


def test_enforce_template_visual_corrects_only_drab_rooms() -> None:
    service = AdventureService()
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    state = {
        "appearance_lock": "1girl, short black hair, black eyes",
        "template_state": {"worn_items": ["panties", "bra"], "transformed": False},
    }
    drab = AdventureVisualState(
        location="地下室",
        appearance="1girl",
        clothing="",
        surroundings="暗い倉庫",
    )
    service._enforce_template_visual(
        template,
        state,
        drab,
        {
            "worn_items": ["panties", "bra"],
            "event": "almost_complete",
        },
        "ja",
    )
    assert drab.location == "豪邸の豪華な衣装部屋"
    assert "シャンデリア" in drab.surroundings

    kept = AdventureVisualState(
        location="衣装部屋の全身鏡の前",
        appearance="1girl",
        clothing="",
        surroundings="きらびやかなドレスが左右に並ぶ",
    )
    service._enforce_template_visual(
        template,
        state,
        kept,
        {
            "worn_items": ["panties", "bra"],
            "event": "almost_complete",
        },
        "ja",
    )
    assert kept.location == "衣装部屋の全身鏡の前"
    assert kept.surroundings == "きらびやかなドレスが左右に並ぶ"


def test_lean_state_for_llm_strips_image_fields() -> None:
    from gateway.services.adventure_service import _lean_state_for_llm

    lean = _lean_state_for_llm(
        {
            "setting": "豪邸",
            "authored_scene_tags": "luxurious palace dressing room",
            "last_image_prompt": {"scene_tags": "x"},
            "opening_image_path": "/tmp/a.png",
            "partner_portrait_status": "scene_unchanged",
            "visual_state": {"location": "部屋"},
            "identity_tags": "1girl, blonde hair",
            "partner_identity_tags": "1boy, black hair",
            "image_seed": 1234,
        }
    )
    assert "setting" in lean
    assert "visual_state" in lean
    assert "authored_scene_tags" not in lean
    assert "last_image_prompt" not in lean
    assert "opening_image_path" not in lean
    assert "partner_portrait_status" not in lean
    # 同一性タグ署名と画像シードは画像用の内部値で、物語生成には見せない
    assert "identity_tags" not in lean
    assert "partner_identity_tags" not in lean
    assert "image_seed" not in lean


def test_detect_reality_declaration_accepts_player_notation() -> None:
    from gateway.services.adventure_service import _detect_reality_declaration

    rule = _detect_reality_declaration(
        "現実改変：僕のあらゆる行動（わいせつ行為も含む）は、"
        "あらゆる人に疑問に思われなくなる"
    )
    assert (
        rule
        == [
            "現実改変",
            "僕のあらゆる行動（わいせつ行為も含む）は、あらゆる人に疑問に思われなくなる",
        ][1]
    )
    assert _detect_reality_declaration("[現実改変] 誰も咎めない") == "誰も咎めない"
    assert _detect_reality_declaration("reality: nobody objects") == "nobody objects"


def test_detect_reality_declaration_ignores_plain_actions() -> None:
    from gateway.services.adventure_service import _detect_reality_declaration

    assert _detect_reality_declaration("受付を観察する") is None
    assert _detect_reality_declaration("現実改変について尋ねる") is None
    assert _detect_reality_declaration("現実改変：   ") is None
    assert _detect_reality_declaration("") is None


def test_append_reality_rule_dedupes_and_caps() -> None:
    from gateway.services.adventure_service import (
        _MAX_REALITY_RULES,
        _append_reality_rule,
    )

    state: dict[str, object] = {}
    _append_reality_rule(state, "誰も咎めない")
    _append_reality_rule(state, "誰も咎めない")
    assert state["reality_rules"] == ["誰も咎めない"]

    for index in range(_MAX_REALITY_RULES + 3):
        _append_reality_rule(state, f"ルール{index}")
    rules = state["reality_rules"]
    assert isinstance(rules, list)
    assert len(rules) == _MAX_REALITY_RULES
    assert "誰も咎めない" not in rules
    assert rules[-1] == f"ルール{_MAX_REALITY_RULES + 2}"

    # 宣言経路も管理経路と同じ正規化を通ること
    fresh: dict[str, object] = {}
    _append_reality_rule(fresh, "  空白は   畳まれる ")
    assert fresh["reality_rules"] == ["空白は 畳まれる"]


def test_turn_judgement_prompts_carry_reality_rule_policy() -> None:
    service = AdventureService()

    prompts = (
        service._director_system_prompt("ja"),
        service._narrative_system_prompt("ja"),
        service._resolution_system_prompt("ja"),
    )
    for prompt in prompts:
        assert "reality_rules" in prompt
        # ルールが覆う行動だけでBadEndにしない、という判定方針が載っていること
        assert "must never by itself set ending_status to failure" in prompt


def _narration_prompts(service: AdventureService, **kwargs: str) -> tuple[str, ...]:
    return (
        service._director_system_prompt("ja", **kwargs),
        service._narrative_system_prompt("ja", **kwargs),
        service._resolution_system_prompt("ja", **kwargs),
    )


def test_narration_voice_defaults_to_second_person() -> None:
    service = AdventureService()
    for prompt in _narration_prompts(service):
        assert "NARRATION VOICE:" in prompt
        assert "in the second person" in prompt


@pytest.mark.parametrize(
    ("voice", "marker"),
    [
        ("second_person", "in the second person"),
        ("third_person", "in the third person"),
        ("first_person", "in the first person"),
    ],
)
def test_narration_voice_switches_grammatical_person(voice: str, marker: str) -> None:
    service = AdventureService()
    for prompt in _narration_prompts(service, narration_voice=voice):
        assert marker in prompt


def test_first_person_narration_pins_the_configured_pronoun() -> None:
    service = AdventureService()
    for prompt in _narration_prompts(
        service, narration_voice="first_person", narration_pronoun="俺"
    ):
        assert "「俺」" in prompt
        assert "never substituting a different first-person pronoun" in prompt


def test_unknown_narration_voice_falls_back_to_second_person() -> None:
    service = AdventureService()
    assert "in the second person" in service._narrative_system_prompt(
        "ja", narration_voice="bogus"
    )


def test_narration_voice_keeps_agency_guard_in_every_mode() -> None:
    """人称を変えても同意・主体性のガードを弱めないこと。"""
    service = AdventureService()
    for voice in ("second_person", "third_person", "first_person"):
        for prompt in _narration_prompts(service, narration_voice=voice):
            assert "consent" in prompt
            assert "any voluntary action that the" in prompt


def test_resolution_prompt_keeps_choice_labels_voice_free() -> None:
    service = AdventureService()
    prompt = service._resolution_system_prompt("ja", narration_voice="first_person")
    assert "choices[].label must remain a short neutral action phrase" in prompt


@pytest.mark.parametrize(
    ("voice", "pronoun", "expected"),
    [
        ("second_person", "僕", "君は赤いドレスを着用した。"),
        ("first_person", "俺", "俺は赤いドレスを着用した。"),
        # 変身で性別が変わりうるため三人称では主語を補わない
        ("third_person", "僕", "赤いドレスを着用した。"),
    ],
)
def test_clothing_narrative_suffix_follows_narration_voice(
    voice: str, pronoun: str, expected: str
) -> None:
    service = AdventureService()
    suffix = service._clothing_narrative_suffix(
        "赤いドレス",
        "",
        "ja",
        narration_voice=voice,
        narration_pronoun=pronoun,
    )
    assert suffix == expected


def test_speech_style_defaults_to_polite_and_reaches_narrative_prompts() -> None:
    """口調は物語を書く2経路にだけ載せ、選択肢を作る判定側には載せない。"""
    from gateway.services.adventure_service import _speech_style_instruction

    service = AdventureService()
    rule = _speech_style_instruction(None, None)
    assert "SPEECH REGISTER:" in rule
    assert "です/ます" in rule
    for prompt in (
        service._director_system_prompt("ja", speech_rule=rule),
        service._narrative_system_prompt("ja", speech_rule=rule),
    ):
        assert "SPEECH REGISTER:" in prompt
    assert "SPEECH REGISTER:" not in service._resolution_system_prompt("ja")


@pytest.mark.parametrize(
    ("style", "marker"),
    [
        ("polite", "speaks politely to everyone"),
        ("casual", "speaks casually and familiarly"),
        ("formal", "deferential, formal Japanese"),
    ],
)
def test_speech_style_switches_register(style: str, marker: str) -> None:
    from gateway.services.adventure_service import _speech_style_instruction

    assert marker in _speech_style_instruction(style, "")


def test_custom_speech_style_uses_the_written_text() -> None:
    from gateway.services.adventure_service import _speech_style_instruction

    rule = _speech_style_instruction("custom", "武士のような古風な口調")
    assert "「武士のような古風な口調」" in rule


def test_custom_speech_style_falls_back_to_polite_when_blank() -> None:
    from gateway.services.adventure_service import _speech_style_instruction

    assert "speaks politely to everyone" in _speech_style_instruction("custom", "   ")


def test_unknown_speech_style_falls_back_to_polite() -> None:
    from gateway.services.adventure_service import normalize_speech_style

    assert normalize_speech_style("bogus") == "polite"
    assert normalize_speech_style(None) == "polite"


def test_partner_speech_style_is_restated_and_pinned_to_the_partner() -> None:
    """攻略対象の口調は主人公の口調へ収束させない、と明示すること。"""
    from gateway.services.adventure_service import _speech_style_instruction

    rule = _speech_style_instruction(
        "polite",
        "",
        partner_style="ため口。語尾を伸ばすギャル口調",
        partner_name="ミク",
    )
    assert "ミク" in rule
    assert "「ため口。語尾を伸ばすギャル口調」" in rule
    assert "Never converge their register onto the player's." in rule


def test_speech_rule_from_state_reads_the_partner_from_sim() -> None:
    from gateway.services.adventure_service import _speech_rule_from_state

    rule = _speech_rule_from_state(
        {
            "player_speech_style": "casual",
            "sim": {"partner_name": "ミク", "partner_speech_style": "ため口"},
        }
    )
    assert "speaks casually and familiarly" in rule
    assert "ミク" in rule


def test_speech_settings_are_hidden_from_the_user_prompt_state() -> None:
    from gateway.services.adventure_service import _lean_state_for_llm

    lean = _lean_state_for_llm(
        {"player_speech_style": "casual", "player_speech_custom": "x", "clues": []}
    )
    assert "player_speech_style" not in lean
    assert "player_speech_custom" not in lean


def test_choice_prompts_ask_for_short_labels() -> None:
    """行動パネルは幅の狭い縦カラムなので、選択肢を一目で読める長さに保つ。"""
    service = AdventureService()
    for prompt in (
        service._director_system_prompt("ja"),
        service._resolution_system_prompt("ja"),
    ):
        assert "at most 20 Japanese characters" in prompt


def test_overlong_choice_label_is_clamped_instead_of_failing() -> None:
    """長すぎるラベルは修復リトライに落とさず切り詰める。"""
    from gateway.services.adventure_models import (
        _CHOICE_LABEL_MAX_LENGTH,
    )
    from gateway.services.adventure_service import (
        AdventureChoice,
    )

    choice = AdventureChoice.model_validate(
        {"id": "a", "label": "あ" * (_CHOICE_LABEL_MAX_LENGTH + 40)}
    )
    assert len(choice.label) <= _CHOICE_LABEL_MAX_LENGTH


def test_sanitize_choices_keeps_long_labels_instead_of_dropping_them() -> None:
    """長さを理由に3択が既定文へ差し替わらないこと。"""
    from gateway.services.adventure_models import (
        _CHOICE_LABEL_MAX_LENGTH,
    )
    from gateway.services.adventure_service import (
        _sanitize_choices,
    )

    long_label = (
        "彼女の座っているテーブルへ、" + "考え抜いた新しいドリンクを提供する" * 6
    )
    choices = _sanitize_choices(
        [
            {"id": "a", "label": long_label},
            {"id": "b", "label": "本棚を眺める"},
            {"id": "c", "label": "店を出る"},
        ],
        language="ja",
    )
    assert [item["id"] for item in choices] == ["a", "b", "c"]
    assert len(choices[0]["label"]) <= _CHOICE_LABEL_MAX_LENGTH


def test_romance_setup_prompt_no_longer_suggests_rivals() -> None:
    """恋敵を扱う機構が無いため、ミッション案に登場させない。"""
    service = AdventureService()
    prompt = service._setup_system_prompt("ja", preset="romance")
    assert "rivals" not in prompt
    assert "romantic complications" in prompt


def _mock_setup_generation(monkeypatch, tmp_path, service: AdventureService):
    generated = AsyncMock(
        return_value=SimpleNamespace(
            content=__import__("json").dumps(
                {
                    "setting": "夜霧に沈む港町の倉庫街",
                    "objective": "10手以内に第3倉庫から密輸台帳を持ち出し桟橋へ出る",
                    "constraints": ["警備が厳しい", "身分証を持っていない"],
                },
                ensure_ascii=False,
            )
        )
    )
    monkeypatch.setattr(
        service,
        "_build_snapshot",
        AsyncMock(
            return_value=(
                {"attributes": ["変身後の姿"], "character_name": "水瀬ユウヤ"},
                tmp_path / "source.png",
                "変身後の姿",
                False,
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"language": "ja", "novelai_text_model": "glm-4-6"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text", generated
    )
    return generated


@pytest.mark.asyncio
async def test_generate_setup_forwards_user_draft(monkeypatch, tmp_path) -> None:
    """入力済みの舞台・制約を下書きとして user prompt と system prompt に反映する。"""
    service = AdventureService()
    generated = _mock_setup_generation(monkeypatch, tmp_path, service)

    await service.generate_setup(
        source_session_id="session-1",
        source_history_id=None,
        preset="escape",
        draft_setting="  夜の港町 ",
        draft_objective="",
        draft_constraints=["警備が厳しい", "", "  "],
    )

    system_prompt = generated.await_args.args[0]
    prompt = __import__("json").loads(generated.await_args.args[1])
    # 空の項目は下書きに含めず、前後の空白は落とす
    assert prompt["user_draft"] == {
        "setting": "夜の港町",
        "constraints": ["警備が厳しい"],
    }
    assert "user_draft contains the author's own draft" in system_prompt
    # romance 専用の名前維持の指示は非 romance には付けない
    assert "use that name instead of inventing one" not in system_prompt


@pytest.mark.asyncio
async def test_generate_setup_omits_user_draft_when_empty(
    monkeypatch, tmp_path
) -> None:
    """下書きが全て空なら従来どおり user_draft キーも下書き指示も出さない。"""
    service = AdventureService()
    generated = _mock_setup_generation(monkeypatch, tmp_path, service)

    await service.generate_setup(
        source_session_id="session-1",
        source_history_id=None,
        preset="escape",
        draft_setting="   ",
        draft_objective="",
        draft_constraints=["", "  "],
    )

    system_prompt = generated.await_args.args[0]
    prompt = __import__("json").loads(generated.await_args.args[1])
    assert "user_draft" not in prompt
    assert "user_draft contains the author's own draft" not in system_prompt


def test_romance_setup_prompt_keeps_draft_partner_name() -> None:
    """romance は下書きに相手の名前があれば新しい名前を発明せずそれを使う。"""
    service = AdventureService()
    with_draft = service._setup_system_prompt(
        "ja", preset="romance", draft={"objective": "7日以内に小鳥遊ミオと付き合う"}
    )
    assert "user_draft contains the author's own draft" in with_draft
    assert "use that name instead of inventing one" in with_draft
    without_draft = service._setup_system_prompt("ja", preset="romance")
    assert "use that name instead of inventing one" not in without_draft


def test_scenario_constraints_accept_up_to_the_shared_limit() -> None:
    """制約は 1 行 1 件で多数入力されるため、作成・生成リクエストと LLM 出力の
    上限件数を共通定数に揃え、詳細なキャラクター設定(十数件)でも 422 にしない。"""
    from pydantic import ValidationError as PydanticValidationError

    from gateway.consts.adventure_setup import SCENARIO_CONSTRAINTS_MAX_ITEMS
    from gateway.schemas.adventure import (
        AdventureCreateRequest,
        AdventureSetupGenerateRequest,
    )
    from gateway.services.adventure_service import AdventureSetupOutput

    assert SCENARIO_CONSTRAINTS_MAX_ITEMS >= 14
    many = [f"制約{i}" for i in range(SCENARIO_CONSTRAINTS_MAX_ITEMS)]
    too_many = [*many, "超過"]

    created = AdventureCreateRequest(
        source_session_id="session-1", preset="romance", scenario_constraints=many
    )
    assert len(created.scenario_constraints) == SCENARIO_CONSTRAINTS_MAX_ITEMS
    generated = AdventureSetupGenerateRequest(
        source_session_id="session-1", preset="romance", scenario_constraints=many
    )
    assert len(generated.scenario_constraints) == SCENARIO_CONSTRAINTS_MAX_ITEMS
    output = AdventureSetupOutput(setting="舞台", objective="ゴール", constraints=many)
    assert len(output.constraints) == SCENARIO_CONSTRAINTS_MAX_ITEMS

    with pytest.raises(PydanticValidationError):
        AdventureCreateRequest(
            source_session_id="session-1",
            preset="romance",
            scenario_constraints=too_many,
        )
    with pytest.raises(PydanticValidationError):
        AdventureSetupGenerateRequest(
            source_session_id="session-1",
            preset="romance",
            scenario_constraints=too_many,
        )


def test_equipment_image_tags_include_worn_dress() -> None:
    from gateway.services.adventure_service import _equipment_image_tags

    template = SCENARIO_TEMPLATES["princess_locked_room"]
    tags = _equipment_image_tags(template, ["panties", "bra", "dress", "sanitary_pad"])
    assert "wearing dress" in tags or "princess" in tags.lower()
    assert "bra" in tags.lower()
    assert "tiara" not in tags.lower()


def test_equipment_image_tags_hide_underwear_under_dress_when_layers_respected() -> (
    None
):
    from gateway.services.adventure_service import _equipment_image_tags

    template = SCENARIO_TEMPLATES["princess_locked_room"]
    worn = ["panties", "bra", "dress", "sanitary_pad"]
    tags = _equipment_image_tags(template, worn, respect_clothing_layers=True)
    assert "dress" in tags.lower()
    assert "bra" not in tags.lower()
    assert "panties" not in tags.lower()
    assert "sanitary" not in tags.lower()


def test_equipment_image_tags_keep_underwear_without_outer_garment() -> None:
    from gateway.services.adventure_service import _equipment_image_tags

    template = SCENARIO_TEMPLATES["princess_locked_room"]
    tags = _equipment_image_tags(
        template, ["panties", "bra"], respect_clothing_layers=True
    )
    assert "bra" in tags.lower()
    assert "panties" in tags.lower()


def test_covered_underwear_is_peeled_from_player_tags_with_negative() -> None:
    from gateway.services.adventure_service import (
        _apply_clothing_layers_to_player_tags,
        _equipment_layers_covered,
    )

    covered = _equipment_layers_covered(["panties", "bra", "dress"], True)
    assert covered is True
    tags, negative = _apply_clothing_layers_to_player_tags(
        "1girl, white bra, white panties, princess dress, tiara", covered=covered
    )
    assert "bra" not in tags.lower()
    assert "panties" not in tags.lower()
    assert "princess dress" in tags
    assert negative is not None
    assert "visible bra" in negative


def test_clothing_layers_are_ignored_when_setting_is_off() -> None:
    from gateway.services.adventure_service import (
        _apply_clothing_layers_to_player_tags,
        _equipment_layers_covered,
    )

    covered = _equipment_layers_covered(["panties", "bra", "dress"], False)
    assert covered is False
    tags, negative = _apply_clothing_layers_to_player_tags(
        "1girl, white bra, princess dress", covered=covered
    )
    assert "white bra" in tags
    assert negative is None


def test_door_check_without_tiara_stays_incomplete_and_lists_missing() -> None:
    service = AdventureService()
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    state = {
        "scenario_template_id": "princess_locked_room",
        "appearance_lock": "1girl, short black hair, black eyes",
        "milestones": template["milestones"]["ja"],
        "completed_milestones": ["read_rule"],
        "template_state": {
            "worn_items": ["panties", "bra", "dress", "sanitary_pad"],
            "rule_read": True,
            "door_score": 0,
            "transformed": False,
        },
    }
    resolution = service._resolve_template_action(template, state, "扉の採点を確認する")
    assert resolution["event"] == "incomplete"
    assert resolution["score"] == 0
    assert "tiara" not in resolution["worn_items"]

    output = make_output(completed=[])
    service._enforce_template_output(template, state, output, resolution, "ja")
    assert any("ティアラ" in clue for clue in output.discovered_clues)
    assert "ティアラ" in output.narrative
    assert output.ending_status == "continue"


def test_tiara_aliases_include_headdress() -> None:
    service = AdventureService()
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    state = {
        "template_state": {
            "worn_items": ["panties", "bra", "dress", "sanitary_pad"],
            "flags": {},
            "score": 0,
            "transformed": False,
        },
        "completed_milestones": ["read_rule"],
        "milestones": template["milestones"]["ja"],
    }
    resolution = service._resolve_template_action(
        template, state, "ヘッドドレスを身につける"
    )
    assert "tiara" in resolution["worn_items"]
    door = service._resolve_template_action(template, state, "扉の採点を確認する")
    assert door["event"] == "perfect_score"
    assert door["score"] == 100


def test_equipment_negative_tags_target_only_unworn_items() -> None:
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    negative = _equipment_negative_tags(template, ["bra"])
    # 未装備の下着・ドレス・ティアラは打ち消す
    assert "panties" in negative
    assert "gown" in negative
    assert "tiara" in negative
    # 装備中のブラは打ち消さない。総称語も混ぜない
    assert "bra" not in negative.split(", ")
    assert "underwear" not in negative
    assert "lingerie" not in negative


def test_equipment_negative_tags_skip_underwear_under_outer_garment() -> None:
    """外衣を着ているときは下着 negative を出さない。

    CLOTHING_LAYER_COVERED_NEGATIVE が `no panties` を含むため、
    同じプロンプトに `panties` を足すと自己矛盾になる。
    """
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    negative = _equipment_negative_tags(template, ["bra", "dress"])
    assert "panties" not in negative
    assert "tiara" in negative


def test_equipment_negative_tags_ignore_non_equipment_templates() -> None:
    assert _equipment_negative_tags(None, ["bra"]) == ""


def test_equipment_scenario_drops_llm_clothing_tags() -> None:
    """装備採点シナリオでは LLM が書いた服装タグを残さない。

    元セッションの私服がそのまま画像へ出てしまうため。
    """
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    stripped = _strip_clothing_tags_for_equipment_scenario(
        template,
        "1girl, black bob hair, white shirt, blue jacket, black pants, panties",
    )
    tokens = stripped.split(", ")
    assert tokens == ["1girl", "black bob hair"]


def test_equipment_scenario_clothing_strip_ignores_other_scenarios() -> None:
    tags = "1girl, white shirt"
    assert _strip_clothing_tags_for_equipment_scenario(None, tags) == tags


def test_equipment_scenario_clothing_strip_keeps_original_when_all_removed() -> None:
    """player_tags は min_length=1。全消しになる入力では元を返す。"""
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    assert (
        _strip_clothing_tags_for_equipment_scenario(template, "panties, bra")
        == "panties, bra"
    )


def test_equipment_scenario_states_exposure_with_danbooru_tags() -> None:
    """「ブラだけ」は分布外なので、bottomless で状態そのものを指示する。"""
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    assert "nude" in _equipment_clothing_state_tags(template, [])
    assert "bottomless" in _equipment_clothing_state_tags(template, ["bra"])
    assert "topless" in _equipment_clothing_state_tags(template, ["panties"])
    # 上下そろっていれば露出指示は不要
    assert _equipment_clothing_state_tags(template, ["bra", "panties"]) == ""
    # 外衣で覆われていれば露出指示は出さない
    assert _equipment_clothing_state_tags(template, ["bra", "dress"]) == ""
    assert _equipment_clothing_state_tags(None, []) == ""


def test_equipment_scenario_drops_previous_exposure_state_tags() -> None:
    """前ターンの露出状態タグを引き継いだ player_tags から除去する。

    previous_image_tags 経由で LLM が topless 等を再利用してくるため、
    残すと上下そろった装備でも wearing bra が打ち消される。
    """
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    stripped = _strip_clothing_tags_for_equipment_scenario(
        template,
        "1girl, black bob hair, 1.4::topless::, no bra, bare chest, "
        "bottomless, bare hips, completely nude, braless, wearing panties",
    )
    assert stripped.split(", ") == ["1girl", "black bob hair"]


@pytest.mark.asyncio
async def test_prepare_image_prompt_keeps_override_unmutated(monkeypatch) -> None:
    """prompt_override は last_image_prompt として保存されるため書き換えない。

    変換後を保存すると次ターンの previous_image_tags 経由で
    露出状態タグが LLM 出力へ再入し、装備タグを打ち消してしまう。
    """
    service = AdventureService()
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={}),
    )
    run = SimpleNamespace(text_model=None, nsfw_mode=False)
    state = {
        "scenario_template_id": "princess_locked_room",
        "template_state": {"worn_items": ["bra"]},
        "visual_state": {},
    }
    original_player_tags = "1girl, black bob hair, 1.4::topless::, bare chest"
    override = AdventureImagePromptOutput(
        scene_tags="castle room",
        player_tags=original_player_tags,
    )

    (
        image_prompt,
        _outfit_changed,
        _nsfw_mode,
        _use_precise_reference,
        _extra_negative,
        raw_image_prompt,
    ) = await service._prepare_image_prompt(
        run,
        state,
        redraw_from_reference=False,
        prompt_override=override,
        worn_items_override=["bra", "panties"],
    )

    # 保存用の raw は override そのもので、変換の影響を受けない
    assert raw_image_prompt is override
    assert override.player_tags == original_player_tags
    # 変換後は前ターンの露出タグが落ち、確定した装備タグへ置き換わる
    assert "topless" not in image_prompt.player_tags
    assert "bare chest" not in image_prompt.player_tags
    assert "wearing bra" in image_prompt.player_tags
    assert "wearing panties" in image_prompt.player_tags


def _resolve_equipment_actions(text: str) -> dict[str, str]:
    """princess_locked_room の全アイテムに対する着脱判定をまとめて返す。"""
    items = SCENARIO_TEMPLATES["princess_locked_room"]["rule"]["items"]
    alias_by_item = {item["id"]: tuple(item["aliases"]) for item in items}
    actions: dict[str, str] = {}
    for item_id, aliases in alias_by_item.items():
        own = set(aliases)
        other = tuple(
            alias
            for other_id, other_aliases in alias_by_item.items()
            if other_id != item_id
            for alias in other_aliases
            if alias not in own
        )
        action = _last_equipment_action(text, aliases, other_aliases=other)
        if action:
            actions[item_id] = action
    return actions


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # 選んだ衣類だけが装備される
        ("ブラジャーをつける", {"bra": "wear"}),
        ("ショーツを履く", {"panties": "wear"}),
        # 動詞は最も近いエイリアスへ帰属する（以前は「脱いで」が無視されていた）
        ("ショーツを脱いでブラジャーをつける", {"panties": "remove", "bra": "wear"}),
        # 他アイテムの語を越えて動詞を拾わない
        ("ショーツは後回しにして、まずブラジャーをつける", {"bra": "wear"}),
        # 英語は動詞が名詞の前に来る
        ("Put on bra", {"bra": "wear"}),
        ("Put on panties", {"panties": "wear"}),
        ("Put on tiara", {"tiara": "wear"}),
        # 長い語に内包されただけの一致は数えない（ヘッドドレスの「ドレス」）
        ("ヘッドドレスを身につける", {"tiara": "wear"}),
        # 修飾・場所として言及された衣類は着脱対象ではない
        ("ドレスの上からティアラをつける", {"tiara": "wear"}),
        # 並列表現は動詞を共有する
        (
            "ショーツとブラジャーを身につけ、ドレスを着用してティアラをかぶる",
            {
                "panties": "wear",
                "bra": "wear",
                "dress": "wear",
                "tiara": "wear",
            },
        ),
        # 共有エイリアス「下着」は両方に効く（意図した挙動）
        ("下着をつける", {"panties": "wear", "bra": "wear"}),
        ("扉の文章をもう一度読む", {}),
    ],
)
def test_equipment_action_attribution(text: str, expected: dict[str, str]) -> None:
    assert _resolve_equipment_actions(text) == expected


def test_equipment_wear_labels_do_not_match_other_items() -> None:
    """着用選択肢ラベルが、自分以外のアイテムを装備させないこと。"""
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    for language in ("ja", "en"):
        for item in template["rule"]["items"]:
            item_id = item["id"]
            label = item["labels"][language]
            choice_label = _equipment_wear_choice_label(item_id, label, language)
            actions = _resolve_equipment_actions(choice_label)
            assert actions == {item_id: "wear"}, (language, choice_label, actions)


def test_princess_room_requires_hidden_item_before_transformation() -> None:
    service = AdventureService()
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    state = {
        "scenario_template_id": "princess_locked_room",
        "appearance_lock": "1girl, short black hair, black eyes",
        "milestones": template["milestones"]["ja"],
        "completed_milestones": [],
        "template_state": {
            "worn_items": [],
            "rule_read": False,
            "door_score": 0,
            "transformed": False,
        },
    }

    service._resolve_template_action(template, state, "扉の文章を読んで条件を確認する")
    service._resolve_template_action(
        template,
        state,
        "ショーツとブラジャーを身につけ、ドレスを着用してティアラをかぶる",
    )
    almost = service._resolve_template_action(
        template, state, "衣装を整えて扉の前へ向かい、採点を確認する"
    )
    almost_output = make_output(completed=[])
    service._enforce_template_output(template, state, almost_output, almost, "ja")

    assert almost["event"] == "almost_complete"
    assert almost["door_score"] == 90
    assert state["completed_milestones"] == ["read_rule", "complete_outfit"]
    assert "90点" in almost_output.narrative
    assert almost_output.ending_status == "continue"
    assert any("ナプキン" in clue for clue in almost_output.discovered_clues)

    perfect = service._resolve_template_action(
        template,
        state,
        "ナプキンをショーツの内側に貼り、ドレスを着用して扉の前へ向かう",
    )
    perfect_output = make_output(completed=[])
    service._enforce_template_output(template, state, perfect_output, perfect, "ja")

    assert perfect["event"] == "perfect_score"
    assert perfect["door_score"] == 100
    assert state["completed_milestones"] == [
        "read_rule",
        "complete_outfit",
        "perfect_score",
    ]
    assert state["template_state"]["transformed"] is True
    assert perfect_output.ending_status == "success"
    assert "100点満点" in perfect_output.narrative
    assert "long black hair" in perfect_output.visual_state.appearance
    assert "月経" not in perfect_output.narrative


def test_clothing_change_requests_reference_redraw() -> None:
    service = AdventureService()
    run = make_run()

    _, _, visual_changed, clothing_changed = service._merge_output(
        run,
        make_output(completed=[], location="entrance", clothing="紺色のドレス"),
        1,
    )

    assert visual_changed is True
    assert clothing_changed is True


def test_explicit_clothing_input_is_detected_and_narrated() -> None:
    service = AdventureService()

    clothing = service._explicit_clothing_from_input("エレガントなドレスを着る", "ja")

    assert clothing == "エレガントなドレス"
    # 本文が着替えを書き落としていれば、着用した旨の 1 文を補う
    suffix = service._clothing_narrative_suffix(
        clothing, "君は棚に掛かったドレスを指さした。", "ja"
    )
    assert suffix == "君はエレガントなドレスを着用した。"


def test_non_clothing_input_is_not_detected_as_a_change() -> None:
    service = AdventureService()

    assert (
        service._explicit_clothing_from_input("店員にドレスについて尋ねる", "ja")
        is None
    )


def test_visual_characters_accept_objects_and_legacy_strings() -> None:
    visual_state = AdventureVisualState(
        location="婦人服売り場",
        appearance="ドレス姿",
        main_characters=[
            {
                "name": "店員",
                "description": "デパートの制服を着た店員",
                "clothing": "制服",
                "gesture": "声をかけている",
            },
            "買い物客",
        ],
    )

    assert visual_state.main_characters[0].description == "デパートの制服を着た店員"
    assert visual_state.main_characters[0].model_extra == {"gesture": "声をかけている"}
    assert visual_state.main_characters[1].description == "買い物客"


@pytest.mark.asyncio
async def test_empty_director_appearance_uses_starting_appearance(monkeypatch) -> None:
    service = AdventureService()
    generated = AsyncMock(
        return_value=SimpleNamespace(
            content=__import__("json").dumps(
                {
                    "narrative": "寒い部屋で目を覚ました。",
                    "choices": [
                        {"id": "a", "label": "扉を調べる"},
                        {"id": "b", "label": "衣装を見る"},
                        {"id": "c", "label": "周囲を確認する"},
                    ],
                    "discovered_clues": [],
                    "completed_milestones": [],
                    "visual_state": {
                        "location": "寒い密室",
                        "appearance": "",
                        "main_characters": [],
                    },
                    "ending_status": "continue",
                    "ending_title": None,
                    "ending_summary": None,
                },
                ensure_ascii=False,
            )
        )
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text", generated
    )

    output = await service._generate_director_output(
        prompt="開始場面",
        language="ja",
        text_model="glm-4-6",
        fallback_appearance="1girl, short black hair, black eyes",
    )

    assert output.visual_state.appearance == "1girl, short black hair, black eyes"
    assert generated.await_count == 1


@pytest.mark.asyncio
async def test_empty_director_choices_use_language_fallback(monkeypatch) -> None:
    service = AdventureService()
    generated = AsyncMock(
        return_value=SimpleNamespace(
            content=__import__("json").dumps(
                {
                    "narrative": "廊下の先に扉が見える。",
                    "choices": [],
                    "discovered_clues": [],
                    "completed_milestones": [],
                    "visual_state": {
                        "location": "廊下",
                        "appearance": "1girl, short black hair, black eyes",
                        "main_characters": [],
                    },
                    "ending_status": "continue",
                    "ending_title": None,
                    "ending_summary": None,
                },
                ensure_ascii=False,
            )
        )
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text", generated
    )

    output = await service._generate_director_output(
        prompt="次の展開",
        language="ja",
        text_model="glm-4-6",
    )

    assert [choice.label for choice in output.choices] == [
        "周囲を詳しく観察する",
        "近くの人物に話しかける",
        "目的に向かって移動する",
    ]
    assert generated.await_count == 1


@pytest.mark.asyncio
async def test_whitespace_director_choices_use_language_fallback(monkeypatch) -> None:
    service = AdventureService()
    generated = AsyncMock(
        return_value=SimpleNamespace(
            content=__import__("json").dumps(
                {
                    "narrative": "壁の衣装を眺めた。",
                    "choices": [
                        {"id": "a", "label": " "},
                        {"id": "b", "label": "  "},
                        {"id": "c", "label": "\t"},
                    ],
                    "discovered_clues": [],
                    "completed_milestones": [],
                    "visual_state": {
                        "location": "密室",
                        "appearance": "1girl, short black hair, black eyes",
                        "main_characters": [],
                    },
                    "ending_status": "continue",
                    "ending_title": None,
                    "ending_summary": None,
                },
                ensure_ascii=False,
            )
        )
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text", generated
    )

    output = await service._generate_director_output(
        prompt="次の展開",
        language="ja",
        text_model="glm-4-6",
    )

    assert [choice.label for choice in output.choices] == [
        "周囲を詳しく観察する",
        "近くの人物に話しかける",
        "目的に向かって移動する",
    ]
    assert generated.await_count == 1


def test_sanitize_choices_rejects_partial_blank_labels(caplog) -> None:
    import logging

    with caplog.at_level(logging.WARNING, logger="gateway.services.adventure_service"):
        sanitized = _sanitize_choices(
            [
                {"id": "1", "label": " "},
                {"id": "2", "label": "非常階段を上る"},
                {"id": "3", "label": "周囲を調べる"},
            ],
            language="ja",
            source="unit_test.blank_label",
        )
    assert sanitized == [
        {"id": "observe", "label": "周囲を詳しく観察する"},
        {"id": "talk", "label": "近くの人物に話しかける"},
        {"id": "advance", "label": "目的に向かって移動する"},
    ]
    assert any(
        "Adventure choices fallback applied" in record.message
        and "unit_test.blank_label" in record.message
        and "empty_label" in record.message
        for record in caplog.records
    )


def test_sanitize_choices_accepts_plain_string_items() -> None:
    sanitized = _sanitize_choices(
        ["棚を調べる", "料理人に話しかける", "廊下へ出る"],
        language="ja",
        source="unit-test",
    )

    assert [choice["label"] for choice in sanitized] == [
        "棚を調べる",
        "料理人に話しかける",
        "廊下へ出る",
    ]
    assert len({choice["id"] for choice in sanitized}) == 3
    # 空の文字列が混ざっていれば、これまでどおり既定の選択肢にする
    assert _sanitize_choices(
        ["棚を調べる", "  ", "廊下へ出る"], language="ja", source="unit-test"
    ) == _sanitize_choices(None, language="ja", source="unit-test")


def test_sanitize_choices_does_not_log_empty_authored_probe(caplog) -> None:
    import logging

    with caplog.at_level(logging.WARNING, logger="gateway.services.adventure_service"):
        sanitized = _sanitize_choices(
            [],
            language="ja",
            fallback=[],
            source="regenerate_choices.authored_template",
        )
    assert sanitized == []
    assert not any(
        "Adventure choices fallback applied" in record.message
        for record in caplog.records
    )


def test_sanitize_choices_keeps_valid_labels() -> None:
    source = [
        {"id": "look", "label": "衣装を調べる"},
        {"id": "door", "label": "扉を読む"},
        {"id": "pad", "label": "棚を確認する"},
    ]
    assert _sanitize_choices(source, language="ja") == source


def test_sanitize_choices_accepts_adventure_choice_models() -> None:
    source = [
        AdventureChoice(id="look", label="衣装を調べる"),
        AdventureChoice(id="door", label="扉を読む"),
        AdventureChoice(id="pad", label="棚を確認する"),
    ]
    assert _sanitize_choices(source, language="ja") == [
        {"id": "look", "label": "衣装を調べる"},
        {"id": "door", "label": "扉を読む"},
        {"id": "pad", "label": "棚を確認する"},
    ]


def test_lean_state_hides_previous_choices_from_llm() -> None:
    state = {
        "choices": [{"id": "look", "label": "衣装を調べる"}],
        "clues": ["扉に鍵"],
        "visual_state": {"location": "密室"},
    }

    lean = _lean_state_for_llm(state)

    assert "choices" not in lean
    assert lean["clues"] == ["扉に鍵"]
    assert state["choices"], "呼び出し元の state は書き換えない"


def test_previous_choice_labels_and_key_normalize_input() -> None:
    state = {
        "choices": [
            {"id": "look", "label": " 衣装を調べる "},
            AdventureChoice(id="door", label="扉を読む"),
            {"id": "blank", "label": "  "},
        ]
    }

    assert _previous_choice_labels(state) == ["衣装を調べる", "扉を読む"]
    assert _choice_label_key(state["choices"]) == _choice_label_key(
        [
            {"id": "other", "label": "扉を読む"},
            {"id": "another", "label": "衣装を 調べる"},
        ]
    )


@pytest.mark.asyncio
async def test_regenerated_choices_retry_once_when_identical(monkeypatch) -> None:
    service = AdventureService()
    repeated = [
        {"id": "a", "label": "衣装を調べる"},
        {"id": "b", "label": "扉を読む"},
        {"id": "c", "label": "棚を確認する"},
    ]
    fresh = [
        {"id": "d", "label": "鍵穴を覗く"},
        {"id": "e", "label": "窓の外を確かめる"},
        {"id": "f", "label": "床板を叩く"},
    ]
    responses = [repeated, fresh]

    async def fake_resolution(**kwargs):
        return SimpleNamespace(
            choices=[AdventureChoice.model_validate(item) for item in responses.pop(0)]
        )

    monkeypatch.setattr(service, "_generate_resolution_output", fake_resolution)
    run = SimpleNamespace(id="run-1", language="ja", text_model="glm-4-6")

    choices = await service._generate_fresh_choices(
        narrative="扉の前に立っている。",
        turn_context={"task": "Regenerate next player choices only."},
        run=run,
        narration_voice="second",
        narration_pronoun="boku",
        previous_choice_key=_choice_label_key(repeated),
    )

    assert choices == fresh
    assert responses == []


@pytest.mark.asyncio
async def test_regenerated_romance_choices_drop_dedicated_actions(monkeypatch) -> None:
    service = AdventureService()
    captured: dict[str, object] = {}

    async def fake_resolution(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            choices=[
                AdventureChoice(id="a", label="マリカに告白する"),
                AdventureChoice(id="b", label="パールのイヤリングを購入して贈る"),
                AdventureChoice(id="c", label="夜風に当たりながら話す"),
            ]
        )

    monkeypatch.setattr(service, "_generate_resolution_output", fake_resolution)
    run = SimpleNamespace(
        id="run-1", language="ja", text_model="glm-4-6", preset="romance"
    )

    choices = await service._generate_fresh_choices(
        narrative="マリカが微笑んでいる。",
        turn_context={},
        run=run,
        narration_voice="second",
        narration_pronoun="boku",
        previous_choice_key=(),
        romance_sim={
            "gift_catalog": [{"name": "パールのイヤリング", "price": 4000}],
            "job": {"name": "ナイトクラブのバーテンダー"},
        },
    )

    labels = [choice["label"] for choice in choices]
    assert "マリカに告白する" not in labels
    assert "パールのイヤリングを購入して贈る" not in labels
    assert "夜風に当たりながら話す" in labels
    assert len(labels) == 3
    # romance 用のプロンプト規則(専用ボタンと重複させない)を効かせる
    assert captured["romance"] is True


@pytest.mark.asyncio
async def test_regenerated_choices_do_not_retry_when_already_new(monkeypatch) -> None:
    service = AdventureService()
    calls = 0

    async def fake_resolution(**kwargs):
        nonlocal calls
        calls += 1
        return SimpleNamespace(
            choices=[
                AdventureChoice(id="d", label="鍵穴を覗く"),
                AdventureChoice(id="e", label="窓の外を確かめる"),
                AdventureChoice(id="f", label="床板を叩く"),
            ]
        )

    monkeypatch.setattr(service, "_generate_resolution_output", fake_resolution)
    run = SimpleNamespace(id="run-1", language="ja", text_model="glm-4-6")

    choices = await service._generate_fresh_choices(
        narrative="扉の前に立っている。",
        turn_context={},
        run=run,
        narration_voice="second",
        narration_pronoun="boku",
        previous_choice_key=_choice_label_key(
            [{"id": "a", "label": "衣装を調べる"}],
        ),
    )

    assert calls == 1
    assert [choice["label"] for choice in choices] == [
        "鍵穴を覗く",
        "窓の外を確かめる",
        "床板を叩く",
    ]


def test_director_output_preserves_resolution_choice_models() -> None:
    choices = [
        AdventureChoice(id="look", label="衣装を調べる"),
        AdventureChoice(id="door", label="扉を読む"),
        AdventureChoice(id="pad", label="棚を確認する"),
    ]
    output = AdventureDirectorOutput(
        narrative="部屋を見渡した。",
        choices=choices,
        visual_state=AdventureVisualState(
            location="豪邸の衣装部屋",
            appearance="1girl",
        ),
    )
    assert [choice.model_dump() for choice in output.choices] == [
        {"id": "look", "label": "衣装を調べる"},
        {"id": "door", "label": "扉を読む"},
        {"id": "pad", "label": "棚を確認する"},
    ]


def make_serializable_turn(state_delta: dict) -> SimpleNamespace:
    return SimpleNamespace(
        id="turn-1",
        run_id="run-1",
        turn_number=1,
        client_turn_id="c1",
        user_input="話しかける",
        input_kind="choice",
        narrative="彼女は微笑んだ。",
        choices_json=__import__("json").dumps(
            [
                {"id": "a", "label": "続ける"},
                {"id": "b", "label": "様子を見る"},
                {"id": "c", "label": "移動する"},
            ],
            ensure_ascii=False,
        ),
        image_path=None,
        image_status="not_requested",
        portrait_image_path=None,
        portrait_status="not_requested",
        state_delta_json=__import__("json").dumps(state_delta, ensure_ascii=False),
        created_at=None,
    )


def test_serialize_turn_exposes_romance_sim_and_partner_note(tmp_path) -> None:
    service = AdventureService()
    partner_file = tmp_path / "partner-1-abcd1234.png"
    partner_file.write_bytes(b"png")
    turn = make_serializable_turn(
        {
            "partner_portrait_path": str(partner_file),
            "partner_portrait_status": "scene_unchanged",
            "visual_state": {
                "location": "ロビーカフェ",
                "appearance": "主人公の姿",
                "main_characters": [
                    {
                        "name": "アリシア",
                        "description": "グラスを受け取り微笑んでいる",
                        "clothing": "競泳水着",
                    }
                ],
            },
            "sim": {
                "total_days": 7,
                "affection": 12,
                "money": 5000,
                "partner_name": "アリシア",
                "job": {"name": "カフェ", "wage": 3000},
                "gift_catalog": [],
                "hidden_preferences": {
                    "liked_gift_ids": ["g1"],
                    "disliked_gift_ids": [],
                    "likes_hint": "甘いもの",
                    "dislikes_hint": "辛いもの",
                },
                "given_gifts": [],
                "confessed": False,
            },
        }
    )

    payload = service._serialize_turn(turn)

    assert payload["sim"]["partner_name"] == "アリシア"
    assert payload["sim"]["affection"] == 12
    assert payload["sim"]["stage"] == "stranger"
    assert "hidden_preferences" not in payload["sim"]
    assert payload["partner_note"] == "グラスを受け取り微笑んでいる"
    # ターン確定時点の攻略対象立ち絵URL(過去フレーム表示用)
    assert payload["partner_portrait_url"] == (
        f"/adventure/images/run-1/{partner_file.name}"
    )
    # 立ち絵を据え置いた理由(FE がメタ行とターン詳細に出す)
    assert payload["partner_portrait_status"] == "scene_unchanged"


def test_serialize_turn_partner_portrait_status_falls_back_to_none() -> None:
    service = AdventureService()
    sim = {
        "total_days": 7,
        "affection": 12,
        "money": 5000,
        "partner_name": "アリシア",
        "job": {"name": "カフェ", "wage": 3000},
        "gift_catalog": [],
        "hidden_preferences": {"liked_gift_ids": [], "disliked_gift_ids": []},
        "given_gifts": [],
        "confessed": False,
    }
    visual_state = {
        "location": "ロビーカフェ",
        "appearance": "主人公の姿",
        "main_characters": [],
    }

    # 記録導入前の旧ターンは None
    legacy = make_serializable_turn({"sim": sim, "visual_state": visual_state})
    assert service._serialize_turn(legacy)["partner_portrait_status"] is None
    # 語彙外の値も None に倒す
    bogus = make_serializable_turn(
        {"sim": sim, "visual_state": visual_state, "partner_portrait_status": "x"}
    )
    assert service._serialize_turn(bogus)["partner_portrait_status"] is None


def test_serialize_turn_omits_sim_for_mission_turns() -> None:
    service = AdventureService()
    turn = make_serializable_turn(
        {
            "visual_state": {
                "location": "倉庫",
                "appearance": "変装した姿",
                "main_characters": [],
            }
        }
    )

    payload = service._serialize_turn(turn)

    assert "sim" not in payload
    assert "partner_note" not in payload
    assert "partner_portrait_status" not in payload


def test_serialize_turn_exposes_bgm_from_state_delta() -> None:
    service = AdventureService()
    turn = make_serializable_turn(
        {
            "bgm": "bar",
            "visual_state": {
                "location": "バー",
                "appearance": "主人公の姿",
                "main_characters": [],
            },
        }
    )

    assert service._serialize_turn(turn)["bgm"] == "bar"

    # bgm 導入前の旧ターンは None を返し、フロント側で daily に倒す
    legacy = make_serializable_turn(
        {
            "visual_state": {
                "location": "倉庫",
                "appearance": "変装した姿",
                "main_characters": [],
            }
        }
    )
    assert service._serialize_turn(legacy)["bgm"] is None


def test_serialize_run_includes_romance_opening_sim(tmp_path) -> None:
    service = AdventureService()
    opening_partner_file = tmp_path / "partner-0-abcd1234.png"
    opening_partner_file.write_bytes(b"png")
    run = SimpleNamespace(
        id="run-romance",
        source_session_id=None,
        source_history_id=None,
        preset="romance",
        title="恋愛シミュレーション",
        objective="交際を始める",
        constraints_json="[]",
        status="active",
        turn_count=3,
        max_turns=14,
        ending_title=None,
        ending_summary=None,
        language="ja",
        current_image_path="current.png",
        initial_image_path="initial.png",
        snapshot_json="{}",
        created_at=None,
        updated_at=None,
        state_json=__import__("json").dumps(
            {
                "opening_narrative": "書店で出会った。",
                "opening_image_path": "initial.png",
                "opening_partner_portrait_path": str(opening_partner_file),
                "partner_portrait_status": "partner_absent",
                "choices": [
                    {"id": "a", "label": "話しかける"},
                    {"id": "b", "label": "本棚を眺める"},
                    {"id": "c", "label": "店を出る"},
                ],
                "clues": [],
                "milestones": [],
                "completed_milestones": [],
                "sim": {
                    "total_days": 7,
                    "affection": 40,
                    "money": 12000,
                    "partner_name": "美咲",
                    "job": {"name": "カフェ", "wage": 3000},
                    "gift_catalog": [],
                    "hidden_preferences": {
                        "liked_gift_ids": [],
                        "disliked_gift_ids": [],
                    },
                    "given_gifts": ["g1"],
                    "confessed": False,
                },
            },
            ensure_ascii=False,
        ),
    )

    payload = service._serialize_run(run, [], include_snapshot=False)

    # 現在値はそのまま、開幕ビューは開始定数から再構成される
    assert payload["sim"]["affection"] == 40
    assert payload["opening_sim"]["affection"] == ROMANCE_AFFECTION_START
    assert payload["opening_sim"]["money"] == ROMANCE_INITIAL_MONEY
    assert payload["opening_sim"]["day"] == 1
    assert payload["opening_sim"]["slot"] == "day"
    assert payload["opening_sim"]["given_gift_ids"] == []
    assert "hidden_preferences" not in payload["opening_sim"]
    # 開幕フレーム表示用の攻略対象立ち絵URL
    assert payload["opening_partner_portrait_url"] == (
        f"/adventure/images/run-romance/{opening_partner_file.name}"
    )
    # 最新手番で立ち絵を据え置いた理由
    assert payload["partner_portrait_status"] == "partner_absent"


def test_serialize_run_repairs_blank_choice_labels() -> None:
    service = AdventureService()
    run = SimpleNamespace(
        id="run-blank",
        source_session_id=None,
        source_history_id=None,
        preset="escape",
        title="テスト",
        objective="脱出する",
        constraints_json="[]",
        status="active",
        turn_count=1,
        max_turns=8,
        ending_title=None,
        ending_summary=None,
        language="ja",
        current_image_path="current.png",
        initial_image_path="initial.png",
        snapshot_json="{}",
        created_at=None,
        updated_at=None,
        state_json=__import__("json").dumps(
            {
                "opening_narrative": "部屋で目を覚ました。",
                "opening_image_path": "initial.png",
                "choices": [
                    {"id": "a", "label": " "},
                    {"id": "b", "label": " "},
                    {"id": "c", "label": " "},
                ],
                "clues": [],
                "milestones": [],
                "completed_milestones": [],
            },
            ensure_ascii=False,
        ),
    )
    turn = SimpleNamespace(
        id="turn-1",
        run_id="run-blank",
        turn_number=1,
        client_turn_id="c1",
        user_input="周囲を見る",
        input_kind="choice",
        narrative="壁に衣装が並んでいる。",
        choices_json=__import__("json").dumps(
            [
                {"id": "a", "label": " "},
                {"id": "b", "label": " "},
                {"id": "c", "label": " "},
            ],
            ensure_ascii=False,
        ),
        image_path=None,
        image_status="not_requested",
        portrait_image_path=None,
        portrait_status="not_requested",
        state_delta_json="{}",
        created_at=None,
    )

    payload = service._serialize_run(run, [turn], include_snapshot=False)

    assert [item["label"] for item in payload["choices"]] == [
        "周囲を詳しく観察する",
        "近くの人物に話しかける",
        "目的に向かって移動する",
    ]
    assert [item["label"] for item in payload["turns"][0]["choices"]] == [
        "周囲を詳しく観察する",
        "近くの人物に話しかける",
        "目的に向かって移動する",
    ]


@pytest.mark.asyncio
async def test_regenerate_choices_updates_only_choices(monkeypatch) -> None:
    service = AdventureService()
    turn = SimpleNamespace(
        id="turn-1",
        run_id="run-1",
        turn_number=1,
        client_turn_id="c1",
        user_input="衣服や装身具を調べる",
        input_kind="choice",
        narrative="壁にかけられた衣類が並んでいる。",
        choices_json=__import__("json").dumps(
            [
                {"id": "a", "label": " "},
                {"id": "b", "label": " "},
                {"id": "c", "label": " "},
            ],
            ensure_ascii=False,
        ),
        image_path=None,
        image_status="not_requested",
        portrait_image_path=None,
        portrait_status="not_requested",
        created_at=None,
    )
    state = {
        "opening_narrative": "部屋で目を覚ました。",
        "choices": [
            {"id": "a", "label": " "},
            {"id": "b", "label": " "},
            {"id": "c", "label": " "},
        ],
        "clues": ["特等席の衣装がある"],
        "milestones": [],
        "completed_milestones": [],
        "scenario_template_id": None,
        "visual_state": {"location": "密室", "appearance": "1girl"},
    }
    run = SimpleNamespace(
        id="run-1",
        status="active",
        language="ja",
        preset="escape",
        objective="脱出する",
        max_turns=8,
        turn_count=1,
        text_model="glm-4-6",
        state_json=__import__("json").dumps(state, ensure_ascii=False),
        turns=[turn],
    )
    persisted_run = SimpleNamespace(
        id="run-1",
        state_json=run.state_json,
        updated_at=None,
    )
    persisted_turn = SimpleNamespace(
        id="turn-1",
        choices_json=turn.choices_json,
    )

    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        service,
        "_generate_resolution_output",
        AsyncMock(
            return_value=SimpleNamespace(
                choices=[
                    AdventureChoice(id="look", label="特等席の衣装を調べる"),
                    AdventureChoice(id="door", label="扉の文章を読む"),
                    AdventureChoice(id="shelf", label="棚の品を確認する"),
                ]
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory(
            {
                (AdventureRun, "run-1"): persisted_run,
                (AdventureTurn, "turn-1"): persisted_turn,
            }
        ),
    )

    result = await service.regenerate_choices("run-1")

    assert [item["label"] for item in result["choices"]] == [
        "特等席の衣装を調べる",
        "扉の文章を読む",
        "棚の品を確認する",
    ]
    saved_state = __import__("json").loads(persisted_run.state_json)
    assert saved_state["choices"] == result["choices"]
    assert saved_state["clues"] == ["特等席の衣装がある"]
    assert run.turn_count == 1
    assert __import__("json").loads(persisted_turn.choices_json) == result["choices"]
    # 非 romance では時間帯コンテキストを載せない
    resolution_context = service._generate_resolution_output.call_args.kwargs[
        "turn_context"
    ]
    assert "romance_next_slot" not in resolution_context


@pytest.mark.asyncio
async def test_regenerate_choices_passes_romance_next_slot(monkeypatch) -> None:
    service = AdventureService()
    turn = SimpleNamespace(
        id="turn-1",
        run_id="run-1",
        turn_number=1,
        client_turn_id="c1",
        user_input="挨拶する",
        input_kind="free_text",
        narrative="昼下がりの書店で言葉を交わした。",
        choices_json=__import__("json").dumps(
            [
                {"id": "a", "label": " "},
                {"id": "b", "label": " "},
                {"id": "c", "label": " "},
            ],
            ensure_ascii=False,
        ),
        image_path=None,
        image_status="not_requested",
        portrait_image_path=None,
        portrait_status="not_requested",
        created_at=None,
    )
    state = {
        "opening_narrative": "物語が始まった。",
        "choices": [
            {"id": "a", "label": " "},
            {"id": "b", "label": " "},
            {"id": "c", "label": " "},
        ],
        "clues": [],
        "milestones": [],
        "completed_milestones": [],
        "scenario_template_id": None,
        "visual_state": {"location": "書店", "appearance": "1boy"},
        "sim": {"partner_name": "美咲"},
    }
    run = SimpleNamespace(
        id="run-1",
        status="active",
        language="ja",
        preset="romance",
        objective="想いを通わせる",
        max_turns=14,
        turn_count=1,
        text_model="glm-4-6",
        state_json=__import__("json").dumps(state, ensure_ascii=False),
        turns=[turn],
    )
    persisted_run = SimpleNamespace(
        id="run-1",
        state_json=run.state_json,
        updated_at=None,
    )
    persisted_turn = SimpleNamespace(
        id="turn-1",
        choices_json=turn.choices_json,
    )

    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    fresh_choices = AsyncMock(
        return_value=[
            {"id": "lunch", "label": "一緒に昼食をとる"},
            {"id": "walk", "label": "夕暮れの街を歩く"},
            {"id": "cafe", "label": "カフェでゆっくり話す"},
        ]
    )
    monkeypatch.setattr(service, "_generate_fresh_choices", fresh_choices)
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory(
            {
                (AdventureRun, "run-1"): persisted_run,
                (AdventureTurn, "turn-1"): persisted_turn,
            }
        ),
    )

    result = await service.regenerate_choices("run-1")

    # turn_count=1 の run が次に行動する枠は Day1 夜
    turn_context = fresh_choices.call_args.kwargs["turn_context"]
    assert turn_context["romance_next_slot"] == {"day": 1, "slot": "night"}
    assert fresh_choices.call_args.kwargs["romance_sim"] == {"partner_name": "美咲"}
    assert [item["label"] for item in result["choices"]] == [
        "一緒に昼食をとる",
        "夕暮れの街を歩く",
        "カフェでゆっくり話す",
    ]


@pytest.mark.asyncio
async def test_invalid_director_json_is_repaired_once(monkeypatch) -> None:
    service = AdventureService()
    repaired_json = __import__("json").dumps(
        {
            "narrative": "扉が開いた。",
            "choices": [
                {"id": "a", "label": "中を見る"},
                {"id": "b", "label": "周囲を調べる"},
                {"id": "c", "label": "引き返す"},
            ],
            "discovered_clues": [],
            "completed_milestones": [{"id": "gain_access", "label": "侵入経路を確保"}],
            "visual_state": {
                "location": "入口",
                "appearance": "開始時の姿",
                "main_characters": [],
            },
            "ending_status": "continue",
            "ending_title": None,
            "ending_summary": None,
        },
        ensure_ascii=False,
    )
    generate = AsyncMock(
        side_effect=[
            SimpleNamespace(content='{"narrative":"途中で切れた出力"'),
            SimpleNamespace(content=repaired_json),
        ]
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text", generate
    )

    output = await service._generate_director_output(
        prompt="開始場面", language="ja", text_model="glm-4-6"
    )

    assert output.narrative == "扉が開いた。"
    assert output.completed_milestones == ["gain_access"]
    assert generate.await_count == 2
    repair_call = generate.await_args_list[1]
    assert "compact JSON" in repair_call.args[0]
    assert "under 1200 characters" in repair_call.args[0]
    # 修復プロンプトは検証エラーの提示から始まり、元の不正出力を含む
    assert repair_call.args[1].startswith("Fix these validation errors:")
    assert "Invalid source output:" in repair_call.args[1]


@pytest.mark.asyncio
async def test_clothing_redraw_does_not_reuse_previous_outfit_image(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    current_path = run_dir / "current.png"
    initial_path = run_dir / "initial.png"
    current_path.write_bytes(b"current")
    initial_path.write_bytes(b"initial")
    run = SimpleNamespace(
        id="run-1",
        state_json=(
            '{"visual_state":{"location":"売り場","appearance":"黒髪",'
            '"clothing":"紺色のドレス","surroundings":"婦人服売り場",'
            '"main_characters":[{"name":"警備員","description":"中年男性",'
            '"clothing":"警備員の制服","action":"招待状を確認する"}]}}'
        ),
        current_image_path=str(current_path),
        initial_image_path=str(initial_path),
        text_model="glm-4-6",
        image_model="nai-diffusion-4-5-full",
        nsfw_mode=False,
        turn_count=1,
    )
    persisted_run = SimpleNamespace(
        id="run-1",
        current_image_path=str(current_path),
        updated_at=None,
        state_json="{}",
    )

    generate_image = AsyncMock(return_value=SimpleNamespace(images=[b"generated"]))
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"nsfw_mode": False, "language": "ja"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text",
        AsyncMock(
            return_value=SimpleNamespace(
                content=make_image_prompt_content(with_guard=True)
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        generate_image,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, None): persisted_run}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_model",
        "nai-diffusion-4-5-full",
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_curated_model",
        "nai-diffusion-4-5-curated",
    )

    await service.generate_image("run-1", redraw_from_reference=True)

    image_kwargs = generate_image.await_args.kwargs
    assert image_kwargs["image_bytes"] is None
    assert image_kwargs["size_override"] == "landscape"
    assert image_kwargs["nsfw_mode"] is False
    assert image_kwargs["novelai_model_override"] == "nai-diffusion-4-5-curated"
    # 既定は精密参照OFF。character_references を付けない
    assert image_kwargs["character_references"] is None
    assert "navy evening dress" in image_kwargs["characters"][0]["prompt"]
    assert image_kwargs["characters"][0]["position"] == (0.55, 0.5)
    assert "security guard uniform" in image_kwargs["characters"][1]["prompt"]
    assert image_kwargs["characters"][1]["position"] == (0.18, 0.5)


@pytest.mark.asyncio
async def test_adventure_image_generation_uses_precise_reference_when_enabled(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    current_path = run_dir / "current.png"
    initial_path = run_dir / "initial.png"
    current_path.write_bytes(b"current")
    initial_path.write_bytes(b"initial")
    run = SimpleNamespace(
        id="run-1",
        state_json=(
            '{"use_precise_reference": true, "visual_state":{"location":"売り場",'
            '"appearance":"黒髪","clothing":"紺色のドレス","surroundings":"婦人服売り場",'
            '"main_characters":[]}}'
        ),
        current_image_path=str(current_path),
        initial_image_path=str(initial_path),
        text_model="glm-4-6",
        image_model="nai-diffusion-4-5-full",
        nsfw_mode=False,
        turn_count=1,
    )
    persisted_run = SimpleNamespace(
        id="run-1",
        current_image_path=str(current_path),
        updated_at=None,
        state_json="{}",
    )

    generate_image = AsyncMock(return_value=SimpleNamespace(images=[b"generated"]))
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"nsfw_mode": False, "language": "ja"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text",
        AsyncMock(
            return_value=SimpleNamespace(
                content=make_image_prompt_content(with_guard=False)
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        generate_image,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, None): persisted_run}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_model",
        "nai-diffusion-4-5-full",
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_curated_model",
        "nai-diffusion-4-5-curated",
    )

    await service.generate_image("run-1", redraw_from_reference=True)

    image_kwargs = generate_image.await_args.kwargs
    assert image_kwargs["character_references"] is not None
    assert image_kwargs["character_references"][0]["type"] == "character"
    assert image_kwargs["character_references"][0]["strength"] == 0.35
    assert image_kwargs["character_references"][0]["fidelity"] == 0.55
    assert image_kwargs["character_references"][0]["image"] == b"initial"


@pytest.mark.asyncio
@pytest.mark.parametrize("with_partner", [True, False])
@pytest.mark.parametrize(
    "curated_model", ["nai-diffusion-4-5-curated", "nai-diffusion-5-curated"]
)
async def test_adventure_romance_scene_partner_reference(
    monkeypatch, tmp_path, with_partner, curated_model
) -> None:
    """合成シーンでは攻略対象が登場するターンだけ2枚目の参照を渡す。"""
    service = AdventureService()
    service._images_dir = tmp_path
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    current_path = run_dir / "current.png"
    initial_path = run_dir / "initial.png"
    partner_path = run_dir / "partner_initial.png"
    current_path.write_bytes(b"current")
    initial_path.write_bytes(b"initial")
    partner_path.write_bytes(b"partner")
    run = SimpleNamespace(
        id="run-1",
        state_json=make_romance_scene_state(partner_path),
        current_image_path=str(current_path),
        initial_image_path=str(initial_path),
        text_model="glm-4-6",
        image_model="nai-diffusion-4-5-full",
        nsfw_mode=False,
        turn_count=1,
        preset="romance",
    )
    persisted_run = SimpleNamespace(
        id="run-1",
        current_image_path=str(current_path),
        updated_at=None,
        state_json="{}",
    )

    generate_image = AsyncMock(return_value=SimpleNamespace(images=[b"generated"]))
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"nsfw_mode": False, "language": "ja"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text",
        AsyncMock(
            return_value=SimpleNamespace(
                content=make_romance_image_prompt_content(with_partner=with_partner)
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        generate_image,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, None): persisted_run}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_model",
        "nai-diffusion-4-5-full",
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_curated_model",
        curated_model,
    )

    await service.generate_image("run-1", redraw_from_reference=True)

    references = generate_image.await_args.kwargs["character_references"]
    assert references is not None
    assert references[0]["image"] == b"initial"
    if with_partner:
        assert len(references) == 2
        assert references[1]["image"] == b"partner"
        assert references[1]["type"] == "character"
        if curated_model == "nai-diffusion-5-curated":
            # V5 は強度を下げず、開始素材の衣装を引き継がない
            assert references[1]["strength"] == 1.0
            assert references[1]["include_outfit"] is False
        else:
            # 服装が変化し得るため攻略対象は常に弱参照
            assert references[1]["strength"] == 0.35
            assert references[1]["fidelity"] == 0.55
    else:
        assert len(references) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("portrait_is_fresh", [True, False])
async def test_composite_scene_reference_overrides(
    monkeypatch, tmp_path, portrait_is_fresh
) -> None:
    """立ち絵を省略したターンは前ターンの1枚を弱参照で使い回す。

    攻略対象はそのターンに描き直した立ち絵を2枚目の参照として受け取る。
    """
    service = AdventureService()
    service._images_dir = tmp_path
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    current_path = run_dir / "current.png"
    initial_path = run_dir / "initial.png"
    partner_path = run_dir / "partner_initial.png"
    current_path.write_bytes(b"current")
    initial_path.write_bytes(b"initial")
    partner_path.write_bytes(b"partner")
    run = SimpleNamespace(
        id="run-1",
        state_json=make_romance_scene_state(partner_path),
        current_image_path=str(current_path),
        initial_image_path=str(initial_path),
        text_model="glm-4-6",
        image_model="nai-diffusion-4-5-full",
        nsfw_mode=False,
        turn_count=1,
        preset="romance",
    )
    persisted_run = SimpleNamespace(
        id="run-1",
        current_image_path=str(current_path),
        updated_at=None,
        state_json="{}",
    )

    generate_image = AsyncMock(return_value=SimpleNamespace(images=[b"generated"]))
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"nsfw_mode": False, "language": "ja"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text",
        AsyncMock(
            return_value=SimpleNamespace(
                content=make_romance_image_prompt_content(with_partner=True)
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        generate_image,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, None): persisted_run}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_model",
        "nai-diffusion-4-5-full",
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_curated_model",
        "nai-diffusion-4-5-curated",
    )

    await service._generate_image_unlocked(
        "run-1",
        None,
        redraw_from_reference=True,
        character_reference_image_override=b"portrait-turn",
        character_reference_is_fresh=portrait_is_fresh,
        partner_reference_image_override=b"partner-turn",
    )

    references = generate_image.await_args.kwargs["character_references"]
    assert references is not None
    assert len(references) == 2
    assert references[0]["image"] == b"portrait-turn"
    # 前ターンの立ち絵は衣装変更後の絵ではないため弱参照へ落とす
    assert references[0]["strength"] == (0.85 if portrait_is_fresh else 0.35)
    assert references[1]["image"] == b"partner-turn"
    assert references[1]["strength"] == 0.85
    assert references[1]["fidelity"] == 1.0


def test_romance_partner_scene_reference_requires_partner_image(tmp_path) -> None:
    prompt = AdventureImagePromptOutput(
        scene_tags="night club interior",
        player_tags="young man",
        npc_tags=["succubus dancer"],
    )
    state = json.loads(make_romance_scene_state(tmp_path / "missing.png"))
    assert _romance_partner_scene_reference(state, prompt) is None


def test_romance_partner_scene_reference_prefers_override_visual_state(
    tmp_path,
) -> None:
    """ターン中は state_json が古いため prompt_override 側の visual_state を使う。"""
    partner_path = tmp_path / "partner_initial.png"
    partner_path.write_bytes(b"partner")
    prompt = AdventureVisualOutput(
        scene_tags="night club interior",
        player_tags="young man",
        npc_tags=["succubus dancer, revealing stage outfit"],
        visual_state=AdventureVisualState(
            location="ナイトクラブ",
            appearance="黒髪の青年",
            clothing="白いTシャツ",
            main_characters=[
                {
                    "name": "リリス",
                    "description": "サキュバスのダンサー",
                    "clothing": "ステージ衣装",
                }
            ],
        ),
    )
    state = {
        "use_precise_reference": True,
        "partner_image_path": str(partner_path),
        "sim": {"partner_name": "リリス"},
        "visual_state": {"main_characters": []},
    }
    reference = _romance_partner_scene_reference(state, prompt)
    assert reference is not None
    assert reference["image"] == b"partner"
    assert reference["strength"] == 0.35
    assert reference["fidelity"] == 0.55


def test_romance_partner_scene_reference_on_v5_skips_old_outfit(tmp_path) -> None:
    """V5 は開始素材を参照しても弱めず、衣装だけ引き継がない。"""
    partner_path = tmp_path / "partner_initial.png"
    partner_path.write_bytes(b"partner")
    prompt = AdventureImagePromptOutput(
        scene_tags="night club interior",
        player_tags="young man",
        npc_tags=["succubus dancer"],
    )
    state = json.loads(make_romance_scene_state(partner_path))
    reference = _romance_partner_scene_reference(
        state, prompt, image_model="nai-diffusion-5-full"
    )
    assert reference is not None
    assert reference["include_outfit"] is False
    assert reference["strength"] == 1.0

    fresh = _romance_partner_scene_reference(
        state,
        prompt,
        reference_override=b"partner-turn",
        image_model="nai-diffusion-5-curated",
    )
    assert fresh is not None
    assert fresh["image"] == b"partner-turn"
    assert fresh["include_outfit"] is True


def test_romance_partner_scene_reference_uses_turn_portrait_override(
    tmp_path,
) -> None:
    """そのターンに描き直した攻略対象立ち絵は現在の衣装なので強参照にする。"""
    partner_path = tmp_path / "partner_initial.png"
    partner_path.write_bytes(b"partner")
    prompt = AdventureVisualOutput(
        scene_tags="night club interior",
        player_tags="young man",
        npc_tags=["succubus dancer, revealing stage outfit"],
        visual_state=AdventureVisualState(
            location="ナイトクラブ",
            appearance="黒髪の青年",
            clothing="白いTシャツ",
            main_characters=[
                {
                    "name": "リリス",
                    "description": "サキュバスのダンサー",
                    "clothing": "ステージ衣装",
                }
            ],
        ),
    )
    state = {
        "use_precise_reference": True,
        "partner_image_path": str(partner_path),
        "sim": {"partner_name": "リリス"},
        "visual_state": {"main_characters": []},
    }
    reference = _romance_partner_scene_reference(
        state, prompt, reference_override=b"partner-turn"
    )
    assert reference is not None
    assert reference["image"] == b"partner-turn"
    assert reference["strength"] == 0.85
    assert reference["fidelity"] == 1.0


def test_romance_partner_scene_reference_override_without_start_material(
    tmp_path,
) -> None:
    """開始素材が無くても、そのターンの立ち絵があれば参照を組み立てる。"""
    prompt = AdventureVisualOutput(
        scene_tags="night club interior",
        player_tags="young man",
        npc_tags=["succubus dancer"],
        visual_state=AdventureVisualState(
            location="ナイトクラブ",
            appearance="黒髪の青年",
            clothing="白いTシャツ",
            main_characters=[
                {
                    "name": "リリス",
                    "description": "サキュバスのダンサー",
                    "clothing": "ステージ衣装",
                }
            ],
        ),
    )
    state = {
        "use_precise_reference": True,
        "partner_image_path": str(tmp_path / "missing.png"),
        "sim": {"partner_name": "リリス"},
        "visual_state": {"main_characters": []},
    }
    reference = _romance_partner_scene_reference(
        state, prompt, reference_override=b"partner-turn"
    )
    assert reference is not None
    assert reference["image"] == b"partner-turn"


def test_romance_partner_scene_reference_skips_absent_partner(tmp_path) -> None:
    """立ち絵を描いたターンでも、場面に登場しないなら参照は付けない。"""
    prompt = AdventureVisualOutput(
        scene_tags="empty classroom",
        player_tags="young man",
        npc_tags=[],
        visual_state=AdventureVisualState(
            location="教室",
            appearance="黒髪の青年",
            clothing="制服",
            main_characters=[],
        ),
    )
    state = {
        "use_precise_reference": True,
        "sim": {"partner_name": "リリス"},
        "visual_state": {"main_characters": []},
    }
    assert (
        _romance_partner_scene_reference(
            state, prompt, reference_override=b"partner-turn"
        )
        is None
    )


def make_partner_scene_prompt() -> AdventureVisualOutput:
    """攻略対象が場面に登場するターンの visual 出力。"""
    return AdventureVisualOutput(
        scene_tags="night club interior",
        player_tags="young man",
        npc_tags=["succubus dancer, revealing stage outfit"],
        visual_state=AdventureVisualState(
            location="ナイトクラブ",
            appearance="黒髪の青年",
            clothing="白いTシャツ",
            main_characters=[
                {
                    "name": "リリス",
                    "description": "サキュバスのダンサー",
                    "clothing": "ステージ衣装",
                }
            ],
        ),
    )


def test_romance_partner_scene_reference_uses_latest_portrait_after_alteration(
    tmp_path,
) -> None:
    """外見が改変された後は、元の姿の開始素材ではなく直近の立ち絵を参照する。"""
    partner_path = tmp_path / "partner_initial.png"
    partner_path.write_bytes(b"partner-start")
    portrait_path = tmp_path / "partner-3.png"
    portrait_path.write_bytes(b"partner-latest")
    state = {
        "use_precise_reference": True,
        "partner_image_path": str(partner_path),
        "partner_portrait_path": str(portrait_path),
        "initial_partner_appearance": "female, 1girl, long blonde hair",
        "sim": {
            "partner_name": "リリス",
            "partner_appearance": "male, 1boy, black hair",
        },
        "visual_state": {"main_characters": []},
    }
    reference = _romance_partner_scene_reference(state, make_partner_scene_prompt())
    assert reference is not None
    assert reference["image"] == b"partner-latest"


def test_romance_partner_scene_reference_drops_start_material_after_alteration(
    tmp_path,
) -> None:
    """改変後に立ち絵が無ければ、開始素材があっても参照を付けない。"""
    partner_path = tmp_path / "partner_initial.png"
    partner_path.write_bytes(b"partner-start")
    state = {
        "use_precise_reference": True,
        "partner_image_path": str(partner_path),
        "partner_portrait_path": str(tmp_path / "missing.png"),
        "initial_partner_appearance": "female, 1girl, long blonde hair",
        "sim": {
            "partner_name": "リリス",
            "partner_appearance": "male, 1boy, black hair",
        },
        "visual_state": {"main_characters": []},
    }
    assert _romance_partner_scene_reference(state, make_partner_scene_prompt()) is None


@pytest.mark.asyncio
async def test_update_run_settings_toggles_precise_reference(monkeypatch) -> None:
    service = AdventureService()
    state = {
        "use_precise_reference": False,
        "choices": [
            {"id": "a", "label": "調べる"},
            {"id": "b", "label": "話す"},
            {"id": "c", "label": "進む"},
        ],
        "clues": [],
        "milestones": [],
        "completed_milestones": [],
        "opening_narrative": "開始",
        "visual_state": {"location": "room", "appearance": "1girl"},
    }
    run = SimpleNamespace(
        id="run-1",
        source_session_id=None,
        source_history_id=None,
        preset="escape",
        title="テスト",
        objective="脱出",
        constraints_json="[]",
        status="active",
        turn_count=0,
        max_turns=8,
        ending_title=None,
        ending_summary=None,
        language="ja",
        current_image_path="current.png",
        initial_image_path="initial.png",
        snapshot_json="{}",
        created_at=None,
        updated_at=None,
        state_json=__import__("json").dumps(state, ensure_ascii=False),
        turns=[],
    )
    persisted = SimpleNamespace(
        id="run-1",
        state_json=run.state_json,
        updated_at=None,
    )

    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, "run-1"): persisted}),
    )

    result = await service.update_run_settings(
        "run-1", use_precise_reference=True, enable_composite_scene=True
    )

    assert result["use_precise_reference"] is True
    assert result["enable_composite_scene"] is True
    saved = __import__("json").loads(persisted.state_json)
    assert saved["use_precise_reference"] is True
    assert saved["enable_composite_scene"] is True


def make_reality_rule_run(state: dict[str, object]) -> tuple[object, object]:
    """update_reality_rules 用の run / persisted ペアを組み立てる。"""
    run = SimpleNamespace(
        id="run-1",
        source_session_id=None,
        source_history_id=None,
        preset="romance",
        title="テスト",
        objective="交際する",
        constraints_json="[]",
        status="active",
        turn_count=0,
        max_turns=8,
        ending_title=None,
        ending_summary=None,
        language="ja",
        current_image_path="current.png",
        initial_image_path="initial.png",
        snapshot_json="{}",
        created_at=None,
        updated_at=None,
        state_json=json.dumps(state, ensure_ascii=False),
        turns=[],
    )
    persisted = SimpleNamespace(id="run-1", state_json=run.state_json, updated_at=None)
    return run, persisted


def patch_reality_rule_db(monkeypatch, service, run, persisted) -> None:
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, "run-1"): persisted}),
    )


def make_reality_rule_state(**overrides: object) -> dict[str, object]:
    state: dict[str, object] = {
        "reality_rules": [],
        "choices": [],
        "clues": [],
        "milestones": [],
        "completed_milestones": [],
        "opening_narrative": "開始",
        "visual_state": {"location": "room", "appearance": "1girl"},
    }
    state.update(overrides)
    return state


def test_normalize_reality_rules_collapses_and_dedupes() -> None:
    assert _normalize_reality_rules(
        ["  彼女は  猫耳が\n生えている ", "彼女は 猫耳が 生えている", "", "   ", None]
    ) == ["彼女は 猫耳が 生えている"]
    # 順序は保つ
    assert _normalize_reality_rules(["B", "A", "B"]) == ["B", "A"]
    # 1件あたりの上限で切り詰める
    assert len(_normalize_reality_rules(["あ" * 400])[0]) == 300


@pytest.mark.asyncio
async def test_update_reality_rules_replaces_list(monkeypatch) -> None:
    service = AdventureService()
    run, persisted = make_reality_rule_run(
        make_reality_rule_state(reality_rules=["A", "B", "C"])
    )
    patch_reality_rule_db(monkeypatch, service, run, persisted)

    result = await service.update_reality_rules("run-1", ["A", "  C 改  "])

    assert result["reality_rules"] == ["A", "C 改"]
    assert json.loads(persisted.state_json)["reality_rules"] == ["A", "C 改"]


@pytest.mark.asyncio
async def test_preview_turn_prompts_requires_the_flag(monkeypatch) -> None:
    service = AdventureService()
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.enable_prompt_preview", False
    )
    with pytest.raises(AdventureError) as excinfo:
        await service.preview_turn_prompts(
            "run-1", user_input="話しかける", input_kind="free_text"
        )
    assert excinfo.value.code == "prompt_preview_disabled"


@pytest.mark.asyncio
async def test_preview_turn_prompts_shows_rules_without_touching_state(
    monkeypatch,
) -> None:
    """付与済みルールが実際の送信内容に載ることを、state を汚さずに確認できる。"""
    service = AdventureService()
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.enable_prompt_preview", True
    )
    run, _persisted = make_reality_rule_run(
        make_reality_rule_state(
            reality_rules=["僕はバニーレオタードを着る"],
            pending_reality_rules=["僕はバニーレオタードを着る"],
            appearance_lock="male, 1boy, black hair",
        )
    )
    before = run.state_json
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))

    result = await service.preview_turn_prompts(
        "run-1", user_input="海辺を歩く", input_kind="free_text"
    )

    # 3呼び出し分そろっていること
    assert set(result) >= {"narrative", "resolution", "visual", "image", "input_kind"}
    for key in ("narrative", "resolution", "visual"):
        assert result[key]["system"].strip()
        assert result[key]["user"].strip()
    # 付与した属性が user prompt に載っている(これが確認したかったこと)
    assert "僕はバニーレオタードを着る" in result["narrative"]["user"]
    # 未反映の付与は「この手番で確定」として渡る
    payload = json.loads(result["narrative"]["user"])
    assert payload["reality_rule_declared_this_turn"] == "僕はバニーレオタードを着る"
    # ビジュアルの本文は事前には確定しないので占位である旨を伝える
    assert result["visual"]["narrative_is_placeholder"] is True
    # プレビューは state を書き換えない(pending を消費しない)
    assert run.state_json == before
    assert json.loads(run.state_json)["pending_reality_rules"] == [
        "僕はバニーレオタードを着る"
    ]


@pytest.mark.asyncio
async def test_update_reality_rules_marks_only_new_rules_pending(monkeypatch) -> None:
    """手番を使わず足したルールは、次の手番で反映するため控えに積む。"""
    service = AdventureService()
    run, persisted = make_reality_rule_run(
        make_reality_rule_state(reality_rules=["既存のルール"])
    )
    patch_reality_rule_db(monkeypatch, service, run, persisted)

    await service.update_reality_rules("run-1", ["既存のルール", "僕はバニーを着る"])

    saved = json.loads(persisted.state_json)
    # 既存分は再通知しない
    assert saved["pending_reality_rules"] == ["僕はバニーを着る"]


@pytest.mark.asyncio
async def test_update_reality_rules_drops_pending_for_removed_rules(
    monkeypatch,
) -> None:
    """反映前に消したルールは持ち越さない。"""
    service = AdventureService()
    run, persisted = make_reality_rule_run(
        make_reality_rule_state(
            reality_rules=["僕はバニーを着る"],
            pending_reality_rules=["僕はバニーを着る"],
        )
    )
    patch_reality_rule_db(monkeypatch, service, run, persisted)

    await service.update_reality_rules("run-1", [])

    saved = json.loads(persisted.state_json)
    assert saved["pending_reality_rules"] == []


def test_take_established_reality_rules_merges_and_clears_pending() -> None:
    """付与済み(未反映)と入力による宣言を同じ「この手番で確定」として渡す。"""
    from gateway.services.adventure_service import _take_established_reality_rules

    # 手番を使わない付与だけの手番でも通知される
    state: dict[str, object] = {"pending_reality_rules": ["僕はバニーを着る"]}
    assert _take_established_reality_rules(state, None) == "僕はバニーを着る"
    # 一度きりの通知なので取り出したら消える
    assert "pending_reality_rules" not in state
    assert _take_established_reality_rules(state, None) is None

    # 宣言と付与が同じ手番に重なったら両方渡す。重複は畳む
    both: dict[str, object] = {"pending_reality_rules": ["A", "宣言"]}
    assert _take_established_reality_rules(both, "宣言") == "宣言; A"

    # どちらも無ければ None
    assert _take_established_reality_rules({}, None) is None


def test_reality_rules_instruction_covers_standing_rules() -> None:
    """付与したルールは宣言手番だけでなく以後も効き続ける必要がある。"""
    from gateway.services.adventure_service import _REALITY_RULES_INSTRUCTION

    assert "stays in force on every later turn" in _REALITY_RULES_INSTRUCTION
    # 入力による宣言とPATCH付与のどちらでも同じ扱いにする
    assert "or by adding them directly" in _REALITY_RULES_INSTRUCTION


def test_prompts_let_reality_rules_dictate_clothing() -> None:
    """「〜を着る」のような服装ルールが服装ロックに負けないこと。"""
    service = AdventureService()
    visual = service._visual_system_prompt("ja")
    assert "state what the player wears" in visual
    assert "outranks previous_visual_state" in visual
    narrative = service._narrative_system_prompt("ja")
    assert "state what the player wears" in narrative
    assert "rather than treating it as something they still have to do" in narrative


@pytest.mark.asyncio
async def test_update_reality_rules_keeps_appearance_and_turn_count(
    monkeypatch,
) -> None:
    """属性を消しても確定済みの外見は戻らず、手番も消費しない。"""
    service = AdventureService()
    run, persisted = make_reality_rule_run(
        make_reality_rule_state(
            reality_rules=["僕とミユキが入れ替わる"],
            appearance_lock="female, 1girl, long blonde hair",
            initial_appearance_lock="male, 1boy, black hair",
            sim={
                "partner_name": "ミユキ",
                "partner_appearance": "male, 1boy, black hair",
                "total_days": 4,
                "affection": 10,
                "money": 5000,
                "job": {"name": "書店", "wage": 1000},
                "gift_catalog": [],
                "given_gifts": [],
            },
        )
    )
    patch_reality_rule_db(monkeypatch, service, run, persisted)

    result = await service.update_reality_rules("run-1", [])

    saved = json.loads(persisted.state_json)
    assert saved["reality_rules"] == []
    # 決定事項: ルールを消しても既に確定した姿は維持する
    assert saved["appearance_lock"] == "female, 1girl, long blonde hair"
    assert saved["sim"]["partner_appearance"] == "male, 1boy, black hair"
    # 手番は一切消費しない
    assert result["turn_count"] == 0
    assert result["remaining_turns"] == run.max_turns
    assert result["status"] == "active"


@pytest.mark.asyncio
async def test_update_reality_rules_rejects_over_limit(monkeypatch) -> None:
    """上限超過は黙って切らずに拒否し、DBにも触れない。"""
    from gateway.services.adventure_service import _MAX_REALITY_RULES

    service = AdventureService()
    run, persisted = make_reality_rule_run(
        make_reality_rule_state(reality_rules=["既存"])
    )
    before = persisted.state_json
    patch_reality_rule_db(monkeypatch, service, run, persisted)

    with pytest.raises(AdventureError) as excinfo:
        await service.update_reality_rules(
            "run-1", [f"ルール{index}" for index in range(_MAX_REALITY_RULES + 1)]
        )

    assert excinfo.value.code == "too_many_reality_rules"
    assert persisted.state_json == before


@pytest.mark.asyncio
async def test_generate_portrait_uses_portrait_size_and_no_characters(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    initial_path = run_dir / "initial.png"
    initial_path.write_bytes(b"initial")
    run = SimpleNamespace(
        id="run-1",
        state_json=(
            '{"use_precise_reference": false, "visual_state":{"location":"売り場",'
            '"appearance":"黒髪","clothing":"紺色のドレス","surroundings":"婦人服売り場",'
            '"main_characters":[]}}'
        ),
        current_image_path=str(initial_path),
        initial_image_path=str(initial_path),
        text_model="glm-4-6",
        image_model="nai-diffusion-4-5-full",
        nsfw_mode=False,
        turn_count=1,
    )
    persisted_run = SimpleNamespace(
        id="run-1",
        portrait_image_path=None,
        updated_at=None,
        state_json="{}",
    )

    generate_image = AsyncMock(return_value=SimpleNamespace(images=[b"portrait"]))
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"nsfw_mode": False, "language": "ja"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text",
        AsyncMock(
            return_value=SimpleNamespace(
                content=make_image_prompt_content(with_guard=True)
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        generate_image,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, None): persisted_run}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_model",
        "nai-diffusion-4-5-full",
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_curated_model",
        "nai-diffusion-4-5-curated",
    )

    portrait_path, _ = await service._generate_portrait_unlocked(
        "run-1", None, redraw_from_reference=True, turn_number=1
    )

    image_kwargs = generate_image.await_args.kwargs
    assert image_kwargs["image_bytes"] is None
    assert image_kwargs["characters"] is None
    assert image_kwargs["size_override"] == "portrait"
    assert image_kwargs["character_references"] is None
    assert portrait_path.name.startswith("portrait-1-")
    assert persisted_run.portrait_image_path == str(portrait_path)


@pytest.mark.asyncio
async def test_generate_portrait_resolves_paths_saved_by_previous_install(
    monkeypatch, tmp_path
) -> None:
    """旧バージョンのフォルダを指す保存パスでも、現在の data 配下の画像で生成できる。"""
    data_dir = tmp_path / "data"
    images_dir = data_dir / "adventure_images"
    run_dir = images_dir / "run-1"
    run_dir.mkdir(parents=True)
    (run_dir / "initial.png").write_bytes(b"initial")
    stale_initial = tmp_path / "old_install" / "data" / "adventure_images"
    stale_initial = stale_initial / "run-1" / "initial.png"
    monkeypatch.setattr(
        "gateway.settings.config.settings.history_images_dir",
        data_dir / "history_images",
    )
    service = AdventureService()
    service._images_dir = images_dir
    run = SimpleNamespace(
        id="run-1",
        state_json=(
            '{"use_precise_reference": false, "visual_state":{"location":"売り場",'
            '"appearance":"黒髪","clothing":"紺色のドレス","surroundings":"婦人服売り場",'
            '"main_characters":[]}}'
        ),
        current_image_path=str(stale_initial),
        initial_image_path=str(stale_initial),
        text_model="glm-4-6",
        image_model="nai-diffusion-4-5-full",
        nsfw_mode=False,
        turn_count=1,
    )
    persisted_run = SimpleNamespace(
        id="run-1",
        portrait_image_path=None,
        updated_at=None,
        state_json="{}",
    )

    generate_image = AsyncMock(return_value=SimpleNamespace(images=[b"portrait"]))
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"nsfw_mode": False, "language": "ja"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text",
        AsyncMock(
            return_value=SimpleNamespace(
                content=make_image_prompt_content(with_guard=True)
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        generate_image,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, None): persisted_run}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_model",
        "nai-diffusion-4-5-full",
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_curated_model",
        "nai-diffusion-4-5-curated",
    )

    portrait_path, _ = await service._generate_portrait_unlocked(
        "run-1", None, redraw_from_reference=True, turn_number=1
    )

    generate_image.assert_awaited_once()
    assert portrait_path.parent == run_dir
    # 新しく描いた立ち絵は旧フォルダの絶対パスではなく data 相対で保存する
    assert (
        persisted_run.portrait_image_path
        == f"adventure_images/run-1/{portrait_path.name}"
    )


@pytest.mark.asyncio
async def test_generate_portrait_uses_precise_reference_when_enabled(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    initial_path = run_dir / "initial.png"
    initial_path.write_bytes(b"initial")
    run = SimpleNamespace(
        id="run-1",
        state_json=(
            '{"use_precise_reference": true, "visual_state":{"location":"売り場",'
            '"appearance":"黒髪","clothing":"紺色のドレス","surroundings":"婦人服売り場",'
            '"main_characters":[]}}'
        ),
        current_image_path=str(initial_path),
        initial_image_path=str(initial_path),
        text_model="glm-4-6",
        image_model="nai-diffusion-4-5-full",
        nsfw_mode=False,
        turn_count=1,
    )
    persisted_run = SimpleNamespace(
        id="run-1",
        portrait_image_path=None,
        updated_at=None,
        state_json="{}",
    )

    generate_image = AsyncMock(return_value=SimpleNamespace(images=[b"portrait"]))
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"nsfw_mode": False, "language": "ja"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text",
        AsyncMock(
            return_value=SimpleNamespace(
                content=make_image_prompt_content(with_guard=False)
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        generate_image,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, None): persisted_run}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_model",
        "nai-diffusion-4-5-full",
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_curated_model",
        "nai-diffusion-4-5-curated",
    )

    await service._generate_portrait_unlocked(
        "run-1", None, redraw_from_reference=True, turn_number=1
    )

    image_kwargs = generate_image.await_args.kwargs
    assert image_kwargs["character_references"] is not None
    assert image_kwargs["character_references"][0]["image"] == b"initial"
    assert image_kwargs["character_references"][0]["strength"] == 0.35


def patch_portrait_generation(monkeypatch, service, run) -> AsyncMock:
    """立ち絵生成のLLM・画像・DBをモックし、generate_image のモックを返す。"""
    persisted_run = SimpleNamespace(
        id=run.id, portrait_image_path=None, updated_at=None, state_json="{}"
    )

    generate_image = AsyncMock(return_value=SimpleNamespace(images=[b"portrait"]))
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"nsfw_mode": False, "language": "ja"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text",
        AsyncMock(
            return_value=SimpleNamespace(
                content=make_image_prompt_content(with_guard=False)
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        generate_image,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, None): persisted_run}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_model",
        "nai-diffusion-4-5-full",
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.settings.novelai_curated_model",
        "nai-diffusion-4-5-curated",
    )
    return generate_image


def make_altered_portrait_run(initial_path, portrait_path) -> SimpleNamespace:
    """外見が現実改変で開始時から変わった run。"""
    return SimpleNamespace(
        id="run-1",
        state_json=json.dumps(
            {
                "use_precise_reference": True,
                "initial_appearance_lock": "male, 1boy, black hair",
                "appearance_lock": "female, 1girl, long blonde hair",
                "visual_state": {
                    "location": "砂浜",
                    "appearance": "female, 1girl, long blonde hair",
                    "clothing": "白いTシャツ",
                    "surroundings": "夕暮れの砂浜",
                    "main_characters": [],
                },
            },
            ensure_ascii=False,
        ),
        current_image_path=str(initial_path),
        initial_image_path=str(initial_path),
        portrait_image_path=str(portrait_path) if portrait_path else None,
        text_model="glm-4-6",
        image_model="nai-diffusion-4-5-full",
        nsfw_mode=False,
        turn_count=3,
    )


@pytest.mark.asyncio
async def test_generate_portrait_uses_latest_portrait_reference_after_alteration(
    monkeypatch, tmp_path
) -> None:
    """改変後は元の姿の初期画像ではなく直近の立ち絵を参照する。"""
    service = AdventureService()
    service._images_dir = tmp_path
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    initial_path = run_dir / "initial.png"
    initial_path.write_bytes(b"initial")
    portrait_path = run_dir / "portrait-2.png"
    portrait_path.write_bytes(b"portrait-prev")
    run = make_altered_portrait_run(initial_path, portrait_path)
    generate_image = patch_portrait_generation(monkeypatch, service, run)

    await service._generate_portrait_unlocked(
        "run-1", None, redraw_from_reference=True, turn_number=3
    )

    references = generate_image.await_args.kwargs["character_references"]
    assert references is not None
    assert references[0]["image"] == b"portrait-prev"
    # 今ターン描いた1枚ではないので弱参照のまま(強参照は衣装を再固定する)
    assert references[0]["strength"] == 0.35


@pytest.mark.asyncio
async def test_generate_portrait_drops_reference_when_no_prior_portrait_after_alteration(
    monkeypatch, tmp_path
) -> None:
    """改変後に立ち絵が無ければ、古い姿を参照せず参照なしで描く。"""
    service = AdventureService()
    service._images_dir = tmp_path
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    initial_path = run_dir / "initial.png"
    initial_path.write_bytes(b"initial")
    run = make_altered_portrait_run(initial_path, None)
    generate_image = patch_portrait_generation(monkeypatch, service, run)

    await service._generate_portrait_unlocked(
        "run-1", None, redraw_from_reference=True, turn_number=3
    )

    assert generate_image.await_args.kwargs["character_references"] is None


@pytest.mark.asyncio
async def test_generate_partner_portrait_reference_follows_alteration(
    monkeypatch, tmp_path
) -> None:
    """相手立ち絵の参照も、改変前は開始素材・改変後は直近の立ち絵になる。"""
    service = AdventureService()
    service._images_dir = tmp_path
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    start_path = run_dir / "partner_initial.png"
    start_path.write_bytes(b"partner-start")
    latest_path = run_dir / "partner-2.png"
    latest_path.write_bytes(b"partner-latest")

    def build_run(partner_appearance: str) -> SimpleNamespace:
        return SimpleNamespace(
            id="run-1",
            state_json=json.dumps(
                {
                    "use_precise_reference": True,
                    "partner_image_path": str(start_path),
                    "partner_portrait_path": str(latest_path),
                    "initial_partner_appearance": "female, 1girl, long blonde hair",
                    "sim": {
                        "partner_name": "ミユキ",
                        "partner_appearance": partner_appearance,
                    },
                },
                ensure_ascii=False,
            ),
            nsfw_mode=False,
        )

    unchanged = build_run("female, 1girl, long blonde hair")
    generate_image = patch_portrait_generation(monkeypatch, service, unchanged)
    await service._generate_partner_portrait_unlocked(
        "run-1", partner_tags="female, 1girl, long blonde hair", turn_number=2
    )
    references = generate_image.await_args.kwargs["character_references"]
    assert references is not None
    assert references[0]["image"] == b"partner-start"

    altered = build_run("male, 1boy, black hair")
    generate_image = patch_portrait_generation(monkeypatch, service, altered)
    await service._generate_partner_portrait_unlocked(
        "run-1", partner_tags="male, 1boy, black hair", turn_number=3
    )
    references = generate_image.await_args.kwargs["character_references"]
    assert references is not None
    assert references[0]["image"] == b"partner-latest"


@pytest.mark.asyncio
async def test_generate_background_image_persists_path_once(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    run = SimpleNamespace(id="run-1")
    persisted_run = SimpleNamespace(
        id="run-1", background_image_path=None, updated_at=None
    )

    generate_scenery = AsyncMock(return_value=SimpleNamespace(images=[b"bg"]))
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_scenery",
        generate_scenery,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, None): persisted_run}),
    )

    background_path = await service._generate_background_image_unlocked(
        "run-1", scene_tags="scenery tags", nsfw_mode=False
    )

    scenery_kwargs = generate_scenery.await_args.kwargs
    assert scenery_kwargs["provider_override"] == "novelai"
    assert scenery_kwargs["include_people"] is False
    assert background_path.name == "background.png"
    assert persisted_run.background_image_path == str(background_path)


def test_serialize_run_defaults_enable_composite_scene_true_for_legacy_runs() -> None:
    """state_json に enable_composite_scene が無い旧runは合成モード扱いとする。"""
    service = AdventureService()
    run = SimpleNamespace(
        id="run-legacy",
        source_session_id=None,
        source_history_id=None,
        preset="escape",
        title="テスト",
        objective="脱出する",
        constraints_json="[]",
        status="active",
        turn_count=0,
        max_turns=8,
        ending_title=None,
        ending_summary=None,
        language="ja",
        current_image_path="current.png",
        initial_image_path="initial.png",
        snapshot_json="{}",
        created_at=None,
        updated_at=None,
        state_json="{}",
    )

    payload = service._serialize_run(run, [], include_snapshot=False)

    assert payload["enable_composite_scene"] is True
    assert payload["background_image_url"] is None
    assert payload["portrait_image_url"] is None
    # 人称も旧runでは従来どおりの二人称へ倒す
    assert payload["narration_voice"] == "second_person"
    assert payload["narration_pronoun"] == "僕"
    # bgm 導入前の旧runは None を返し、フロント側で daily に倒す
    assert payload["bgm"] is None
    assert payload["opening_bgm"] is None


def test_serialize_run_exposes_bgm_and_opening_bgm() -> None:
    service = AdventureService()
    run = SimpleNamespace(
        id="run-bgm",
        source_session_id=None,
        source_history_id=None,
        preset="escape",
        title="テスト",
        objective="脱出する",
        constraints_json="[]",
        status="active",
        turn_count=0,
        max_turns=8,
        ending_title=None,
        ending_summary=None,
        language="ja",
        current_image_path="current.png",
        initial_image_path="initial.png",
        snapshot_json="{}",
        created_at=None,
        updated_at=None,
        state_json=json.dumps({"bgm": "dark", "opening_bgm": "daily"}),
    )

    payload = service._serialize_run(run, [], include_snapshot=False)

    assert payload["bgm"] == "dark"
    assert payload["opening_bgm"] == "daily"


@pytest.mark.asyncio
async def test_princess_room_image_generation_merges_authored_scene_tags(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    current_path = run_dir / "current.png"
    initial_path = run_dir / "initial.png"
    current_path.write_bytes(b"current")
    initial_path.write_bytes(b"initial")
    authored = SCENARIO_TEMPLATES["princess_locked_room"]["visual_style"]["scene_tags"]
    run = SimpleNamespace(
        id="run-1",
        state_json=__import__("json").dumps(
            {
                "scenario_template_id": "princess_locked_room",
                "authored_scene_tags": authored,
                "visual_state": {
                    "location": "豪邸の豪華な衣装部屋",
                    "appearance": "黒髪",
                    "clothing": "衣服を身につけていない",
                    "surroundings": "ドレスが並ぶ",
                    "main_characters": [],
                },
            },
            ensure_ascii=False,
        ),
        current_image_path=str(current_path),
        initial_image_path=str(initial_path),
        text_model="glm-4-6",
        image_model="nai-diffusion-4-5-full",
        nsfw_mode=False,
        turn_count=0,
    )
    persisted_run = SimpleNamespace(
        id="run-1",
        current_image_path=str(current_path),
        updated_at=None,
        state_json=run.state_json,
    )

    generate_image = AsyncMock(return_value=SimpleNamespace(images=[b"generated"]))
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"nsfw_mode": True, "language": "ja"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text",
        AsyncMock(
            return_value=SimpleNamespace(
                content=__import__("json").dumps(
                    {
                        "scene_tags": "cold sealed room, fluorescent light",
                        "player_tags": "1girl, nude, embarrassed",
                        "npc_tags": [],
                    }
                )
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        generate_image,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, None): persisted_run}),
    )

    await service.generate_image("run-1", redraw_from_reference=True)

    scene_prompt = generate_image.await_args.args[0]
    assert "luxurious palace dressing room" in scene_prompt
    assert "crystal chandelier" in scene_prompt
    # solo シーンでは主人公タグが base プロンプト先頭に来て、
    # authored シーンタグはその後ろに保持される
    assert scene_prompt.startswith("1girl")
    assert scene_prompt.index("1girl") < scene_prompt.index(authored.split(",")[0])
    assert generate_image.await_args.kwargs["nsfw_mode"] is True
    negative = generate_image.await_args.kwargs["negative_prompt"] or ""
    # 未装備アイテムを打ち消す negative が載ること
    assert "panties" in negative
    # 追加 negative を渡してもプロバイダ既定の品質UCが消えないこと
    assert "lowres" in negative


@pytest.mark.asyncio
async def test_image_provider_failure_is_retryable_adventure_error(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    current_path = tmp_path / "current.png"
    initial_path = tmp_path / "initial.png"
    current_path.write_bytes(b"current")
    initial_path.write_bytes(b"initial")
    run = SimpleNamespace(
        id="run-1",
        state_json='{"visual_state":{"location":"売り場"}}',
        current_image_path=str(current_path),
        initial_image_path=str(initial_path),
        text_model="glm-4-6",
        image_model="nai-diffusion-4-5-full",
        nsfw_mode=False,
        turn_count=1,
    )
    mark_failed = AsyncMock()
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(service, "_mark_image_failed", mark_failed)
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"nsfw_mode": False, "language": "ja"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text",
        AsyncMock(return_value=SimpleNamespace(content=make_image_prompt_content())),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        AsyncMock(side_effect=RuntimeError("Server error: 500")),
    )

    with pytest.raises(AdventureError) as caught:
        await service.generate_image("run-1", "turn-1")

    assert caught.value.code == "image_generation_failed"
    mark_failed.assert_awaited_once_with("run-1", "turn-1")


@pytest.mark.asyncio
async def test_current_snapshot_uses_current_image_history_appearance(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    image_path = tmp_path / "current.png"
    image_path.write_bytes(b"image")
    history = SimpleNamespace(
        image_path=str(image_path),
        after_description=(
            '```json\n{"character":"1girl, short black hair, black eyes, red dress",'
            '"scene":"closet"}\n```'
        ),
        before_description="",
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_session_by_id",
        AsyncMock(
            return_value=SimpleNamespace(
                id="session-1",
                user_id=DEFAULT_USER_ID,
                current_image_path=str(image_path),
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_history",
        AsyncMock(return_value=[history]),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_session_timeline_until",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_session_attributes",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_session_stats",
        AsyncMock(return_value=None),
    )

    snapshot, resolved_image, appearance, _ = await service._build_snapshot(
        "session-1", None
    )

    assert resolved_image == image_path
    assert appearance == "1girl, short black hair, black eyes"
    assert snapshot["appearance"] == appearance
    assert snapshot["clothing"] == "red dress"


@pytest.mark.asyncio
async def test_history_snapshot_excludes_future_attributes(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    image_path = tmp_path / "source.png"
    image_path.write_bytes(b"image")
    branch_at = datetime.now()
    stats = SimpleNamespace(
        bloom=10,
        shame=20,
        adaptation=5,
        difficulty="normal",
        nsfw_mode=False,
    )
    history = SimpleNamespace(
        id="history-1",
        session_id="session-1",
        created_at=branch_at,
        after_description="青い制服姿",
        before_description="",
    )

    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_session_by_id",
        AsyncMock(
            return_value=SimpleNamespace(
                id="session-1",
                user_id=DEFAULT_USER_ID,
                current_image_path=str(image_path),
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_history_by_id",
        AsyncMock(return_value=history),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.resolve_history_image_file",
        lambda _history: image_path,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_session_timeline_until",
        AsyncMock(return_value=[("action", "扉を調べる")]),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_session_attributes",
        AsyncMock(
            return_value=[
                {
                    "attribute_text": "青い制服",
                    "created_at": (branch_at - timedelta(seconds=1)).isoformat(),
                },
                {
                    "attribute_text": "未来の属性",
                    "created_at": (branch_at + timedelta(seconds=1)).isoformat(),
                },
            ]
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_session_stats",
        AsyncMock(return_value=stats),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.reconstruct_stats_at_history",
        AsyncMock(return_value=stats),
    )

    snapshot, resolved_image, appearance, nsfw_mode = await service._build_snapshot(
        "session-1", "history-1"
    )

    assert resolved_image == image_path
    assert appearance == "青い制服姿"
    assert snapshot["attributes"] == ["青い制服"]
    assert snapshot["timeline"] == [{"type": "action", "text": "扉を調べる"}]
    assert "feeling_text" not in snapshot
    assert nsfw_mode is False


@pytest.mark.asyncio
async def test_source_deletion_keeps_adventure_run_and_run_deletion_removes_turn(
    isolated_db,
) -> None:
    async with isolated_db.async_factory() as database:
        database.add_all(
            [
                User(id="user-1"),
                Session(
                    id="session-1",
                    user_id="user-1",
                    current_image_path="source.png",
                ),
            ]
        )
        await database.flush()
        database.add(
            History(
                id="history-1",
                session_id="session-1",
                instruction="開始地点",
                image_path="source.png",
            )
        )
        await database.flush()
        database.add(
            AdventureRun(
                id="run-1",
                user_id="user-1",
                source_session_id="session-1",
                source_history_id="history-1",
                preset="infiltration",
                title="潜入",
                objective="目的地へ入る",
                constraints_json="[]",
                snapshot_json="{}",
                state_json="{}",
                current_image_path="adventure/current.png",
                initial_image_path="adventure/initial.png",
                text_model="glm-4-6",
                image_provider="novelai",
                image_model="nai-diffusion-4-5-full",
            )
        )
        await database.flush()
        database.add(
            AdventureTurn(
                id="turn-1",
                run_id="run-1",
                client_turn_id="client-turn-1",
                turn_number=1,
                user_input="進む",
                input_kind="free_text",
                narrative="扉の前へ進んだ。",
            )
        )
        await database.commit()

        await database.execute(delete(Session).where(Session.id == "session-1"))
        await database.commit()
        database.expire_all()

        saved_run = await database.scalar(
            select(AdventureRun).where(AdventureRun.id == "run-1")
        )
        saved_turn = await database.scalar(
            select(AdventureTurn).where(AdventureTurn.id == "turn-1")
        )
        assert saved_run is not None
        assert saved_run.source_session_id is None
        assert saved_run.source_history_id is None
        assert saved_run.initial_image_path == "adventure/initial.png"
        assert saved_turn is not None

        await database.execute(delete(AdventureRun).where(AdventureRun.id == "run-1"))
        await database.commit()
        assert (
            await database.scalar(
                select(AdventureTurn).where(AdventureTurn.id == "turn-1")
            )
            is None
        )


def test_equipment_score_choices_initial_prefers_wear_and_explore() -> None:
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    state = {
        "template_state": {
            "worn_items": [],
            "flags": {},
            "score": 0,
            "rule_read": False,
        }
    }
    choices = _equipment_score_choices(template, state, "ja")
    assert choices is not None
    assert len(choices) == 3
    assert choices[0]["label"] == "ショーツを履く"
    assert choices[1]["label"] == "ブラジャーをつける"
    assert choices[2]["label"] == "扉の文章を読む"
    assert all("調べる" not in item["label"] for item in choices[:2])


def test_equipment_score_choices_after_rule_read_uses_look_around() -> None:
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    state = {
        "template_state": {
            "worn_items": ["panties", "bra"],
            "flags": {"rule_read": True},
            "score": 0,
            "rule_read": True,
        }
    }
    choices = _equipment_score_choices(template, state, "ja")
    assert choices is not None
    labels = [item["label"] for item in choices]
    assert labels[0] == "エレガントなプリンセスドレスを着る"
    assert labels[1] == "ティアラをつける"
    assert labels[2] == "部屋を見回す"


def test_equipment_score_choices_almost_complete_offers_pad_and_door() -> None:
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    state = {
        "template_state": {
            "worn_items": ["panties", "bra", "dress", "tiara"],
            "flags": {"rule_read": True},
            "score": 90,
            "rule_read": True,
        }
    }
    choices = _equipment_score_choices(template, state, "ja")
    assert choices is not None
    labels = [item["label"] for item in choices]
    assert labels[0] == "ナプキンをつける"
    assert "扉" in labels[1] and "採点" in labels[1]
    assert labels[2] == "部屋を見回す"


def test_equipment_wear_labels_match_equipment_action_parser() -> None:
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    for item in template["rule"]["items"]:
        item_id = item["id"]
        label = item["labels"]["ja"]
        choice_label = _equipment_wear_choice_label(item_id, label, "ja")
        aliases = tuple(item["aliases"])
        assert _last_equipment_action(choice_label, aliases) == "wear", choice_label


def test_enforce_template_output_keeps_authored_event_choices() -> None:
    service = AdventureService()
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    state = {
        "template_state": {
            "worn_items": ["panties", "bra", "dress", "tiara"],
            "flags": {"rule_read": True},
            "score": 90,
            "rule_read": True,
        },
        "appearance_lock": "1boy, short hair",
    }
    output = AdventureDirectorOutput(
        narrative="扉が反応した。",
        choices=[
            AdventureChoice(id="a", label="LLMの選択肢A"),
            AdventureChoice(id="b", label="LLMの選択肢B"),
            AdventureChoice(id="c", label="LLMの選択肢C"),
        ],
        visual_state=AdventureVisualState(
            location="豪邸の衣装部屋",
            appearance="1boy, short hair",
            clothing="ドレス",
        ),
    )
    resolution = {
        "event": "almost_complete",
        "goal_checked": True,
        "worn_items": ["panties", "bra", "dress", "tiara"],
        "score": 90,
    }
    service._enforce_template_output(template, state, output, resolution, "ja")
    labels = [choice.label for choice in output.choices]
    assert labels == [
        "扉の文章をもう一度読む",
        "生理用品の棚を詳しく調べる",
        "身につけた品を確認する",
    ]


def test_enforce_template_output_overrides_llm_with_equipment_choices() -> None:
    service = AdventureService()
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    state = {
        "template_state": {
            "worn_items": [],
            "flags": {},
            "score": 0,
            "rule_read": False,
        },
        "appearance_lock": "1boy, short hair",
    }
    output = AdventureDirectorOutput(
        narrative="部屋で目を覚ました。",
        choices=[
            AdventureChoice(id="a", label="ドレスを調べる"),
            AdventureChoice(id="b", label="下着を調べる"),
            AdventureChoice(id="c", label="鏡を見る"),
        ],
        visual_state=AdventureVisualState(
            location="豪邸の衣装部屋",
            appearance="1boy, short hair",
            clothing="衣服を身につけていない",
        ),
    )
    resolution = {
        "event": "continue",
        "goal_checked": False,
        "worn_items": [],
        "score": 0,
    }
    service._enforce_template_output(template, state, output, resolution, "ja")
    labels = [choice.label for choice in output.choices]
    assert labels == [
        "ショーツを履く",
        "ブラジャーをつける",
        "扉の文章を読む",
    ]


def test_character_reference_strength_keeps_fresh_portrait_strong() -> None:
    # このターンの新衣装で描いた立ち絵を参照する場合は衣装変更でも弱めない
    assert _character_reference_strength(
        outfit_changed=True, has_fresh_portrait=True
    ) == (0.85, 1.0)


def test_character_reference_strength_weakens_only_initial_reference() -> None:
    # 旧衣装の初期画像を参照する場合のみ、衣装変更時に弱参照へ落とす
    assert _character_reference_strength(
        outfit_changed=True, has_fresh_portrait=False
    ) == (0.35, 0.55)
    assert _character_reference_strength(
        outfit_changed=False, has_fresh_portrait=False
    ) == (0.85, 1.0)


def test_scene_base_tags_merge_player_outfit_only_when_solo() -> None:
    solo_prompt = AdventureImagePromptOutput(
        scene_tags="luxury hall, night, warm lighting",
        player_tags="mature woman, navy evening dress",
        npc_tags=[],
    )
    merged = _compose_scene_base_tags(solo_prompt)
    assert merged.startswith("mature woman, navy evening dress")
    assert "luxury hall, night, warm lighting" in merged

    with_npc = AdventureImagePromptOutput(
        scene_tags="luxury hall, night, warm lighting",
        player_tags="mature woman, navy evening dress",
        npc_tags=["security guard uniform"],
    )
    assert _compose_scene_base_tags(with_npc) == "luxury hall, night, warm lighting"


def test_visual_state_clamps_overlong_appearance_instead_of_failing() -> None:
    # LLMが上限超過の文字列を返しても検証エラーでターンを失わず、切り詰めて通す
    long_appearance = ", ".join(f"tag{i:03d}" for i in range(300))
    state = AdventureVisualState(location="部屋", appearance=long_appearance)
    assert 0 < len(state.appearance) <= 1200
    assert state.appearance.startswith("tag000")
    assert not state.appearance.endswith(",")


def test_visual_state_keeps_text_within_limit_unchanged() -> None:
    state = AdventureVisualState(location="部屋", appearance="1girl, short hair")
    assert state.appearance == "1girl, short hair"


def test_image_prompt_output_clamps_overlong_player_tags() -> None:
    long_tags = ", ".join(f"tag{i:03d}" for i in range(300))
    prompt = AdventureImagePromptOutput(scene_tags="room", player_tags=long_tags)
    assert 0 < len(prompt.player_tags) <= 1200
    assert prompt.player_tags.startswith("tag000")


# ---------------------------------------------------------------------------
# 巻き戻しとエピローグ


def test_merge_output_epilogue_ignores_llm_and_turn_limit_endings() -> None:
    service = AdventureService()
    run = make_run(turn_count=7)
    # LLM の failure 申告もターン上限到達も continue に倒す
    _, status, _, _ = service._merge_output(
        run, make_output(completed=[], ending="failure"), 8, epilogue=True
    )
    assert status == "continue"


def test_merge_output_epilogue_keeps_existing_ending_summary() -> None:
    service = AdventureService()
    run = make_run(turn_count=9)
    state = __import__("json").loads(run.state_json)
    state["completed_milestones"] = [
        item["id"] for item in PRESETS["infiltration"]["milestones"]
    ]
    state["ending_summary"] = "確定済みのリザルト"
    _, status, _, _ = service._merge_output(
        run,
        make_output(
            completed=[item["id"] for item in PRESETS["infiltration"]["milestones"]]
        ),
        10,
        state_override=state,
        epilogue=True,
    )
    # 全達成が継続しているだけでは再エンディングせず、リザルトも消さない
    assert status == "continue"
    assert state["ending_summary"] == "確定済みのリザルト"


def test_merge_output_epilogue_reverses_only_on_new_completion() -> None:
    service = AdventureService()
    run = make_run(turn_count=9)
    milestone_ids = [item["id"] for item in PRESETS["infiltration"]["milestones"]]
    state = __import__("json").loads(run.state_json)
    state["completed_milestones"] = milestone_ids[:1]
    _, status, _, _ = service._merge_output(
        run,
        make_output(completed=milestone_ids),
        10,
        state_override=state,
        epilogue=True,
    )
    # エピローグ中に新規で全達成へ遷移したときだけ成功へ逆転する
    assert status == "success"


def _turn_state(marker: str, **extra) -> dict:
    state = {
        "milestones": PRESETS["infiltration"]["milestones"],
        "completed_milestones": [],
        "clues": [marker],
        "visual_state": {
            "location": marker,
            "appearance": "開始時の姿",
            "clothing": "",
            "surroundings": "",
            "main_characters": [],
        },
        "choices": [
            {"id": f"c-{marker}", "label": f"{marker}を調べる"},
            {"id": f"c-{marker}-2", "label": f"{marker}で話す"},
            {"id": f"c-{marker}-3", "label": f"{marker}から移動する"},
        ],
        "opening_narrative": "開幕",
        "use_precise_reference": False,
        "enable_composite_scene": True,
    }
    state.update(extra)
    return state


async def _seed_rewind_run(session_factory, tmp_path, *, opening_state=None) -> None:
    json = __import__("json")
    async with session_factory() as db:
        db.add(User(id=DEFAULT_USER_ID))
        await db.flush()
        db.add(
            AdventureRun(
                id="run-1",
                user_id=DEFAULT_USER_ID,
                preset="infiltration",
                title="潜入",
                objective="目的地へ入る",
                constraints_json="[]",
                snapshot_json="{}",
                state_json=json.dumps(
                    _turn_state("t3", use_precise_reference=True),
                    ensure_ascii=False,
                ),
                opening_state_json=(
                    json.dumps(opening_state, ensure_ascii=False)
                    if opening_state
                    else None
                ),
                current_image_path=str(tmp_path / "run-1" / "turn-3-c3.png"),
                initial_image_path=str(tmp_path / "run-1" / "initial.png"),
                status="active",
                turn_count=3,
                max_turns=8,
                text_model="glm-4-6",
                image_provider="novelai",
                image_model="nai-diffusion-4-5-full",
            )
        )
        await db.flush()
        for number in (1, 2, 3):
            db.add(
                AdventureTurn(
                    id=f"turn-{number}",
                    run_id="run-1",
                    client_turn_id=f"client-{number}",
                    turn_number=number,
                    user_input=f"行動{number}",
                    input_kind="free_text",
                    narrative=f"ターン{number}の物語",
                    state_delta_json=json.dumps(
                        _turn_state(f"t{number}"), ensure_ascii=False
                    ),
                    image_path=str(tmp_path / "run-1" / f"turn-{number}-c{number}.png"),
                    portrait_image_path=(
                        str(tmp_path / "run-1" / f"portrait-{number}-c{number}.png")
                        if number != 2
                        else None
                    ),
                )
            )
        await db.commit()
    run_dir = tmp_path / "run-1"
    run_dir.mkdir(parents=True, exist_ok=True)
    for name in (
        "initial.png",
        "turn-0-open.png",
        "background-abc.png",
        "turn-1-c1.png",
        "turn-2-c2.png",
        "turn-3-c3.png",
        "portrait-1-c1.png",
        "portrait-3-c3.png",
        "partner-3-c3.png",
    ):
        (run_dir / name).write_bytes(b"png")


def _patched_service(tmp_path) -> AdventureService:
    """isolated_db が session factory を差し替え済みの前提で、素の service を組み立てる。"""
    service = AdventureService.__new__(AdventureService)
    service._run_locks = __import__("collections").defaultdict(
        __import__("asyncio").Lock
    )
    service._images_dir = tmp_path
    return service


@pytest.mark.asyncio
async def test_rewind_restores_state_and_deletes_later_turns(
    isolated_db, tmp_path
) -> None:
    session_factory = isolated_db.async_factory
    await _seed_rewind_run(session_factory, tmp_path)
    service = _patched_service(tmp_path)

    result = await service.rewind_to_turn("run-1", 1)

    assert result["turn_count"] == 1
    assert [turn["turn_number"] for turn in result["turns"]] == [1]
    assert result["clues"] == ["t1"]
    assert result["visual_state"]["location"] == "t1"
    assert result["choices"][0]["id"] == "c-t1"
    # 画像設定は現在値(use_precise_reference=True)を引き継ぐ
    assert result["use_precise_reference"] is True
    assert result["status"] == "active"
    # 画像は対象手番のものへ戻り、以降の画像だけが消える
    assert result["current_image_url"].endswith("turn-1-c1.png")
    assert (tmp_path / "run-1" / "turn-1-c1.png").exists()
    assert not (tmp_path / "run-1" / "turn-2-c2.png").exists()
    assert not (tmp_path / "run-1" / "turn-3-c3.png").exists()
    assert not (tmp_path / "run-1" / "portrait-3-c3.png").exists()
    assert not (tmp_path / "run-1" / "partner-3-c3.png").exists()
    # 開幕・初期・背景ファイルは保護される
    assert (tmp_path / "run-1" / "turn-0-open.png").exists()
    assert (tmp_path / "run-1" / "initial.png").exists()
    assert (tmp_path / "run-1" / "background-abc.png").exists()


@pytest.mark.asyncio
async def test_rewind_recovers_missing_portrait_from_earlier_turn(
    isolated_db, tmp_path
) -> None:
    session_factory = isolated_db.async_factory
    await _seed_rewind_run(session_factory, tmp_path)
    service = _patched_service(tmp_path)

    # turn 2 は portrait 欠落 → turn 1 の立ち絵で補う
    result = await service.rewind_to_turn("run-1", 2)

    assert result["turn_count"] == 2
    assert result["portrait_image_url"].endswith("portrait-1-c1.png")


@pytest.mark.asyncio
async def test_rewind_restores_ended_run_to_active(isolated_db, tmp_path) -> None:
    json = __import__("json")
    session_factory = isolated_db.async_factory
    await _seed_rewind_run(session_factory, tmp_path)
    async with session_factory() as db:
        run = await db.get(AdventureRun, "run-1")
        run.status = "failure"
        run.ending_title = "ミッション失敗"
        run.ending_summary = "捕まった"
        state = json.loads(run.state_json)
        state["ending_summary"] = "捕まった"
        state["final_status"] = "failure"
        state["epilogue"] = True
        run.state_json = json.dumps(state, ensure_ascii=False)
        await db.commit()
    service = _patched_service(tmp_path)

    result = await service.rewind_to_turn("run-1", 2)

    assert result["status"] == "active"
    assert result["ending_title"] is None
    assert result["ending_summary"] is None
    assert result["epilogue"] is False


@pytest.mark.asyncio
async def test_rewind_keeps_final_status_recorded_in_target_turn(
    isolated_db, tmp_path
) -> None:
    json = __import__("json")
    session_factory = isolated_db.async_factory
    await _seed_rewind_run(session_factory, tmp_path)
    async with session_factory() as db:
        # turn 2 をエンディング(failure)確定後のエピローグターンに見立てる
        turn = await db.get(AdventureTurn, "turn-2")
        state = json.loads(turn.state_delta_json)
        state["final_status"] = "failure"
        state["final_ending_title"] = "ミッション失敗"
        state["ending_summary"] = "捕まった"
        state["epilogue"] = True
        turn.state_delta_json = json.dumps(state, ensure_ascii=False)
        run = await db.get(AdventureRun, "run-1")
        run.status = "failure"
        await db.commit()
    service = _patched_service(tmp_path)

    result = await service.rewind_to_turn("run-1", 2)

    assert result["status"] == "failure"
    assert result["ending_title"] == "ミッション失敗"
    assert result["ending_summary"] == "捕まった"
    assert result["epilogue"] is True


@pytest.mark.asyncio
async def test_rewind_noop_and_invalid_turn_numbers(isolated_db, tmp_path) -> None:
    session_factory = isolated_db.async_factory
    await _seed_rewind_run(session_factory, tmp_path)
    service = _patched_service(tmp_path)

    noop = await service.rewind_to_turn("run-1", 3)
    assert noop["turn_count"] == 3
    assert len(noop["turns"]) == 3

    with pytest.raises(AdventureError) as negative:
        await service.rewind_to_turn("run-1", -1)
    assert negative.value.code == "invalid_turn_number"
    with pytest.raises(AdventureError) as beyond:
        await service.rewind_to_turn("run-1", 4)
    assert beyond.value.code == "invalid_turn_number"


@pytest.mark.asyncio
async def test_rewind_to_opening_requires_snapshot(isolated_db, tmp_path) -> None:
    session_factory = isolated_db.async_factory
    await _seed_rewind_run(session_factory, tmp_path)
    service = _patched_service(tmp_path)

    listed = await service.rewind_to_turn("run-1", 3)
    assert listed["can_rewind_to_opening"] is False
    with pytest.raises(AdventureError) as error:
        await service.rewind_to_turn("run-1", 0)
    assert error.value.code == "opening_state_unavailable"


@pytest.mark.asyncio
async def test_rewind_to_opening_restores_snapshot(isolated_db, tmp_path) -> None:
    session_factory = isolated_db.async_factory
    opening = {
        "state": _turn_state("opening"),
        "current_image_path": str(tmp_path / "run-1" / "turn-0-open.png"),
        "portrait_image_path": None,
        "background_image_path": None,
    }
    await _seed_rewind_run(session_factory, tmp_path, opening_state=opening)
    service = _patched_service(tmp_path)

    result = await service.rewind_to_turn("run-1", 0)

    assert result["can_rewind_to_opening"] is True
    assert result["turn_count"] == 0
    assert result["turns"] == []
    assert result["visual_state"]["location"] == "opening"
    assert result["current_image_url"].endswith("turn-0-open.png")


@pytest.mark.asyncio
async def test_start_epilogue_validation_and_idempotency(isolated_db, tmp_path) -> None:
    session_factory = isolated_db.async_factory
    await _seed_rewind_run(session_factory, tmp_path)
    service = _patched_service(tmp_path)

    # 進行中の run には付与できない
    with pytest.raises(AdventureError) as active:
        await service.start_epilogue("run-1")
    assert active.value.code == "run_not_completed"

    async with session_factory() as db:
        run = await db.get(AdventureRun, "run-1")
        run.status = "failure"
        run.ending_title = "ミッション失敗"
        await db.commit()

    first = await service.start_epilogue("run-1")
    assert first["epilogue"] is True
    assert first["status"] == "failure"
    assert first["ending_title"] == "ミッション失敗"
    # 二重付与は no-op 成功
    second = await service.start_epilogue("run-1")
    assert second["epilogue"] is True


def test_romance_replay_player_selection_restores_stored_choice() -> None:
    # テンプレートキャラクター形式
    assert _romance_replay_player_selection(
        {"sim": {"player_character_id": "char2"}}
    ) == ("char2", None, None, None, None)
    # セッション形式は時点IDも復元する
    assert _romance_replay_player_selection(
        {"sim": {"player_character_id": "session:abc", "player_history_id": "42"}}
    ) == (None, "abc", "42", None, None)
    # 時点IDを持たない旧runはセッションの現在状態
    assert _romance_replay_player_selection(
        {"sim": {"player_character_id": "session:abc"}}
    ) == (None, "abc", None, None, None)
    # Prompt Expander エントリ形式
    assert _romance_replay_player_selection(
        {"sim": {"player_character_id": "prompt_expander:pe-1"}}
    ) == (None, None, None, "pe-1", None)
    # キャラクターメイクのキャラクター形式(テンプレート ID 扱いにしない)
    assert _romance_replay_player_selection(
        {"sim": {"player_character_id": "character:preset-1"}}
    ) == (None, None, None, None, "preset-1")
    # 主人公情報のないさらに古いrunは既定キャラクターへフォールバック
    assert _romance_replay_player_selection({"sim": {}}) == (
        None,
        None,
        None,
        None,
        None,
    )
    assert _romance_replay_player_selection({}) == (None, None, None, None, None)


@pytest.mark.asyncio
async def test_setup_romance_uses_prompt_expander_entry_as_player(
    monkeypatch, tmp_path
) -> None:
    """主人公に Prompt Expander エントリを選ぶと、その姿と参照を主人公に使う。"""
    service = AdventureService()
    build_snapshot = AsyncMock(
        return_value=(
            {"character_name": None, "clothing": "pink bra"},
            tmp_path / "pe.png",
            "1girl, silver hair",
            False,
        )
    )
    monkeypatch.setattr(service, "_build_snapshot", build_snapshot)
    monkeypatch.setattr(
        service,
        "_generate_structured_output",
        AsyncMock(return_value=SimpleNamespace(partner_speech_style="")),
    )
    source = SimpleNamespace(
        romance_player_prompt_expander_entry_id="pe-1",
        romance_player_session_id=None,
        romance_player_history_id=None,
        romance_player_character_id=None,
        romance_player_character_preset_id=None,
        player_name_override="サクラ",
    )

    romance = await service._setup_romance(
        source,
        SimpleNamespace(companion_mode=False, romance_partner_speech_style=""),
        SimpleNamespace(max_turns=20, setting="", objective="", constraints=[]),
        snapshot={},
        partner_appearance="",
        partner_image=tmp_path / "partner.png",
        text_model="glm-4-6",
        language="ja",
    )

    assert build_snapshot.await_args.kwargs == {
        "source_prompt_expander_entry_id": "pe-1"
    }
    assert romance.player_ref == "prompt_expander:pe-1"
    assert romance.player_appearance == "1girl, silver hair"
    assert romance.player_image == tmp_path / "pe.png"
    # 主人公側の素材の服装を開幕の服装へ引き継ぐ
    assert romance.player_clothing == "pink bra"
    # エントリは名前を持たないため、セットアップで指定した呼び名を使う
    assert romance.player_name == "サクラ"


def test_apply_appearance_lock_updates_lock_only_on_alter_turn() -> None:
    service = AdventureService()
    state = {"appearance_lock": "1boy, black hair, short hair"}
    altered = AdventureVisualState(
        location="street",
        appearance="1boy, black hair, short hair, cat ears",
        main_characters=[],
    )
    service._apply_appearance_lock(state, altered, allow_update=True)
    assert state["appearance_lock"] == "1boy, black hair, short hair, cat ears"
    assert altered.appearance == "1boy, black hair, short hair, cat ears"

    # 通常ターンは更新後のロックで従来どおり上書きされる
    drifted = AdventureVisualState(
        location="street", appearance="blonde hair", main_characters=[]
    )
    service._apply_appearance_lock(state, drifted)
    assert drifted.appearance == "1boy, black hair, short hair, cat ears"

    # alter ターンでも空白のみの出力はロックを更新せず従来適用へ倒す
    blank = AdventureVisualState(location="street", appearance=" ", main_characters=[])
    service._apply_appearance_lock(state, blank, allow_update=True)
    assert state["appearance_lock"] == "1boy, black hair, short hair, cat ears"
    assert blank.appearance == "1boy, black hair, short hair, cat ears"


def make_partner_visual_output(
    npc_tags: list[str], *, partner_name: str = "ミユキ"
) -> AdventureVisualOutput:
    """攻略対象を1人だけ含む visual 出力を組み立てる。"""
    return AdventureVisualOutput(
        scene_tags="beach, sunset",
        player_tags="female, 1girl, blonde hair, white t-shirt",
        npc_tags=npc_tags,
        visual_state=AdventureVisualState(
            location="砂浜",
            appearance="金髪の少女",
            clothing="白いTシャツ",
            main_characters=[
                {
                    "name": partner_name,
                    "description": "黒髪の青年",
                    "clothing": "白いTシャツ",
                }
            ],
        ),
    )


def test_identity_tags_only_drops_clothing_and_scene_tags() -> None:
    assert (
        _identity_tags_only(
            "male, 1boy, black hair, white shirt, black pants, standing"
        )
        == "male, 1boy, black hair"
    )
    # 服装も情景も無ければ全部残る
    assert _identity_tags_only("female, 1girl, blonde hair") == (
        "female, 1girl, blonde hair"
    )
    assert _identity_tags_only("") == ""
    assert _identity_tags_only(" , ") == ""


def test_apply_partner_appearance_lock_writes_identity_tags() -> None:
    """現実改変ターンの visual 出力から相手の外見を書き戻す(服装は混ぜない)。"""
    service = AdventureService()
    state = {
        "sim": {
            "partner_name": "ミユキ",
            "partner_appearance": "female, 1girl, long blonde hair",
        }
    }
    visual = make_partner_visual_output(
        ["male, 1boy, black hair, short hair, white t-shirt, black pants"]
    )
    service._apply_partner_appearance_lock(state, visual)
    assert state["sim"]["partner_appearance"] == ("male, 1boy, black hair, short hair")


def test_apply_partner_appearance_lock_is_noop_without_partner_entry() -> None:
    """相手を特定できない・同一性タグが取れないケースは既存値を消さない。"""
    service = AdventureService()
    original = "female, 1girl, long blonde hair"

    # 非romance(sim なし)は例外を出さずに何もしない
    non_romance: dict[str, object] = {}
    service._apply_partner_appearance_lock(
        non_romance, make_partner_visual_output(["male, 1boy, black hair"])
    )
    assert non_romance == {}

    def run_case(visual: AdventureVisualOutput, partner_name: str = "ミユキ") -> str:
        state = {"sim": {"partner_name": partner_name, "partner_appearance": original}}
        service._apply_partner_appearance_lock(state, visual)
        return state["sim"]["partner_appearance"]

    # partner_name が空
    assert run_case(make_partner_visual_output(["male, 1boy"]), partner_name="") == (
        original
    )
    # その手番の場面に相手が居ない
    absent = AdventureVisualOutput(
        scene_tags="empty classroom",
        player_tags="female, 1girl",
        npc_tags=[],
        visual_state=AdventureVisualState(
            location="教室", appearance="金髪の少女", main_characters=[]
        ),
    )
    assert run_case(absent) == original
    # 名前が一致しない
    assert run_case(
        make_partner_visual_output(["male, 1boy"], partner_name="サキ")
    ) == (original)
    # npc_tags が main_characters の数に足りない
    assert run_case(make_partner_visual_output([])) == original
    # 同一性タグが無く服装だけ
    assert (
        run_case(make_partner_visual_output(["school uniform, black shoes"]))
        == original
    )
    # 空白のみ
    assert run_case(make_partner_visual_output([" "])) == original


def test_partner_turn_portrait_tags_skips_when_partner_absent() -> None:
    """場面に居ない相手は描き直さない(裸・改変前の姿へ戻る事故を防ぐ)。"""
    from gateway.services.adventure_service import (
        _romance_partner_turn_portrait_tags,
    )

    stale = "female, 1girl, long blonde hair, large breasts"
    # 相手が main_characters に居ない手番は空文字 = 前の1枚を維持
    assert _romance_partner_turn_portrait_tags([], [], "ミユキ", stale) == ""
    assert (
        _romance_partner_turn_portrait_tags(
            [{"name": "店員", "description": "レジ係", "clothing": "制服"}],
            ["shop clerk, uniform"],
            "ミユキ",
            stale,
        )
        == ""
    )
    # 居る手番はその手番の npc_tags を使う(改変後の姿が入っている)
    present = [
        {"name": "ミユキ", "description": "黒髪の青年", "clothing": "白いTシャツ"}
    ]
    assert (
        _romance_partner_turn_portrait_tags(
            present, ["male, 1boy, black hair, white t-shirt"], "ミユキ", stale
        )
        == "male, 1boy, black hair, white t-shirt"
    )
    # 居るが npc_tags を取れない場合だけ sim の外見と服装で補う
    assert (
        _romance_partner_turn_portrait_tags(present, [], "ミユキ", stale)
        == f"{stale}, 白いTシャツ"
    )


def test_appearance_diverged_requires_both_values() -> None:
    """開始時の値が無い旧 run は乖離扱いにしない。"""
    assert _appearance_diverged({}) is False
    assert _appearance_diverged({"appearance_lock": "1boy, black hair"}) is False
    assert _appearance_diverged({"initial_appearance_lock": "1boy"}) is False
    same = {
        "initial_appearance_lock": "1boy, black hair",
        # 空白と大文字小文字の揺れは乖離としない
        "appearance_lock": "1Boy,   black  hair",
    }
    assert _appearance_diverged(same) is False
    assert (
        _appearance_diverged(
            {
                "initial_appearance_lock": "1boy, black hair",
                "appearance_lock": "1girl, blonde hair",
            }
        )
        is True
    )


def test_partner_appearance_diverged_requires_sim_and_both_values() -> None:
    assert _partner_appearance_diverged({}) is False
    assert (
        _partner_appearance_diverged({"initial_partner_appearance": "1girl"}) is False
    )
    assert (
        _partner_appearance_diverged(
            {
                "initial_partner_appearance": "1girl, blonde hair",
                "sim": {"partner_appearance": "1girl,  Blonde   hair"},
            }
        )
        is False
    )
    assert (
        _partner_appearance_diverged(
            {
                "initial_partner_appearance": "1girl, blonde hair",
                "sim": {"partner_appearance": "1boy, black hair"},
            }
        )
        is True
    )


def test_resolution_prompt_disables_clue_tracking_when_off() -> None:
    service = AdventureService()
    disabled = service._resolution_system_prompt("ja", include_clues=False)
    assert "discovered_clues must always be an empty list" in disabled
    assert "discovered_clues must always be an empty list" not in (
        service._resolution_system_prompt("ja")
    )


def test_visual_prompt_allows_declared_reality_changes_only() -> None:
    service = AdventureService()
    prompt = service._visual_system_prompt("ja")
    assert "reality_rule_declared_this_turn declares a change" in prompt
    assert "reality_rules are established facts of this world" in prompt
    # 体が変わる宣言では服装ロックを解除し、服は体に従わせる
    assert "clothing follows the body" in prompt
    assert "swaps or exchanges the player with another character" in prompt
    # 例外に当たらないターンは従来どおり服装を維持する
    assert "Otherwise keep previous_visual_state.clothing unchanged" in prompt


def test_narrative_prompt_allows_declared_identity_and_clothing_change() -> None:
    """本文側は visual の主入力なので、同じ例外を持たないと服装が引き継がれる。"""
    service = AdventureService()
    prompt = service._narrative_system_prompt("ja")
    assert "narrate the player already in the new body" in prompt
    assert "clothing follows the body" in prompt
    assert "also exchanges their outfits" in prompt


# ---------------------------------------------------------------------------
# プロバイダー切り替え (openrouter / selfhost)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_generate_text_uses_configured_provider_and_records_cost(
    monkeypatch,
) -> None:
    """テキスト生成は feeling_provider に従い、API料金を集計へ加算する。"""
    from gateway.services import adventure_service as module

    monkeypatch.setattr(app_settings, "feeling_provider", "openrouter")
    generate_text = AsyncMock(return_value=SimpleNamespace(content="ok", cost_usd=0.5))
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text",
        generate_text,
    )

    from gateway.services.cost_tracker import begin_cost_tracking

    tracker = begin_cost_tracking()
    content = await module._generate_text("sys", "user", text_model="glm-4-6")

    assert content == "ok"
    assert generate_text.await_args.kwargs["provider_override"] == "openrouter"
    assert tracker.total_usd == pytest.approx(0.5)


def test_flatten_scene_prompt_labels_all_roles() -> None:
    from gateway.services.adventure_service import _flatten_scene_prompt

    prompt = _flatten_scene_prompt(
        "night street", "young man, casual", ["woman, red dress"]
    )

    assert "Scene: night street" in prompt
    assert "Main character in the center foreground: young man, casual" in prompt
    assert "Secondary character 1" in prompt
    assert "woman, red dress" in prompt


def _make_background_run_fixtures(tmp_path):
    run = SimpleNamespace(id="run-1")
    persisted_run = SimpleNamespace(
        id="run-1", background_image_path=None, updated_at=None
    )

    return (
        run,
        persisted_run,
        fake_database_factory({(AdventureRun, None): persisted_run}),
    )


@pytest.mark.asyncio
async def test_generate_background_image_openrouter_uses_txt2img(
    monkeypatch, tmp_path
) -> None:
    """OpenRouterでは generate_scenery ではなく txt2img で背景を生成する。"""
    monkeypatch.setattr(app_settings, "image_provider", "openrouter")
    service = AdventureService()
    service._images_dir = tmp_path
    (tmp_path / "run-1").mkdir()
    run, persisted_run, database_factory = _make_background_run_fixtures(tmp_path)

    generate_image = AsyncMock(
        return_value=SimpleNamespace(images=[b"bg"], cost_usd=0.01)
    )
    generate_scenery = AsyncMock()
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        generate_image,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_scenery",
        generate_scenery,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        database_factory,
    )

    background_path = await service._generate_background_image_unlocked(
        "run-1", scene_tags="scenery tags", nsfw_mode=False
    )

    generate_scenery.assert_not_awaited()
    image_kwargs = generate_image.await_args.kwargs
    assert image_kwargs["provider_override"] == "openrouter"
    assert image_kwargs["image_bytes"] is None
    assert background_path.name == "background.png"
    assert persisted_run.background_image_path == str(background_path)


@pytest.mark.asyncio
async def test_generate_background_image_selfhost_uses_txt2img(
    monkeypatch, tmp_path
) -> None:
    """selfhost(ComfyUI)でも編集元画像なしの txt2img で横長の背景を生成する。"""
    monkeypatch.setattr(app_settings, "image_provider", "selfhost")
    service = AdventureService()
    service._images_dir = tmp_path
    run, persisted_run, database_factory = _make_background_run_fixtures(tmp_path)

    generate_image = AsyncMock(return_value=SimpleNamespace(images=[b"bg"]))
    generate_scenery = AsyncMock()
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        generate_image,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_scenery",
        generate_scenery,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        database_factory,
    )

    background_path = await service._generate_background_image_unlocked(
        "run-1", scene_tags="scenery tags", nsfw_mode=False
    )

    generate_scenery.assert_not_awaited()
    image_kwargs = generate_image.await_args.kwargs
    assert image_kwargs["provider_override"] == "selfhost"
    assert image_kwargs["image_bytes"] is None
    assert image_kwargs["size_override"] == "landscape"
    assert "no people" in generate_image.await_args.args[0]
    assert "no humans" in generate_image.await_args.args[0]
    assert background_path.read_bytes() == b"bg"
    assert persisted_run.background_image_path == str(background_path)


@pytest.mark.asyncio
async def test_ensure_romance_background_selfhost_generates(
    monkeypatch, tmp_path
) -> None:
    """selfhost でも現在地キーで背景を生成し、キャッシュへ登録する。"""
    monkeypatch.setattr(app_settings, "image_provider", "selfhost")
    service = AdventureService()
    service._images_dir = tmp_path
    run = SimpleNamespace(id="run-1", state_json="{}", background_image_path=None)
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    generated = tmp_path / "run-1" / "background-abcd1234.png"
    generate = AsyncMock(return_value=generated)
    monkeypatch.setattr(service, "_generate_background_image_unlocked", generate)

    result = await service._ensure_romance_background_unlocked(
        "run-1", scene_tags="cafe", location="喫茶店", slot=None, nsfw_mode=False
    )

    assert result is not None
    path, cache = result
    assert path == generated
    assert cache == {"喫茶店": generated.name}
    generate.assert_awaited_once()


@pytest.mark.asyncio
async def test_generate_portrait_openrouter_uses_reference_as_edit_source(
    monkeypatch, tmp_path
) -> None:
    """OpenRouterの立ち絵は参照画像を編集元に渡して同一性を保つ。"""
    monkeypatch.setattr(app_settings, "image_provider", "openrouter")
    service = AdventureService()
    service._images_dir = tmp_path
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    initial_path = run_dir / "initial.png"
    initial_path.write_bytes(b"initial")
    run = SimpleNamespace(
        id="run-1",
        state_json=(
            '{"use_precise_reference": false, "visual_state":{"location":"売り場",'
            '"appearance":"黒髪","clothing":"紺色のドレス","surroundings":"婦人服売り場",'
            '"main_characters":[]}}'
        ),
        current_image_path=str(initial_path),
        initial_image_path=str(initial_path),
        text_model="glm-4-6",
        image_model="nai-diffusion-4-5-full",
        nsfw_mode=False,
        turn_count=1,
    )
    persisted_run = SimpleNamespace(
        id="run-1",
        portrait_image_path=None,
        updated_at=None,
        state_json="{}",
    )

    generate_image = AsyncMock(
        return_value=SimpleNamespace(images=[b"portrait"], cost_usd=0.02)
    )
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"nsfw_mode": False, "language": "ja"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text",
        AsyncMock(
            return_value=SimpleNamespace(
                content=make_image_prompt_content(with_guard=False)
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        generate_image,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, None): persisted_run}),
    )

    await service._generate_portrait_unlocked("run-1", None, turn_number=1)

    image_kwargs = generate_image.await_args.kwargs
    assert image_kwargs["provider_override"] == "openrouter"
    assert image_kwargs["image_bytes"] == b"initial"
    # NovelAI専用パラメータは渡さない
    assert "characters" not in image_kwargs
    assert "character_references" not in image_kwargs
    prompt = generate_image.await_args.args[0]
    assert prompt.startswith("Redraw the exact character")


# NanoGPT: 絵を文章だけから描くモデルには編集元・参照画像を送らない


def _nanogpt_adventure_run(tmp_path, monkeypatch) -> tuple[AdventureService, AsyncMock]:
    monkeypatch.setattr(app_settings, "image_provider", "nanogpt")
    service = AdventureService()
    service._images_dir = tmp_path
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    initial_path = run_dir / "initial.png"
    initial_path.write_bytes(b"initial")
    run = SimpleNamespace(
        id="run-1",
        state_json=(
            '{"use_precise_reference": false, "visual_state":{"location":"売り場",'
            '"appearance":"黒髪","clothing":"紺色のドレス","surroundings":"婦人服売り場",'
            '"main_characters":[]}}'
        ),
        current_image_path=str(initial_path),
        initial_image_path=str(initial_path),
        background_image_path=None,
        text_model="glm-4-6",
        image_model="nai-diffusion-4-5-full",
        nsfw_mode=False,
        turn_count=1,
    )
    persisted_run = SimpleNamespace(
        id="run-1",
        portrait_image_path=None,
        background_image_path=None,
        updated_at=None,
        state_json="{}",
    )
    generate_image = AsyncMock(
        return_value=SimpleNamespace(images=[b"picture"], cost_usd=None)
    )
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"nsfw_mode": False, "language": "ja"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text",
        AsyncMock(
            return_value=SimpleNamespace(
                content=make_image_prompt_content(with_guard=False)
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        generate_image,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, None): persisted_run}),
    )
    return service, generate_image


@pytest.mark.asyncio
async def test_nanogpt_adventure_portrait_is_drawn_from_tags(
    tmp_path, monkeypatch
) -> None:
    service, generate_image = _nanogpt_adventure_run(tmp_path, monkeypatch)

    await service._generate_portrait_unlocked(
        "run-1", None, turn_number=1, seed_override=9
    )

    kwargs = generate_image.await_args.kwargs
    assert kwargs["provider_override"] == "nanogpt"
    assert kwargs["image_bytes"] is None
    assert (kwargs["seed"], kwargs["size_override"]) == (9, "portrait")
    assert not generate_image.await_args.args[0].startswith("Redraw")


@pytest.mark.asyncio
async def test_nanogpt_adventure_portrait_edits_the_reference_with_an_edit_model(
    tmp_path, monkeypatch
) -> None:
    nanogpt_config.set_nanogpt_config(image_model="qwen-image")
    service, generate_image = _nanogpt_adventure_run(tmp_path, monkeypatch)

    await service._generate_portrait_unlocked("run-1", None, turn_number=1)

    assert generate_image.await_args.kwargs["image_bytes"] == b"initial"
    assert generate_image.await_args.args[0].startswith("Redraw the exact character")


@pytest.mark.asyncio
async def test_nanogpt_adventure_background_is_drawn_from_tags_only(
    tmp_path, monkeypatch
) -> None:
    service, generate_image = _nanogpt_adventure_run(tmp_path, monkeypatch)

    await service._generate_background_image_unlocked(
        "run-1", scene_tags="cafe interior", nsfw_mode=False
    )

    prompt = generate_image.await_args.args[0]
    kwargs = generate_image.await_args.kwargs
    assert prompt.startswith("no humans, empty, uninhabited, scenery")
    assert "Generate one wide background" not in prompt
    assert kwargs["image_bytes"] is None
    assert kwargs["size_override"] == "landscape"


@pytest.mark.asyncio
async def test_nanogpt_adventure_scene_sends_character_frames_without_an_edit_source(
    tmp_path, monkeypatch
) -> None:
    service, generate_image = _nanogpt_adventure_run(tmp_path, monkeypatch)
    monkeypatch.setattr(service, "_mark_image_failed", AsyncMock())

    await service._generate_image_unlocked("run-1", None, turn_number=1)

    kwargs = generate_image.await_args.kwargs
    assert kwargs["provider_override"] == "nanogpt"
    assert kwargs["image_bytes"] is None
    assert "reference_image_bytes" not in kwargs
    assert kwargs["size_override"] == "landscape"
    assert kwargs["characters"][0]["position"] == (0.55, 0.5)
    assert (
        "Create one single-frame illustration" not in generate_image.await_args.args[0]
    )


def test_progressive_reality_rules_detects_per_turn_changes() -> None:
    rules = [
        "主人公はターン毎に徐々に女体化する",
        "誰もその変化に違和感を持たない",
        "The player becomes more feminine every turn",
    ]
    assert _progressive_reality_rules(rules) == [rules[0], rules[2]]
    assert _progressive_reality_rules([]) == []


def test_time_limit_alteration_updates_romance_days() -> None:
    run = SimpleNamespace(preset="romance", max_turns=14)
    state = {"sim": {"total_days": 7}}
    changed = _apply_time_limit_alteration(
        run,
        state,
        SimpleNamespace(updated_total_days=10),
        input_kind="reality_alter",
        turn_number=5,
        epilogue=False,
    )
    assert changed
    assert run.max_turns == 20
    assert state["sim"]["total_days"] == 10


def test_time_limit_alteration_clamps_romance_days() -> None:
    run = SimpleNamespace(preset="romance", max_turns=14)
    state = {"sim": {"total_days": 7}}
    # 現在9手目=5日目より過去へは縮められない
    _apply_time_limit_alteration(
        run,
        state,
        SimpleNamespace(updated_total_days=1),
        input_kind="reality_alter",
        turn_number=9,
        epilogue=False,
    )
    assert run.max_turns == 10
    assert state["sim"]["total_days"] == 5
    _apply_time_limit_alteration(
        run,
        state,
        SimpleNamespace(updated_total_days=99),
        input_kind="reality_alter",
        turn_number=9,
        epilogue=False,
    )
    assert state["sim"]["total_days"] == ROMANCE_ALTER_DAYS_MAX
    assert run.max_turns == ROMANCE_ALTER_DAYS_MAX * 2


def test_time_limit_alteration_non_romance_and_guards() -> None:
    run = SimpleNamespace(preset="escape", max_turns=15)
    state: dict = {}
    # reality_alter 以外とエピローグでは無視される
    assert not _apply_time_limit_alteration(
        run,
        state,
        SimpleNamespace(updated_max_turns=25),
        input_kind="free_text",
        turn_number=3,
        epilogue=False,
    )
    assert not _apply_time_limit_alteration(
        run,
        state,
        SimpleNamespace(updated_max_turns=25),
        input_kind="reality_alter",
        turn_number=3,
        epilogue=True,
    )
    assert run.max_turns == 15
    assert _apply_time_limit_alteration(
        run,
        state,
        SimpleNamespace(updated_max_turns=25),
        input_kind="reality_alter",
        turn_number=3,
        epilogue=False,
    )
    assert run.max_turns == 25
    _apply_time_limit_alteration(
        run,
        state,
        SimpleNamespace(updated_max_turns=999),
        input_kind="reality_alter",
        turn_number=3,
        epilogue=False,
    )
    assert run.max_turns == ADVENTURE_ALTER_TURNS_MAX
    # 現在の手番より過去へは縮められない
    _apply_time_limit_alteration(
        run,
        state,
        SimpleNamespace(updated_max_turns=1),
        input_kind="reality_alter",
        turn_number=7,
        epilogue=False,
    )
    assert run.max_turns == 7


def _romance_settings_run(state: dict, *, preset: str = "romance") -> SimpleNamespace:
    return SimpleNamespace(
        id="run-1",
        source_session_id=None,
        source_history_id=None,
        preset=preset,
        title="テスト",
        objective="仲良くなる",
        constraints_json="[]",
        status="active",
        turn_count=0,
        max_turns=14,
        ending_title=None,
        ending_summary=None,
        language="ja",
        current_image_path="current.png",
        initial_image_path="initial.png",
        snapshot_json="{}",
        created_at=None,
        updated_at=None,
        state_json=json.dumps(state, ensure_ascii=False),
        turns=[],
    )


@pytest.mark.asyncio
async def test_update_run_settings_companion_mode_round_trip(monkeypatch) -> None:
    service = AdventureService()
    state = json.loads(make_romance_run().state_json)
    state.update({"choices": [], "opening_narrative": "開始"})
    run = _romance_settings_run(state)
    persisted = SimpleNamespace(id="run-1", state_json=run.state_json, updated_at=None)

    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, "run-1"): persisted}),
    )

    result = await service.update_run_settings(
        "run-1",
        use_precise_reference=False,
        enable_composite_scene=False,
        companion_mode=True,
    )

    assert result["companion_mode"] is True
    assert json.loads(persisted.state_json)["companion_mode"] is True

    # None は据え置き
    run.state_json = persisted.state_json
    result = await service.update_run_settings(
        "run-1", use_precise_reference=False, enable_composite_scene=False
    )
    assert result["companion_mode"] is True


@pytest.mark.asyncio
async def test_update_run_settings_ignores_companion_for_non_romance(
    monkeypatch,
) -> None:
    service = AdventureService()
    state = {
        "choices": [],
        "clues": [],
        "milestones": [],
        "completed_milestones": [],
        "opening_narrative": "開始",
        "visual_state": {"location": "room", "appearance": "1girl"},
    }
    run = _romance_settings_run(state, preset="escape")
    persisted = SimpleNamespace(id="run-1", state_json=run.state_json, updated_at=None)

    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, "run-1"): persisted}),
    )

    result = await service.update_run_settings(
        "run-1",
        use_precise_reference=False,
        enable_composite_scene=False,
        companion_mode=True,
    )
    assert result["companion_mode"] is False
    assert "companion_mode" not in json.loads(persisted.state_json)


def test_rewind_keep_keys_and_lean_state_cover_companion_mode() -> None:
    assert "companion_mode" in AdventureService._REWIND_KEEP_KEYS
    lean = _lean_state_for_llm({"companion_mode": True, "clues": []})
    assert lean == {"clues": []}


@pytest.mark.asyncio
async def test_ensure_romance_background_uses_location_only_key_without_slot(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    state: dict = {"background_cache": {}}
    run = SimpleNamespace(
        id="run-1",
        state_json=json.dumps(state),
        background_image_path=None,
    )
    generated = run_dir / "background-abc12345.png"

    async def fake_generate(
        run_id, *, scene_tags, nsfw_mode, filename="background.png"
    ):
        generated.write_bytes(b"bg")
        return generated

    generate_mock = AsyncMock(side_effect=fake_generate)
    monkeypatch.setattr(service, "_generate_background_image_unlocked", generate_mock)
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))

    first = await service._ensure_romance_background_unlocked(
        "run-1", scene_tags="campus", location="Campus", slot=None, nsfw_mode=False
    )
    assert first is not None
    path, cache = first
    assert path == generated
    assert list(cache) == ["campus"]
    assert generate_mock.await_count == 1

    # 同じ場所なら昼夜が変わっても(タグが変わっても)描き直さない
    run.state_json = json.dumps({"background_cache": cache})
    run.background_image_path = str(generated)
    second = await service._ensure_romance_background_unlocked(
        "run-1",
        scene_tags="campus, night",
        location=" campus ",
        slot=None,
        nsfw_mode=False,
    )
    assert second is not None and second[0] == generated
    assert generate_mock.await_count == 1

    # 通常モードは従来どおり時間帯付きのキー
    third = await service._ensure_romance_background_unlocked(
        "run-1", scene_tags="campus", location="campus", slot="night", nsfw_mode=False
    )
    assert third is not None and "campus|night" in third[1]
    assert generate_mock.await_count == 2


def test_build_turn_contexts_adds_recent_talk_and_script_names() -> None:
    service = AdventureService()
    run = make_romance_run(turn_count=2)
    run.turns = []
    run.objective = "仲良くなる"
    run.language = "ja"
    state = json.loads(run.state_json)
    state["companion_mode"] = True
    state["sim"]["player_name"] = "ケン"
    # キャラチャット(adventure 種)で交わした発言は呼び出し側が読んで渡す
    recent_talk = [
        {"role": "user", "text": "古い話", "after_turn": 1},
        {"role": "user", "text": "やあ", "after_turn": 2},
        {"role": "partner", "text": "やっほー", "after_turn": 2},
    ]

    contexts = service._build_turn_contexts(
        run,
        state,
        user_input="散歩に誘う",
        input_kind="free_text",
        gift_id=None,
        epilogue=False,
        recent_talk=recent_talk,
    )

    assert contexts.script_names == ("美咲", "ケン")
    assert contexts.turn_context["recent_talk"] == recent_talk
    assert "companion_mode" not in contexts.turn_context["state"]

    state["companion_mode"] = False
    contexts = service._build_turn_contexts(
        run,
        state,
        user_input="散歩に誘う",
        input_kind="free_text",
        gift_id=None,
        epilogue=False,
    )
    assert contexts.script_names is None
    assert "recent_talk" not in contexts.turn_context


def test_narrative_prompts_include_script_format_only_with_names() -> None:
    service = AdventureService()
    plain = service._narrative_system_prompt("ja", romance=True)
    scripted = service._narrative_system_prompt(
        "ja", romance=True, script_names=("美咲", "主人公")
    )
    assert "SCRIPT FORMAT" not in plain
    assert "recent_talk" in plain
    # 台本形式は最後に置き、最も新しい指示として効かせる
    assert scripted.rstrip().endswith("separate lines with \\n.")
    assert "SCRIPT FORMAT" in scripted and "美咲「...」" in scripted
    director = service._director_system_prompt(
        "ja", romance=True, script_names=("美咲", "主人公")
    )
    assert "SCRIPT FORMAT" in director
    resolution = service._resolution_system_prompt("ja", romance=True)
    assert "never change affection_delta" in resolution


@pytest.mark.asyncio
async def test_generate_partner_portrait_uses_state_tags_and_patches_turn(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run = make_romance_run(turn_count=2)
    run.id = "run-1"
    state = json.loads(run.state_json)
    state["visual_state"]["main_characters"] = [
        {"name": "美咲", "description": "笑顔", "clothing": "制服"}
    ]
    state["last_image_prompt"] = {
        "scene_tags": "campus",
        "player_tags": "1boy",
        "npc_tags": ["1girl, brown hair, school uniform, smile"],
    }
    run.state_json = json.dumps(state, ensure_ascii=False)
    run.turns = [SimpleNamespace(id="turn-2", turn_number=2)]
    persisted_turn = SimpleNamespace(
        id="turn-2", state_delta_json=json.dumps({"sim": {}})
    )
    partner_path = tmp_path / "run-1" / "partner-2-abcd1234.png"

    generate = AsyncMock(return_value=partner_path)
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(service, "_generate_partner_portrait_unlocked", generate)
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureTurn, "turn-2"): persisted_turn}),
    )

    result = await service.generate_partner_portrait("run-1")

    assert generate.await_args.kwargs == {
        "partner_tags": "1girl, brown hair, school uniform, smile",
        "turn_number": 2,
    }
    assert result["turn_id"] == "turn-2"
    assert result["image_url"].endswith("partner-2-abcd1234.png")
    assert json.loads(persisted_turn.state_delta_json)["partner_portrait_path"] == str(
        partner_path
    )
    # 据え置き手番の ↻ は記録を「描いた」に戻し、FE の案内を消す
    assert json.loads(persisted_turn.state_delta_json)["partner_portrait_status"] == (
        "generated"
    )

    # 相手が場面に居ないターンは sim の外見で補う
    state["visual_state"]["main_characters"] = []
    state["sim"]["partner_appearance"] = "1girl, brown hair"
    run.state_json = json.dumps(state, ensure_ascii=False)
    await service.generate_partner_portrait("run-1")
    assert generate.await_args.kwargs["partner_tags"] == "1girl, brown hair"


def test_companion_mode_prompts_replace_half_day_pacing_and_hide_slots() -> None:
    service = AdventureService()
    names = ("美咲", "主人公")
    narrative = service._narrative_system_prompt("ja", romance=True, script_names=names)
    assert "COMPANION MODE" in narrative
    assert "one half-day slot" not in narrative
    assert "SCRIPT FORMAT" in narrative
    plain = service._narrative_system_prompt("ja", romance=True)
    assert "COMPANION MODE" not in plain and "one half-day slot" in plain
    director = service._director_system_prompt("ja", romance=True, script_names=names)
    assert "COMPANION MODE" in director and "one half-day slot" not in director
    resolution = service._resolution_system_prompt("ja", romance=True, companion=True)
    assert "COMPANION MODE" in resolution
    assert "romance_resolution.next_day" not in resolution
    assert "affection_delta" in resolution
    plain_resolution = service._resolution_system_prompt("ja", romance=True)
    assert "romance_resolution.next_day" in plain_resolution

    # 対面会話モードでは判定結果から昼夜のキーを隠し、判定側の値は残す
    run = make_romance_run(turn_count=2)
    run.turns = []
    run.objective = "仲良くなる"
    run.language = "ja"
    state = json.loads(run.state_json)
    state["companion_mode"] = True
    contexts = service._build_turn_contexts(
        run,
        state,
        user_input="こんにちは",
        input_kind="free_text",
        gift_id=None,
        epilogue=False,
    )
    assert contexts.turn_context["companion_mode"] is True
    prompt_resolution = contexts.turn_context["romance_resolution"]
    assert not {"day", "slot", "next_day", "next_slot"} & set(prompt_resolution)
    assert "kind" in prompt_resolution
    assert contexts.romance_resolution is not None
    assert "slot" in contexts.romance_resolution


def test_setup_prompts_use_turns_in_companion_mode() -> None:
    from gateway.services.adventure_romance import romance_setup_system_prompt

    service = AdventureService()
    days_prompt = service._setup_system_prompt("ja", 20, "romance")
    assert "10-day romance simulation" in days_prompt
    assert "within 10 days" in days_prompt
    turns_prompt = service._setup_system_prompt("ja", 20, "romance", companion=True)
    assert "20 turns" in turns_prompt and "face-to-face" in turns_prompt
    assert "within 20 turns" in turns_prompt and "-day" not in turns_prompt
    setup_prompt = romance_setup_system_prompt("ja", 10, companion=True, turns=20)
    assert (
        "20 turns" in setup_prompt and "within 20 turns of conversation" in setup_prompt
    )
    assert "10-day" not in setup_prompt
    assert "7-day romance simulation" in romance_setup_system_prompt("ja", 7)


# ---------------------------------------------------------------------------
# 対面会話モードの 3D アバター(VRM): 表情・身振り・アバター割り当て
# ---------------------------------------------------------------------------


def _three_choices() -> list[dict]:
    return [
        {"id": "c1", "label": "話しかける"},
        {"id": "c2", "label": "手を振る"},
        {"id": "c3", "label": "黙って見る"},
    ]


def test_resolution_outputs_normalize_partner_expression_and_gesture() -> None:
    from gateway.services.adventure_service import (
        AdventureDirectorOutput,
        AdventureRomanceResolutionOutput,
    )

    resolution = AdventureRomanceResolutionOutput.model_validate(
        {
            "choices": _three_choices(),
            "partner_expression": " HAPPY ",
            "partner_gesture": "wave",
        }
    )
    assert resolution.partner_expression == "happy"
    assert resolution.partner_gesture is None
    # 欠落は None(FE が neutral / idle に倒す)
    plain = AdventureRomanceResolutionOutput.model_validate(
        {"choices": _three_choices()}
    )
    assert plain.partner_expression is None and plain.partner_gesture is None
    director = AdventureDirectorOutput.model_validate(
        {
            "narrative": "美咲が笑った。",
            "choices": _three_choices(),
            "visual_state": {
                "location": "教室",
                "appearance": "黒髪の少女",
                "clothing": "制服",
                "surroundings": "放課後の教室",
                "main_characters": [],
            },
            "partner_expression": 42,
            "partner_gesture": "Shake-Head",
        }
    )
    assert director.partner_expression is None
    assert director.partner_gesture == "shake_head"


def test_resolution_prompt_mentions_avatar_vocabulary_only_in_companion_mode() -> None:
    service = AdventureService()
    companion = service._resolution_system_prompt("ja", romance=True, companion=True)
    plain = service._resolution_system_prompt("ja", romance=True, companion=False)
    escape = service._resolution_system_prompt("ja", romance=False, companion=True)
    assert (
        '"partner_expression":"neutral|happy|sad|angry|surprised|relaxed"' in companion
    )
    assert '"partner_gesture":"idle|nod|' in companion
    assert "bounce (" in companion and "look_away (" in companion
    assert "partner_expression" not in plain
    assert "partner_expression" not in escape


def test_resolution_prompt_includes_partner_outfit_only_with_wardrobe() -> None:
    service = AdventureService()
    with_outfits = service._resolution_system_prompt(
        "ja", romance=True, companion=True, outfit_keys=("1", "2", "3")
    )
    assert '"partner_outfit":"1|2|3"' in with_outfits
    assert "partner_outfit is the key" in with_outfits
    assert "exactly one of: 1, 2, 3" in with_outfits
    # 衣装差分が無い(1 件以下)対面会話モードでは載せない
    plain = service._resolution_system_prompt("ja", romance=True, companion=True)
    assert "partner_outfit" not in plain
    # 対面会話モード外では候補を渡しても載せない
    off = service._resolution_system_prompt(
        "ja", romance=True, companion=False, outfit_keys=("1", "2")
    )
    assert "partner_outfit" not in off


def test_narrative_prompt_mentions_wardrobe_only_in_companion_mode() -> None:
    service = AdventureService()
    names = ("美咲", "ケン")
    with_wardrobe = service._narrative_system_prompt(
        "ja", romance=True, script_names=names, wardrobe=True
    )
    assert "partner_wardrobe" in with_wardrobe
    # 台本形式の指示は最後に残す(最も新しい指示として効かせる)
    assert with_wardrobe.rfind("SCRIPT FORMAT") > with_wardrobe.rfind(
        "partner_wardrobe"
    )
    assert "partner_wardrobe" not in service._narrative_system_prompt(
        "ja", romance=True, script_names=names
    )
    # 対面会話モード(script_names)でなければ wardrobe は無視する
    assert "partner_wardrobe" not in service._narrative_system_prompt(
        "ja", romance=True, wardrobe=True
    )


def test_resolution_output_coerces_partner_outfit_key() -> None:
    numeric = AdventureRomanceResolutionOutput.model_validate(
        {"choices": _three_choices(), "partner_outfit": 2}
    )
    assert numeric.partner_outfit == "2"
    padded = AdventureResolutionOutput.model_validate(
        {"choices": _three_choices(), "partner_outfit": "  1 "}
    )
    assert padded.partner_outfit == "1"
    # 欠落・空・真偽値は None(据え置き)
    for value in (None, "", "   ", True):
        output = AdventureResolutionOutput.model_validate(
            {"choices": _three_choices(), "partner_outfit": value}
        )
        assert output.partner_outfit is None


_OUTFIT_OPTIONS = [
    {"key": "1", "id": "av-swim", "label": "水着 髪束ねたVer", "current": True},
    {"key": "2", "id": "av-dress", "label": "ドレス", "current": False},
]


def test_resolve_outfit_choice_maps_key_id_or_label() -> None:
    assert _resolve_outfit_choice("2", _OUTFIT_OPTIONS) == "av-dress"
    assert _resolve_outfit_choice(" 1 ", _OUTFIT_OPTIONS) == "av-swim"
    # LLM がラベルや ID をそのまま返しても受ける
    assert _resolve_outfit_choice("ドレス", _OUTFIT_OPTIONS) == "av-dress"
    assert _resolve_outfit_choice("av-dress", _OUTFIT_OPTIONS) == "av-dress"
    # 候補外・欠落・候補無しは None(据え置き)
    assert _resolve_outfit_choice("9", _OUTFIT_OPTIONS) is None
    assert _resolve_outfit_choice(None, _OUTFIT_OPTIONS) is None
    assert _resolve_outfit_choice("1", []) is None


def test_wardrobe_context_exposes_keys_and_labels_only() -> None:
    assert _wardrobe_context(_OUTFIT_OPTIONS) == {
        "current": {"key": "1", "label": "水着 髪束ねたVer"},
        "options": [
            {"key": "1", "label": "水着 髪束ねたVer"},
            {"key": "2", "label": "ドレス"},
        ],
    }
    # 現在の装いが候補に無い(直前に付け替えられた)場合も落ちない
    context = _wardrobe_context(
        [{**item, "current": False} for item in _OUTFIT_OPTIONS]
    )
    assert context["current"] is None and len(context["options"]) == 2


def test_build_turn_contexts_adds_partner_wardrobe_in_companion_mode() -> None:
    service = AdventureService()
    run = make_romance_run(turn_count=1)
    run.turns = []
    run.objective = "仲良くなる"
    run.language = "ja"
    state = json.loads(run.state_json)
    state["companion_mode"] = True
    state["companion_avatar_id"] = "av-swim"

    contexts = service._build_turn_contexts(
        run,
        json.loads(json.dumps(state)),
        user_input="着替えてきて",
        input_kind="free_text",
        gift_id=None,
        epilogue=False,
        outfit_options=_OUTFIT_OPTIONS,
    )
    assert contexts.turn_context["partner_wardrobe"] == _wardrobe_context(
        _OUTFIT_OPTIONS
    )
    assert contexts.outfit_options == _OUTFIT_OPTIONS
    # ID は LLM に見せない
    assert "av-swim" not in json.dumps(contexts.turn_context, ensure_ascii=False)

    # 対面会話モード OFF では候補を渡しても載せない
    state["companion_mode"] = False
    plain = service._build_turn_contexts(
        run,
        json.loads(json.dumps(state)),
        user_input="着替えてきて",
        input_kind="free_text",
        gift_id=None,
        epilogue=False,
        outfit_options=_OUTFIT_OPTIONS,
    )
    assert "partner_wardrobe" not in plain.turn_context
    assert plain.outfit_options == []


@pytest.mark.asyncio
async def test_companion_outfit_options_lists_variants_only_with_two_or_more(
    monkeypatch,
) -> None:
    service = AdventureService()
    state = json.loads(make_romance_run().state_json)
    state.update({"companion_mode": True, "companion_avatar_id": "av-swim"})
    run = _romance_settings_run(state)

    variants = [
        SimpleNamespace(id="av-dress", name="サクラ", variant_label="ドレス"),
        SimpleNamespace(id="av-swim", name="サクラ", variant_label=None),
    ]
    listing = AsyncMock(return_value=variants)
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory(),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.list_avatar_variants", listing
    )

    options = await service._companion_outfit_options(run, state)
    assert options == [
        {"key": "1", "id": "av-dress", "label": "ドレス", "current": False},
        # 差分ラベルが無いモデルはモデル名で見せる
        {"key": "2", "id": "av-swim", "label": "サクラ", "current": True},
    ]
    assert listing.await_args.args[1] == "av-swim"

    # 差分が 1 件だけなら着替え候補は無い
    listing.return_value = variants[1:]
    assert await service._companion_outfit_options(run, state) == []

    # 対面会話モード OFF・モデル未設定・他プリセットでは DB を引かない
    listing.reset_mock()
    listing.return_value = variants
    assert (
        await service._companion_outfit_options(run, {**state, "companion_mode": False})
        == []
    )
    assert (
        await service._companion_outfit_options(
            run, {**state, "companion_avatar_id": ""}
        )
        == []
    )
    escape = _romance_settings_run(state, preset="escape")
    assert await service._companion_outfit_options(escape, state) == []
    assert listing.await_count == 0

    # 取得失敗は空(その手番は着替えないだけで、手番は止めない)
    listing.side_effect = RuntimeError("db down")
    assert await service._companion_outfit_options(run, state) == []


def test_serialize_turn_emits_companion_avatar_of_that_turn() -> None:
    service = AdventureService()
    state = json.loads(make_romance_run().state_json)
    state["companion_avatar_id"] = "av-dress"

    def _turn(state_delta: dict) -> SimpleNamespace:
        return SimpleNamespace(
            id="t1",
            run_id="run-1",
            turn_number=1,
            client_turn_id=None,
            user_input="着替えてきて",
            input_kind="free_text",
            narrative="美咲「どう？」",
            choices_json="[]",
            image_path=None,
            portrait_image_path=None,
            image_status=None,
            portrait_status=None,
            created_at=None,
            state_delta_json=json.dumps(state_delta, ensure_ascii=False),
        )

    result = service._serialize_turn(_turn(state))
    assert result["companion_avatar_id"] == "av-dress"
    assert result["companion_avatar_url"] == "/avatars/av-dress/file"
    # モデル未設定の手番・旧ターンは None
    state.pop("companion_avatar_id")
    legacy = service._serialize_turn(_turn(state))
    assert legacy["companion_avatar_id"] is None
    assert legacy["companion_avatar_url"] is None


def test_rewind_keep_keys_and_lean_state_cover_companion_avatar() -> None:
    from gateway.services.adventure_service import _lean_state_for_llm

    assert "companion_avatar_id" in AdventureService._REWIND_KEEP_KEYS
    lean = _lean_state_for_llm(
        {
            "companion_avatar_id": "av1",
            "partner_expression": "happy",
            "partner_gesture": "nod",
            "clues": [],
        }
    )
    assert set(lean) == {"clues"}


def test_serialize_turn_emits_partner_expression_and_gesture() -> None:
    service = AdventureService()
    state = json.loads(make_romance_run().state_json)
    state["partner_expression"] = "HAPPY"
    state["partner_gesture"] = "nod"

    def _turn(state_delta: dict) -> SimpleNamespace:
        return SimpleNamespace(
            id="t1",
            run_id="run-1",
            turn_number=1,
            client_turn_id=None,
            user_input="やあ",
            input_kind="talk",
            narrative="美咲「やっほー」",
            choices_json="[]",
            image_path=None,
            portrait_image_path=None,
            image_status=None,
            portrait_status=None,
            created_at=None,
            state_delta_json=json.dumps(state_delta, ensure_ascii=False),
        )

    result = service._serialize_turn(_turn(state))
    assert result["partner_expression"] == "happy"
    assert result["partner_gesture"] == "nod"
    # 旧ターン(キー欠落)は None
    state.pop("partner_expression")
    state.pop("partner_gesture")
    legacy = service._serialize_turn(_turn(state))
    assert legacy["partner_expression"] is None and legacy["partner_gesture"] is None


@pytest.mark.asyncio
async def test_update_run_settings_companion_avatar_round_trip(monkeypatch) -> None:
    service = AdventureService()
    state = json.loads(make_romance_run().state_json)
    state.update({"choices": [], "opening_narrative": "開始"})
    run = _romance_settings_run(state)
    persisted = SimpleNamespace(id="run-1", state_json=run.state_json, updated_at=None)

    exists = AsyncMock(return_value=True)
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, "run-1"): persisted}),
    )
    monkeypatch.setattr("gateway.services.adventure_service.avatar_exists", exists)

    result = await service.update_run_settings(
        "run-1",
        use_precise_reference=False,
        enable_composite_scene=False,
        companion_avatar_id="av1",
    )
    assert result["companion_avatar_id"] == "av1"
    assert result["companion_avatar_url"] == "/avatars/av1/file"
    assert json.loads(persisted.state_json)["companion_avatar_id"] == "av1"
    assert exists.await_args.args[1] == "av1"

    # None は据え置き
    run.state_json = persisted.state_json
    result = await service.update_run_settings(
        "run-1", use_precise_reference=False, enable_composite_scene=False
    )
    assert result["companion_avatar_id"] == "av1"

    # 未登録 ID は拒否し、既存値を壊さない
    exists.return_value = False
    with pytest.raises(AdventureError) as error:
        await service.update_run_settings(
            "run-1",
            use_precise_reference=False,
            enable_composite_scene=False,
            companion_avatar_id="missing",
        )
    assert error.value.code == "avatar_not_found"
    assert json.loads(persisted.state_json)["companion_avatar_id"] == "av1"

    # "none" で解除
    run.state_json = persisted.state_json
    result = await service.update_run_settings(
        "run-1",
        use_precise_reference=False,
        enable_composite_scene=False,
        companion_avatar_id="none",
    )
    assert result["companion_avatar_id"] is None
    assert result["companion_avatar_url"] is None
    assert "companion_avatar_id" not in json.loads(persisted.state_json)


@pytest.mark.asyncio
async def test_get_run_detaches_missing_companion_avatar(monkeypatch) -> None:
    service = AdventureService()
    state = json.loads(make_romance_run().state_json)
    state.update(
        {
            "choices": [],
            "opening_narrative": "開始",
            "companion_mode": True,
            "companion_avatar_id": "gone",
        }
    )
    run = _romance_settings_run(state)
    persisted = SimpleNamespace(id="run-1", state_json=run.state_json, updated_at=None)
    exists = AsyncMock(return_value=True)
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        _fake_database(persisted),
    )
    monkeypatch.setattr("gateway.services.adventure_service.avatar_exists", exists)

    # 登録が残っていれば据え置き
    result = await service.get_run("run-1")
    assert result["companion_avatar_id"] == "gone"
    assert result["companion_avatar_url"] == "/avatars/gone/file"
    assert json.loads(persisted.state_json)["companion_avatar_id"] == "gone"

    # 登録が消えていれば state から外し、URL も返さない(404 配信を防ぐ)
    exists.return_value = False
    result = await service.get_run("run-1")
    assert result["companion_avatar_id"] is None
    assert result["companion_avatar_url"] is None
    assert result["companion_mode"] is True
    assert "companion_avatar_id" not in json.loads(persisted.state_json)
    assert "companion_avatar_id" not in json.loads(run.state_json)


@pytest.mark.asyncio
async def test_detach_companion_avatar_clears_only_matching_runs(monkeypatch) -> None:
    service = AdventureService()
    run_a = SimpleNamespace(
        id="run-a",
        state_json=json.dumps({"companion_avatar_id": "av1", "sim": {}}),
        updated_at=None,
    )
    run_b = SimpleNamespace(
        id="run-b",
        state_json=json.dumps({"companion_avatar_id": "av1-other"}),
        updated_at=None,
    )
    rows = {"run-a": run_a, "run-b": run_b}
    commits: list[str] = []

    class FakeResult:
        def scalars(self):
            return self

        def all(self):
            # state_json の部分一致候補。実際の一致は state を読んで判定する
            return ["run-a", "run-b", "run-missing"]

    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory(
            {(AdventureRun, run_id): row for run_id, row in rows.items()},
            commits=commits,
            execute_result=FakeResult(),
        ),
    )
    assert await service.detach_companion_avatar("av1") == 1
    assert "companion_avatar_id" not in json.loads(run_a.state_json)
    assert json.loads(run_b.state_json)["companion_avatar_id"] == "av1-other"
    assert commits == ["commit"]
    assert await service.detach_companion_avatar("  ") == 0


def _fake_database(persisted: SimpleNamespace):
    return fake_database_factory({(AdventureRun, "run-1"): persisted})


def test_speech_rule_names_the_player_inside_dialogue() -> None:
    """二人称の語りがセリフへ漏れて「あなたさん」と呼ばれないよう、名前で呼ばせる。"""
    from gateway.services.adventure_service import (
        _speech_rule_from_state,
        _speech_style_instruction,
    )

    rule = _speech_style_instruction("polite", "", player_name="ユウヤ")
    assert "「ユウヤ」" in rule
    assert "never 「あなたさん」" in rule
    # 名前が無い(romance 以外)なら呼び名の指示は付けない
    assert "あなたさん" not in _speech_style_instruction("polite", "")

    rule = _speech_rule_from_state(
        {
            "player_speech_style": "casual",
            "sim": {"partner_name": "ミク", "player_name": "ユウヤ"},
        }
    )
    assert "「ユウヤ」" in rule


def _setup_run(**overrides: object) -> SimpleNamespace:
    """_run_setup_inputs に渡す run の最小構成。"""
    values: dict[str, object] = {
        "id": "run-1",
        "title": "恋愛シミュレーション",
        "preset": "romance",
        "objective": "7日以内に想いを通わせる",
        "constraints_json": json.dumps(["門限は22時", " ", "嘘はつかない"]),
        "max_turns": 14,
        "source_session_id": "session-1",
        "source_history_id": "history-1",
        "source_prompt_expander_entry_id": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_run_setup_inputs_returns_romance_form_values() -> None:
    state = {
        "setting": "海辺の町",
        "narration_voice": "first_person",
        "narration_pronoun": "俺",
        "player_speech_style": "custom",
        "player_speech_custom": "ぶっきらぼう",
        "sim": {
            "player_character_id": "session:player-session",
            "player_history_id": "player-history",
            "player_name": "ユウ",
            "partner_speech_style": "敬語",
            "total_days": 5,
        },
    }
    opening_state = {"sim": {"total_days": 7}}

    setup = _run_setup_inputs(_setup_run(), state, {}, opening_state)

    assert setup["preset"] == "romance"
    assert setup["setting"] == "海辺の町"
    assert setup["objective"] == "7日以内に想いを通わせる"
    assert setup["constraints"] == ["門限は22時", "嘘はつかない"]
    # 現実改変で日数が変わっても、開幕時点の日数を返す
    assert setup["total_days"] == 7
    assert setup["companion_mode"] is False
    assert setup["source_session_id"] == "session-1"
    assert setup["source_history_id"] == "history-1"
    assert setup["source_prompt_expander_entry_id"] is None
    assert setup["source_character_preset_id"] is None
    assert setup["narration_voice"] == "first_person"
    assert setup["narration_pronoun"] == "俺"
    assert setup["player_speech_style"] == "custom"
    assert setup["player_speech_custom"] == "ぶっきらぼう"
    assert setup["partner_speech_style"] == "敬語"
    # 主人公の時点 ID は公開の sim ビューに出ないため、ここで返す
    assert setup["romance_player_session_id"] == "player-session"
    assert setup["romance_player_history_id"] == "player-history"
    assert setup["romance_player_character_id"] is None
    assert setup["romance_player_name"] == "ユウ"


def test_run_setup_inputs_falls_back_to_current_days_without_opening_state() -> None:
    state = {"sim": {"player_character_id": "char2", "total_days": 5}}

    setup = _run_setup_inputs(_setup_run(), state, {}, None)

    assert setup["total_days"] == 5
    assert setup["romance_player_character_id"] == "char2"


def test_run_setup_inputs_prefers_character_preset_source_from_snapshot() -> None:
    # キャラクター由来の開始素材は列に無く snapshot にだけ残る。
    # セッションの ID は混ぜず、キャラクターだけを返す
    snapshot = {
        "source_character_preset_id": "preset-1",
        "source_session_id": "session-x",
    }

    setup = _run_setup_inputs(
        _setup_run(source_session_id=None, source_history_id=None),
        {"sim": {}},
        snapshot,
    )

    assert setup["source_character_preset_id"] == "preset-1"
    assert setup["source_session_id"] is None
    assert setup["source_history_id"] is None
    assert setup["source_prompt_expander_entry_id"] is None


def test_run_setup_inputs_returns_deleted_session_ids_from_snapshot() -> None:
    # セッション削除で列が NULL になっても、写す側で案内できるよう元の ID を返す
    snapshot = {
        "source_session_id": "gone-session",
        "source_history_id": "gone-history",
    }

    setup = _run_setup_inputs(
        _setup_run(source_session_id=None, source_history_id=None),
        {"sim": {}},
        snapshot,
    )

    assert setup["source_session_id"] == "gone-session"
    assert setup["source_history_id"] == "gone-history"


def test_run_setup_inputs_omits_romance_fields_for_other_presets() -> None:
    state = {
        "setting": "研究所",
        "scenario_template_id": None,
        # 恋愛以外の run に sim が残っていても主人公欄へは写さない
        "sim": {"player_character_id": "char2", "player_name": "ユウ"},
    }

    setup = _run_setup_inputs(
        _setup_run(
            preset="escape",
            max_turns=12,
            source_session_id=None,
            source_history_id=None,
            source_prompt_expander_entry_id="pe-1",
        ),
        state,
        {},
    )

    assert setup["preset"] == "escape"
    assert setup["max_turns"] == 12
    assert setup["total_days"] is None
    assert setup["source_prompt_expander_entry_id"] == "pe-1"
    assert setup["romance_player_character_id"] is None
    assert setup["romance_player_name"] == ""
    assert setup["partner_speech_style"] == ""


@pytest.mark.asyncio
async def test_get_run_setup_reads_opening_state(monkeypatch) -> None:
    service = AdventureService()
    run = _setup_run(
        state_json=json.dumps(
            {"sim": {"player_character_id": "char2", "total_days": 4}}
        ),
        snapshot_json=json.dumps({}),
        opening_state_json=json.dumps({"state": {"sim": {"total_days": 7}}}),
    )
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))

    setup = await service.get_run_setup("run-1")

    assert setup["total_days"] == 7
    assert setup["romance_player_character_id"] == "char2"


def test_romance_replay_player_name_restores_stored_name() -> None:
    """リプレイで主人公の選択を引き継ぐときは、呼び名も元 run から復元する。"""
    from gateway.services.adventure_service import _romance_replay_player_name

    assert _romance_replay_player_name({"sim": {"player_name": " ユウヤ "}}) == "ユウヤ"
    assert _romance_replay_player_name({"sim": {}}) == ""
    assert _romance_replay_player_name({}) == ""


# ---------------------------------------------------------------------------
# 対面会話モードの手番: 攻略対象の立ち絵を描いたか / 据え置いた理由の記録
# ---------------------------------------------------------------------------


def test_normalize_partner_portrait_status_rejects_unknown_values() -> None:
    from gateway.consts.adventure_partner_portrait import (
        PARTNER_PORTRAIT_STATUSES,
        normalize_partner_portrait_status,
    )

    for status in PARTNER_PORTRAIT_STATUSES:
        assert normalize_partner_portrait_status(status) == status
    assert normalize_partner_portrait_status(" generated ") == "generated"
    assert normalize_partner_portrait_status(None) is None
    assert normalize_partner_portrait_status("") is None
    assert normalize_partner_portrait_status("bogus") is None


_COMPANION_LAST_PROMPT = {
    "scene_tags": "campus, bench",
    "player_tags": "1boy",
    "npc_tags": ["1girl, smile"],
}


def _companion_stream_run(
    *, stale_status: str | None = "generated"
) -> tuple[SimpleNamespace, SimpleNamespace]:
    """stream_turn を駆動できる最小の対面会話 run。

    前手番の記録 stale_status を仕込み、当該手番で必ず上書きされることを
    確かめられるようにする(state_delta は全 state なので、書かないと残る)。
    """
    run = make_romance_run(turn_count=3)
    run.id = "run-1"
    run.status = "active"
    run.language = "ja"
    run.text_model = "glm-4-6"
    run.nsfw_mode = False
    run.turns = []
    run.opening_state_json = "{}"
    run.current_image_path = None
    run.portrait_image_path = None
    run.initial_image_path = None
    # 現在地が変わらない限り背景工程は no-op になる
    run.background_image_path = "/tmp/background.png"
    run.ending_title = None
    run.ending_summary = None
    state = json.loads(run.state_json)
    state["companion_mode"] = True
    state["visual_state"] = {
        "location": "campus",
        "appearance": "開始時の姿",
        "clothing": "制服",
        "surroundings": "",
        "main_characters": [
            {"name": "美咲", "description": "笑顔", "clothing": "制服", "action": ""}
        ],
    }
    state["last_image_prompt"] = dict(_COMPANION_LAST_PROMPT)
    if stale_status is not None:
        state["partner_portrait_status"] = stale_status
    run.state_json = json.dumps(state, ensure_ascii=False)
    persisted = SimpleNamespace(
        id="run-1",
        state_json=run.state_json,
        turn_count=3,
        status="active",
        max_turns=run.max_turns,
        ending_title=None,
        ending_summary=None,
        updated_at=None,
    )
    return run, persisted


async def test_visual_update_asks_for_the_adult_content_note(monkeypatch):
    from gateway.services import lmstudio_config

    service = AdventureService()
    wanted: list[bool] = []

    async def structured(model, **_kwargs):
        wanted.append(lmstudio_config.lmstudio_adult_note_wanted())
        return _companion_visual()

    monkeypatch.setattr(service, "_generate_structured_output", structured)
    lmstudio_config.set_lmstudio_adult_content(True)

    await service._generate_visual_output(
        narrative="n",
        turn_context={},
        previous_visual={},
        appearance_lock="1boy",
        language="ja",
        text_model="glm-4-6",
    )

    # 囲むのは場面の更新だけ。抜けたあとは足さない
    assert wanted == [True]
    assert lmstudio_config.lmstudio_adult_note_wanted() is False


def _companion_visual(
    *, scene_tags: str = "campus, bench", with_partner: bool = True
) -> AdventureVisualOutput:
    from gateway.services.adventure_models import (
        AdventureVisualCharacter,
    )

    return AdventureVisualOutput(
        scene_tags=scene_tags,
        player_tags="1boy",
        npc_tags=["1girl, smile"] if with_partner else [],
        visual_state=AdventureVisualState(
            location="campus" if with_partner else "park",
            appearance="開始時の姿",
            clothing="制服",
            surroundings="",
            main_characters=[
                AdventureVisualCharacter(
                    name="美咲", description="笑顔", clothing="制服"
                )
            ]
            if with_partner
            else [],
        ),
    )


async def _run_companion_turn(
    service: AdventureService,
    monkeypatch,
    run: SimpleNamespace,
    persisted: SimpleNamespace,
    *,
    visual,
    partner,
    generate_partner_portrait: bool = True,
    parallel: bool = False,
) -> list[dict]:
    from gateway.services.adventure_service import (
        _default_director_choices,
        _TurnContexts,
    )

    def fake_contexts(_run, state, **_kwargs):
        # 文脈の組み立ては本題でないため、stream_turn が読む値だけを返す
        return _TurnContexts(
            turn_context={"player_input": "話す"},
            visual_turn_context={"player_input": "話す"},
            input_kind="choice",
            narration_voice="second_person",
            narration_pronoun="あなた",
            speech_rule="",
            appearance_update_allowed=False,
            template=None,
            template_resolution={},
            romance_sim=state["sim"],
            romance_resolution=None,
            appearance_lock="",
            previous_choice_key=(),
            script_names=("美咲", "主人公"),
        )

    async def fake_stream(system_prompt, user_prompt, **kwargs):
        yield "美咲「やっほー」"

    resolution = AdventureRomanceResolutionOutput.model_validate(
        {"choices": _default_director_choices("ja")},
        context={
            "fallback_choices": _default_director_choices("ja"),
            "language": "ja",
        },
    )
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        service, "_companion_outfit_options", AsyncMock(return_value=[])
    )
    monkeypatch.setattr(service, "_build_turn_contexts", fake_contexts)
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_feeling_stream",
        fake_stream,
    )
    monkeypatch.setattr(
        service, "_generate_resolution_output", AsyncMock(return_value=resolution)
    )
    monkeypatch.setattr(service, "_generate_visual_output", visual)
    monkeypatch.setattr(
        service, "_ensure_romance_background_unlocked", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(service, "_generate_partner_portrait_unlocked", partner)
    monkeypatch.setattr(
        "gateway.services.adventure_service._image_calls_parallelizable",
        lambda: parallel,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        _fake_database(persisted),
    )
    return [
        event
        async for event in service.stream_turn(
            run_id="run-1",
            client_turn_id="c-4",
            user_input="話す",
            input_kind="choice",
            generate_partner_portrait=generate_partner_portrait,
        )
    ]


def _turn_payload(events: list[dict]) -> dict:
    return next(event for event in events if event["event"] == "turn")["data"]


@pytest.mark.asyncio
@pytest.mark.parametrize("parallel", [False, True])
async def test_stream_turn_records_generated_partner_portrait_and_updates_tags(
    monkeypatch, tmp_path, parallel
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run, persisted = _companion_stream_run(stale_status="scene_unchanged")
    partner_path = tmp_path / "run-1" / "partner-4-abcd1234.png"
    partner_path.parent.mkdir(parents=True)
    partner_path.write_bytes(b"png")
    partner = AsyncMock(return_value=partner_path)

    events = await _run_companion_turn(
        service,
        monkeypatch,
        run,
        persisted,
        visual=AsyncMock(return_value=_companion_visual(scene_tags="campus, sunset")),
        partner=partner,
        parallel=parallel,
    )

    assert events[-1]["event"] == "complete"
    assert any(event["event"] == "partner_image" for event in events)
    turn = _turn_payload(events)
    assert turn["partner_portrait_status"] == "generated"
    assert turn["partner_portrait_url"].endswith("partner-4-abcd1234.png")
    saved = json.loads(persisted.state_json)
    assert saved["partner_portrait_status"] == "generated"
    assert saved["partner_portrait_path"] == str(partner_path)
    # 対面会話モードは主人公立ち絵を省くため、攻略対象の立ち絵を描いた手番で
    # タグを更新しないと開幕値のまま凍る
    assert saved["last_image_prompt"]["scene_tags"] == "campus, sunset"
    assert partner.await_count == 1


@pytest.mark.asyncio
async def test_stream_turn_records_scene_unchanged_when_visual_and_tags_repeat(
    monkeypatch,
) -> None:
    service = AdventureService()
    run, persisted = _companion_stream_run(stale_status="generated")
    partner = AsyncMock()

    events = await _run_companion_turn(
        service,
        monkeypatch,
        run,
        persisted,
        # 前手番の visual_state と画像タグをそのまま返す
        visual=AsyncMock(return_value=_companion_visual()),
        partner=partner,
    )

    assert events[-1]["event"] == "complete"
    assert not any(event["event"] == "partner_image" for event in events)
    assert _turn_payload(events)["partner_portrait_status"] == "scene_unchanged"
    saved = json.loads(persisted.state_json)
    # 前手番の "generated" が残らない
    assert saved["partner_portrait_status"] == "scene_unchanged"
    assert saved["last_image_prompt"] == _COMPANION_LAST_PROMPT
    partner.assert_not_awaited()


@pytest.mark.asyncio
async def test_stream_turn_records_partner_absent_when_not_in_main_characters(
    monkeypatch,
) -> None:
    service = AdventureService()
    run, persisted = _companion_stream_run()
    partner = AsyncMock()

    events = await _run_companion_turn(
        service,
        monkeypatch,
        run,
        persisted,
        visual=AsyncMock(
            return_value=_companion_visual(scene_tags="park", with_partner=False)
        ),
        partner=partner,
    )

    assert events[-1]["event"] == "complete"
    assert _turn_payload(events)["partner_portrait_status"] == "partner_absent"
    assert json.loads(persisted.state_json)["partner_portrait_status"] == (
        "partner_absent"
    )
    partner.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("parallel", [False, True])
async def test_stream_turn_records_failed_partner_portrait_without_stopping(
    monkeypatch, parallel
) -> None:
    service = AdventureService()
    run, persisted = _companion_stream_run()

    events = await _run_companion_turn(
        service,
        monkeypatch,
        run,
        persisted,
        visual=AsyncMock(return_value=_companion_visual(scene_tags="campus, sunset")),
        partner=AsyncMock(side_effect=RuntimeError("image api down")),
        parallel=parallel,
    )

    assert events[-1]["event"] == "complete"
    assert _turn_payload(events)["partner_portrait_status"] == "failed"
    assert json.loads(persisted.state_json)["partner_portrait_status"] == "failed"


@pytest.mark.asyncio
async def test_stream_turn_records_visual_failed(monkeypatch) -> None:
    service = AdventureService()
    run, persisted = _companion_stream_run()
    partner = AsyncMock()

    events = await _run_companion_turn(
        service,
        monkeypatch,
        run,
        persisted,
        visual=AsyncMock(side_effect=RuntimeError("visual llm down")),
        partner=partner,
    )

    assert events[-1]["event"] == "complete"
    assert any(
        event["event"] == "error" and event["data"]["phase"] == "image_generation"
        for event in events
    )
    assert _turn_payload(events)["partner_portrait_status"] == "visual_failed"
    partner.assert_not_awaited()


@pytest.mark.asyncio
async def test_stream_turn_records_not_requested_when_fe_skips_partner(
    monkeypatch,
) -> None:
    service = AdventureService()
    run, persisted = _companion_stream_run()
    partner = AsyncMock()

    events = await _run_companion_turn(
        service,
        monkeypatch,
        run,
        persisted,
        visual=AsyncMock(return_value=_companion_visual(scene_tags="campus, sunset")),
        partner=partner,
        generate_partner_portrait=False,
    )

    assert events[-1]["event"] == "complete"
    assert _turn_payload(events)["partner_portrait_status"] == "not_requested"
    partner.assert_not_awaited()


# ---- 持ち物システム(inventory_enabled) ----


def _inventory_state(state: dict) -> dict:
    """黒いブラを1つ所持し、美咲に1回の境界侵害記録がある state。"""
    state["inventory_enabled"] = True
    state["inventory"] = {
        "items": [
            {
                "id": "i1",
                "name": "黒いブラ",
                "category": "underwear",
                "tags": [],
                "quantity": 1,
                "obtained_from": "character:美咲",
                "obtained_turn": 1,
                "capabilities": ["give", "wear", "discard"],
                "worn": False,
                "metadata": {},
            }
        ],
        "next_id": 2,
        "log": [],
    }
    state["npc_states"] = {
        "美咲": {
            "boundary_violations": 1,
            "last_violation_turn": 1,
            "last_violation": "初対面で下着を要求",
            "last_violation_severity": "minor",
            "notes": [],
        }
    }
    return state


def test_inventory_prompts_only_when_enabled() -> None:
    service = AdventureService()
    plain = service._narrative_system_prompt("ja")
    assert "INVENTORY:" not in plain
    enabled = service._narrative_system_prompt("ja", inventory=True)
    assert "INVENTORY:" in enabled
    assert "player_input is what the player says" in enabled
    assert "boundary_violations" in enabled
    # 対面会話モードでも台本形式が最後のまま
    companion = service._narrative_system_prompt(
        "ja", romance=True, script_names=("美咲", "主人公"), inventory=True
    )
    assert "INVENTORY:" in companion
    assert companion.endswith("separate lines with \\n.")

    resolution = service._resolution_system_prompt("ja")
    assert '"world_events"' not in resolution
    resolution = service._resolution_system_prompt("ja", inventory=True)
    assert '"world_events":[]' in resolution
    assert '"reality_patch"' not in resolution
    assert "affection_delta must be negative" not in resolution
    romance_alter = service._resolution_system_prompt(
        "ja", romance=True, inventory=True, reality_patch=True
    )
    assert '"reality_patch":null' in romance_alter
    assert "npc_boundary_reset" in romance_alter
    assert "affection_delta must be negative" in romance_alter
    # バイト手番だけ賃金を item_transfer にしない指示を添える
    wage_rule = "never report the pay, salary, wages"
    assert wage_rule not in romance_alter
    romance_work = service._resolution_system_prompt(
        "ja", romance=True, inventory=True, work=True
    )
    assert wage_rule in romance_work
    assert wage_rule not in service._resolution_system_prompt(
        "ja", romance=True, work=True
    )

    assert "worn_inventory_items" not in service._visual_system_prompt("ja")
    assert "worn_inventory_items" in service._visual_system_prompt(
        "ja", inventory_worn=True
    )


def test_companion_narrative_guidance_requests_three_beats_but_allows_short_replies() -> (
    None
):
    service = AdventureService()
    names = ("美咲", "主人公")
    narrative = service._narrative_system_prompt("ja", romance=True, script_names=names)
    for marker in ("BEAT 1", "BEAT 2", "BEAT 3", "two to five sentences", "never pad"):
        assert marker in narrative
    assert "exactly one spoken line" not in narrative
    assert "speak at least twice" not in narrative
    assert narrative.endswith("separate lines with \\n.")
    director = service._director_system_prompt("ja", romance=True, script_names=names)
    assert "BEAT 1" in director and director.endswith("separate lines with \\n.")
    plain = service._narrative_system_prompt("ja", romance=True)
    assert "BEAT 1" not in plain
    resolution = service._resolution_system_prompt("ja", romance=True, companion=True)
    assert "at least one choice must answer it directly" in resolution


def test_build_turn_contexts_exposes_inventory_and_item_action() -> None:
    service = AdventureService()
    run = make_romance_run(turn_count=1)
    run.turns = []
    run.objective = "仲良くなる"
    run.language = "ja"
    state = _inventory_state(json.loads(run.state_json))

    contexts = service._build_turn_contexts(
        run,
        json.loads(json.dumps(state)),
        user_input="黒いブラを身につける",
        input_kind="item_action",
        gift_id=None,
        epilogue=False,
        item_action={"item_id": "i1", "action": "wear"},
    )
    assert contexts.inventory_enabled is True
    assert contexts.input_kind == "item_action"
    assert contexts.item_resolution is not None
    assert contexts.item_resolution["resolved"] is True
    assert contexts.turn_context["inventory"]["items"][0]["id"] == "i1"
    assert contexts.turn_context["npc_states"]["美咲"]["boundary_violations"] == 1
    assert contexts.turn_context["item_action"] == {"item_id": "i1", "action": "wear"}
    assert contexts.turn_context["item_resolution"]["outcome"] == "worn"
    # ビジュアルには行動後(着用済み)の服装を渡す
    assert contexts.visual_turn_context["worn_inventory_items"] == [
        {"name": "黒いブラ", "category": "underwear", "tags": []}
    ]
    # 生の state からは持ち物を除き、整形版だけを渡す
    assert "inventory" not in contexts.turn_context["state"]
    assert "npc_states" not in contexts.turn_context["state"]

    # 成立しない行動は手番未消費で弾く
    with pytest.raises(AdventureError) as missing:
        service._build_turn_contexts(
            run,
            json.loads(json.dumps(state)),
            user_input="x",
            input_kind="item_action",
            gift_id=None,
            epilogue=False,
            item_action={"item_id": "i9", "action": "wear"},
        )
    assert missing.value.code == "invalid_item"

    # 無効な run では持ち物のキーを載せず、パネル行動は拒否する
    disabled = json.loads(json.dumps(state))
    disabled["inventory_enabled"] = False
    plain = service._build_turn_contexts(
        run,
        json.loads(json.dumps(disabled)),
        user_input="話す",
        input_kind="free_text",
        gift_id=None,
        epilogue=False,
    )
    assert plain.inventory_enabled is False
    assert "inventory" not in plain.turn_context
    assert "npc_states" not in plain.turn_context
    assert plain.visual_turn_context["worn_inventory_items"] is None
    with pytest.raises(AdventureError) as off:
        service._build_turn_contexts(
            run,
            json.loads(json.dumps(disabled)),
            user_input="x",
            input_kind="item_action",
            gift_id=None,
            epilogue=False,
            item_action={"item_id": "i1", "action": "wear"},
        )
    assert off.value.code == "inventory_disabled"


def test_rewind_keep_keys_and_lean_state_cover_inventory() -> None:
    assert "inventory_enabled" in AdventureService._REWIND_KEEP_KEYS
    assert "inventory" not in AdventureService._REWIND_KEEP_KEYS
    assert "npc_states" not in AdventureService._REWIND_KEEP_KEYS
    lean = _lean_state_for_llm(
        {
            "inventory_enabled": True,
            "inventory": {"items": []},
            "npc_states": {},
            "world_events_applied": [],
            "clues": [],
        }
    )
    assert lean == {"clues": []}


@pytest.mark.asyncio
async def test_rewind_keeps_inventory_setting_but_restores_items(
    isolated_db, tmp_path
) -> None:
    session_factory = isolated_db.async_factory
    await _seed_rewind_run(session_factory, tmp_path)
    async with session_factory() as db:
        run = await db.get(AdventureRun, "run-1")
        current = json.loads(run.state_json)
        current.update(
            {
                "inventory_enabled": True,
                "inventory": {
                    "items": [
                        {"id": "i1", "name": "黒いブラ"},
                        {"id": "i2", "name": "赤いリボン"},
                    ],
                    "next_id": 3,
                    "log": [],
                },
            }
        )
        run.state_json = json.dumps(current, ensure_ascii=False)
        turn = (
            await db.execute(
                select(AdventureTurn).where(AdventureTurn.turn_number == 1)
            )
        ).scalar_one()
        delta = json.loads(turn.state_delta_json)
        # 手番1の時点では OFF だった設定と、当時の所持品
        delta.update(
            {
                "inventory_enabled": False,
                "inventory": {
                    "items": [{"id": "i1", "name": "黒いブラ"}],
                    "next_id": 2,
                    "log": [],
                },
            }
        )
        turn.state_delta_json = json.dumps(delta, ensure_ascii=False)
        await db.commit()
    service = _patched_service(tmp_path)

    result = await service.rewind_to_turn("run-1", 1)

    # 設定は現在値を保ち、所持品は巻き戻し先のスナップショットへ戻る
    assert result["inventory_enabled"] is True
    assert [item["id"] for item in result["inventory"]["items"]] == ["i1"]


def test_serialize_turn_exposes_inventory_and_world_events() -> None:
    service = AdventureService()
    turn = make_serializable_turn(
        {
            "inventory_enabled": True,
            "inventory": {
                "items": [
                    {
                        "id": "i1",
                        "name": "黒いブラ",
                        "category": "underwear",
                        "quantity": 1,
                        "capabilities": ["give", "wear", "discard"],
                    }
                ],
                "next_id": 2,
                "log": [],
            },
            "world_events_applied": [
                {
                    "turn": 1,
                    "type": "item_transfer",
                    "item": "黒いブラ",
                    "from": "character:美咲",
                    "to": "player",
                    "origin": "event",
                }
            ],
        }
    )
    payload = service._serialize_turn(turn)
    assert payload["inventory"]["items"][0]["name"] == "黒いブラ"
    assert payload["world_events_applied"][0]["type"] == "item_transfer"
    plain = service._serialize_turn(make_serializable_turn({"clues": []}))
    assert "inventory" not in plain and "world_events_applied" not in plain


def test_serialize_run_exposes_inventory_flags() -> None:
    service = AdventureService()

    def run_with(state: dict) -> SimpleNamespace:
        return SimpleNamespace(
            id="run-inv",
            source_session_id=None,
            source_history_id=None,
            preset="escape",
            title="テスト",
            objective="脱出する",
            constraints_json="[]",
            status="active",
            turn_count=0,
            max_turns=8,
            ending_title=None,
            ending_summary=None,
            language="ja",
            current_image_path="current.png",
            initial_image_path="initial.png",
            snapshot_json="{}",
            created_at=None,
            updated_at=None,
            state_json=json.dumps(state, ensure_ascii=False),
        )

    enabled = service._serialize_run(
        run_with(
            {
                "inventory_enabled": True,
                "inventory": {"items": [], "next_id": 1, "log": []},
                "npc_states": {
                    "店員": {
                        "boundary_violations": 2,
                        "last_violation_turn": 3,
                        "notes": ["秘密"],
                    }
                },
            }
        ),
        [],
        include_snapshot=False,
    )
    assert enabled["inventory_enabled"] is True
    assert enabled["inventory"] == {"items": [], "log": []}
    # ノートは隠し情報なので配信しない
    assert enabled["npc_states"] == {
        "店員": {"boundary_violations": 2, "last_violation_turn": 3}
    }
    disabled = service._serialize_run(
        run_with({"inventory": {"items": [{"id": "i1", "name": "x"}]}}),
        [],
        include_snapshot=False,
    )
    assert disabled["inventory_enabled"] is False
    assert disabled["inventory"] is None and disabled["npc_states"] is None


def _settings_harness(monkeypatch, service, state: dict, *, preset: str = "romance"):
    run = _romance_settings_run(state, preset=preset)
    persisted = SimpleNamespace(id="run-1", state_json=run.state_json, updated_at=None)

    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, "run-1"): persisted}),
    )
    return run, persisted


@pytest.mark.asyncio
async def test_update_run_settings_inventory_round_trip(monkeypatch) -> None:
    service = AdventureService()
    state = json.loads(make_romance_run().state_json)
    state.update({"choices": [], "opening_narrative": "開始"})
    run, persisted = _settings_harness(monkeypatch, service, state)

    result = await service.update_run_settings(
        "run-1",
        use_precise_reference=False,
        enable_composite_scene=False,
        inventory_enabled=True,
    )
    assert result["inventory_enabled"] is True
    assert result["inventory"] == {"items": [], "log": []}
    saved = json.loads(persisted.state_json)
    assert saved["inventory_enabled"] is True and saved["inventory"]["items"] == []

    # None は据え置き
    run.state_json = persisted.state_json
    result = await service.update_run_settings(
        "run-1", use_precise_reference=False, enable_composite_scene=False
    )
    assert result["inventory_enabled"] is True

    # OFF にしても所持品データは残す(再度 ON で復帰する)
    run.state_json = persisted.state_json
    result = await service.update_run_settings(
        "run-1",
        use_precise_reference=False,
        enable_composite_scene=False,
        inventory_enabled=False,
    )
    assert result["inventory_enabled"] is False and result["inventory"] is None
    assert "inventory" in json.loads(persisted.state_json)


@pytest.mark.asyncio
async def test_update_run_settings_ignores_inventory_for_templates(monkeypatch) -> None:
    service = AdventureService()
    state = {
        "choices": [],
        "clues": [],
        "milestones": [],
        "completed_milestones": [],
        "opening_narrative": "開始",
        "scenario_template_id": "princess_locked_room",
        "visual_state": {"location": "room", "appearance": "1girl"},
    }
    _, persisted = _settings_harness(monkeypatch, service, state, preset="escape")

    result = await service.update_run_settings(
        "run-1",
        use_precise_reference=False,
        enable_composite_scene=False,
        inventory_enabled=True,
    )
    assert result["inventory_enabled"] is False
    assert "inventory_enabled" not in json.loads(persisted.state_json)


async def _run_inventory_turn(
    service: AdventureService,
    monkeypatch,
    run: SimpleNamespace,
    persisted: SimpleNamespace,
    *,
    resolution,
    item_resolution: dict | None = None,
    input_kind: str = "free_text",
    user_input: str = "話す",
) -> list[dict]:
    from gateway.services.adventure_service import _TurnContexts

    def fake_contexts(_run, state, **_kwargs):
        return _TurnContexts(
            turn_context={"player_input": user_input},
            visual_turn_context={
                "player_input": user_input,
                "worn_inventory_items": [],
            },
            input_kind=input_kind,
            narration_voice="second_person",
            narration_pronoun="あなた",
            speech_rule="",
            appearance_update_allowed=False,
            template=None,
            template_resolution={},
            romance_sim=state["sim"],
            romance_resolution={
                "kind": "talk",
                "day": 2,
                "slot": "day",
                "next_day": 2,
                "next_slot": "night",
                "total_days": 7,
                "money_delta": 0,
                "affection_delta": 0,
            },
            appearance_lock="",
            previous_choice_key=(),
            script_names=("美咲", "主人公"),
            inventory_enabled=True,
            item_resolution=item_resolution,
        )

    async def fake_stream(system_prompt, user_prompt, **kwargs):
        yield "美咲「はい、どうぞ」"

    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        service, "_companion_outfit_options", AsyncMock(return_value=[])
    )
    monkeypatch.setattr(service, "_build_turn_contexts", fake_contexts)
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_feeling_stream",
        fake_stream,
    )
    monkeypatch.setattr(
        service, "_generate_resolution_output", AsyncMock(return_value=resolution)
    )
    monkeypatch.setattr(
        service, "_generate_visual_output", AsyncMock(return_value=_companion_visual())
    )
    monkeypatch.setattr(
        service, "_ensure_romance_background_unlocked", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(
        service, "_generate_partner_portrait_unlocked", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service._image_calls_parallelizable",
        lambda: False,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        _fake_database(persisted),
    )
    return [
        event
        async for event in service.stream_turn(
            run_id="run-1",
            client_turn_id="c-4",
            user_input=user_input,
            input_kind=input_kind,
            generate_partner_portrait=False,
        )
    ]


def _inventory_stream_run() -> tuple[SimpleNamespace, SimpleNamespace]:
    run, persisted = _companion_stream_run()
    state = _inventory_state(json.loads(run.state_json))
    run.state_json = json.dumps(state, ensure_ascii=False)
    persisted.state_json = run.state_json
    return run, persisted


def _romance_resolution(**fields) -> AdventureRomanceResolutionOutput:
    from gateway.services.adventure_service import _default_director_choices

    return AdventureRomanceResolutionOutput.model_validate(
        {"choices": _default_director_choices("ja"), **fields},
        context={
            "fallback_choices": _default_director_choices("ja"),
            "language": "ja",
        },
    )


@pytest.mark.asyncio
async def test_stream_turn_applies_world_events_and_boundary_floor(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run, persisted = _inventory_stream_run()
    resolution = _romance_resolution(
        affection_delta=3,
        world_events=[
            {
                "type": "item_transfer",
                "from": "player",
                "to": "character:美咲",
                "item_id": "i1",
            },
            {
                "type": "boundary_violation",
                "npc": "美咲",
                "reason": "下着を渡した",
                "severity": "major",
            },
            {"type": "item_use", "item": {"name": "存在しない"}},
        ],
    )

    events = await _run_inventory_turn(
        service, monkeypatch, run, persisted, resolution=resolution
    )

    turn = _turn_payload(events)
    assert turn["inventory"]["items"] == []
    assert [entry["type"] for entry in turn["world_events_applied"]] == [
        "item_transfer",
        "boundary_violation",
    ]
    saved = json.loads(persisted.state_json)
    assert saved["npc_states"]["美咲"]["boundary_violations"] == 2
    assert saved["inventory"]["log"][-1]["npc"] == "美咲"
    # 境界侵害の手番は +3 の申告でも好感度が必ず下がる
    assert saved["sim"]["affection"] == ROMANCE_AFFECTION_START - 1


@pytest.mark.asyncio
async def test_stream_turn_applies_item_resolution_without_clothing_override(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run, persisted = _inventory_stream_run()
    item_resolution = {
        "action": "wear",
        "item": {"id": "i1", "name": "黒いブラ", "category": "underwear"},
        "target": None,
        "resolved": True,
        "outcome": "worn",
    }

    events = await _run_inventory_turn(
        service,
        monkeypatch,
        run,
        persisted,
        resolution=_romance_resolution(),
        item_resolution=item_resolution,
        input_kind="item_action",
        user_input="黒いブラを身につける",
    )

    done = next(event for event in events if event["event"] == "narrative_done")
    # 本文が触れていない確定行動は1文補う
    assert done["data"]["narrative"].endswith("君は黒いブラを身につけた。")
    saved = json.loads(persisted.state_json)
    assert saved["inventory"]["items"][0]["worn"] is True
    assert saved["world_events_applied"][0]["origin"] == "action"
    # 定型文「〜を身につける」で visual_state.clothing が丸ごと置き換わらない
    assert saved["visual_state"]["clothing"] == "制服"


@pytest.mark.asyncio
async def test_stream_turn_applies_reality_patch_only_on_reality_alter(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    resolution = _romance_resolution(
        reality_patch={
            "inventory": [
                {
                    "op": "add",
                    "item": {"name": "赤いリボン", "category": "accessory"},
                    "from": "character:美咲",
                    "obtained_when": "昨日",
                }
            ],
            "npc_notes": [{"npc": "美咲", "note": "昨日リボンを贈った"}],
            "npc_boundary_reset": ["美咲"],
        }
    )

    run, persisted = _inventory_stream_run()
    await _run_inventory_turn(
        service,
        monkeypatch,
        run,
        persisted,
        resolution=resolution,
        input_kind="reality_alter",
        user_input="現実改変：美咲は昨日、私に赤いリボンをプレゼントした",
    )
    saved = json.loads(persisted.state_json)
    names = [item["name"] for item in saved["inventory"]["items"]]
    assert names == ["黒いブラ", "赤いリボン"]
    assert saved["inventory"]["items"][1]["metadata"] == {"obtained_when": "昨日"}
    assert saved["npc_states"]["美咲"]["notes"] == ["昨日リボンを贈った"]
    assert saved["npc_states"]["美咲"]["boundary_violations"] == 0

    # 通常の手番では reality_patch を無視する
    run, persisted = _inventory_stream_run()
    await _run_inventory_turn(
        service, monkeypatch, run, persisted, resolution=resolution
    )
    saved = json.loads(persisted.state_json)
    assert [item["name"] for item in saved["inventory"]["items"]] == ["黒いブラ"]
    assert saved["npc_states"]["美咲"]["boundary_violations"] == 1
    assert saved["world_events_applied"] == []


# --- 同一性タグ署名(identity_signature) ---------------------------------------


def _signature_run() -> SimpleNamespace:
    return SimpleNamespace(text_model=None, nsfw_mode=False, preset="generated")


def _patch_user_settings(monkeypatch) -> None:
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={}),
    )


@pytest.mark.asyncio
async def test_prepare_image_prompt_applies_identity_signature_to_copy_only(
    monkeypatch,
) -> None:
    """署名は変換後の複製にだけ先頭注入し、raw(last_image_prompt 用)は変えない。"""
    service = AdventureService()
    _patch_user_settings(monkeypatch)
    state = {
        "identity_tags": "1girl, blonde hair, long hair, blue eyes",
        "visual_state": {},
    }
    override = AdventureImagePromptOutput(
        scene_tags="classroom",
        player_tags="1boy, black hair, short hair, school uniform, smile",
    )

    image_prompt, *_rest, raw = await service._prepare_image_prompt(
        _signature_run(), state, redraw_from_reference=False, prompt_override=override
    )

    assert raw is override
    assert override.player_tags == "1boy, black hair, short hair, school uniform, smile"
    assert image_prompt.player_tags == (
        "1girl, blonde hair, long hair, blue eyes, school uniform, smile"
    )


@pytest.mark.asyncio
async def test_prepare_image_prompt_override_beats_state_signature(monkeypatch) -> None:
    """手番中は DB の state が古いため、呼び出し側の override を優先する。"""
    service = AdventureService()
    _patch_user_settings(monkeypatch)
    state = {"identity_tags": "1girl, blonde hair", "visual_state": {}}
    override = AdventureImagePromptOutput(
        scene_tags="classroom", player_tags="1girl, blonde hair, school uniform"
    )

    image_prompt, *_rest = await service._prepare_image_prompt(
        _signature_run(),
        state,
        redraw_from_reference=False,
        prompt_override=override,
        identity_tags_override="1girl, pink hair, twintails",
    )

    assert image_prompt.player_tags == "1girl, pink hair, twintails, school uniform"


@pytest.mark.asyncio
async def test_prepare_image_prompt_signs_partner_entry_only(monkeypatch) -> None:
    """攻略対象の npc 枠にだけ署名を付け、他の NPC は書き換えない。

    手番中は prompt_override(AdventureVisualOutput)の visual_state を state より
    優先して添字を引く。
    """
    from gateway.services.adventure_models import AdventureVisualCharacter

    service = AdventureService()
    _patch_user_settings(monkeypatch)
    state = {
        "identity_tags": "1boy, black hair",
        "partner_identity_tags": "1girl, silver hair, red eyes",
        "sim": {"partner_name": "美咲"},
        # state 側は添字 0 に攻略対象を置き、override 側の並び(添字 1)が勝つことを見る
        "visual_state": {"main_characters": [{"name": "美咲"}, {"name": "友人"}]},
    }
    override = AdventureVisualOutput(
        scene_tags="cafe",
        player_tags="1boy, black hair, jacket",
        npc_tags=["1boy, brown hair, apron", "1girl, black hair, blue eyes, dress"],
        visual_state=AdventureVisualState(
            location="cafe",
            appearance="黒髪の青年",
            main_characters=[
                AdventureVisualCharacter(name="友人", description="店員"),
                AdventureVisualCharacter(name="美咲", description="笑顔"),
            ],
        ),
    )

    image_prompt, *_rest = await service._prepare_image_prompt(
        _signature_run(), state, redraw_from_reference=False, prompt_override=override
    )

    assert image_prompt.npc_tags[0] == "1boy, brown hair, apron"
    assert image_prompt.npc_tags[1] == "1girl, silver hair, red eyes, dress"
    assert override.npc_tags[1] == "1girl, black hair, blue eyes, dress"


@pytest.mark.asyncio
async def test_prepare_image_prompt_honors_user_edited_identity(monkeypatch) -> None:
    """画像プロンプトモーダルの手編集は署名より優先し、新しい署名として保存する。

    未編集(raw と同じ)や服装だけの編集では署名を変えない。
    """
    service = AdventureService()
    _patch_user_settings(monkeypatch)

    def build_state() -> dict:
        return {
            "identity_tags": "1girl, blonde hair",
            "last_image_prompt": {
                "scene_tags": "classroom",
                "player_tags": "1girl, blonde hair, dress",
                "npc_tags": [],
            },
            "visual_state": {},
        }

    # 同一性を編集 → 採用して state に書く
    state = build_state()
    image_prompt, *_rest = await service._prepare_image_prompt(
        _signature_run(),
        state,
        redraw_from_reference=False,
        prompt_override=AdventureImagePromptOutput(
            scene_tags="classroom", player_tags="1girl, silver hair, dress"
        ),
        honor_user_edits=True,
    )
    assert image_prompt.player_tags == "1girl, silver hair, dress"
    assert state["identity_tags"] == "1girl, silver hair"

    # 服装だけの編集 → 署名は据え置き
    state = build_state()
    image_prompt, *_rest = await service._prepare_image_prompt(
        _signature_run(),
        state,
        redraw_from_reference=False,
        prompt_override=AdventureImagePromptOutput(
            scene_tags="classroom", player_tags="1girl, blonde hair, swimsuit"
        ),
        honor_user_edits=True,
    )
    assert image_prompt.player_tags == "1girl, blonde hair, swimsuit"
    assert state["identity_tags"] == "1girl, blonde hair"

    # honor_user_edits が無い経路(手番・開幕)は署名を強制する
    state = build_state()
    image_prompt, *_rest = await service._prepare_image_prompt(
        _signature_run(),
        state,
        redraw_from_reference=False,
        prompt_override=AdventureImagePromptOutput(
            scene_tags="classroom", player_tags="1girl, silver hair, dress"
        ),
    )
    assert image_prompt.player_tags == "1girl, blonde hair, dress"
    assert state["identity_tags"] == "1girl, blonde hair"


@pytest.mark.asyncio
async def test_prepare_image_prompt_honors_user_edited_partner_identity(
    monkeypatch,
) -> None:
    service = AdventureService()
    _patch_user_settings(monkeypatch)
    state = {
        "identity_tags": "1boy, black hair",
        "partner_identity_tags": "1girl, blonde hair",
        "sim": {"partner_name": "美咲"},
        "visual_state": {"main_characters": [{"name": "美咲"}]},
        "last_image_prompt": {
            "scene_tags": "cafe",
            "player_tags": "1boy, black hair, jacket",
            "npc_tags": ["1girl, blonde hair, dress"],
        },
    }

    image_prompt, *_rest = await service._prepare_image_prompt(
        _signature_run(),
        state,
        redraw_from_reference=False,
        prompt_override=AdventureImagePromptOutput(
            scene_tags="cafe",
            player_tags="1boy, black hair, jacket",
            npc_tags=["1girl, red hair, dress"],
        ),
        honor_user_edits=True,
    )

    assert image_prompt.npc_tags == ["1girl, red hair, dress"]
    assert state["partner_identity_tags"] == "1girl, red hair"
    assert state["identity_tags"] == "1boy, black hair"


def test_scene_character_frames_add_cross_identity_negatives() -> None:
    from gateway.services.adventure_service import _scene_character_frames

    with_npc = AdventureImagePromptOutput(
        scene_tags="street",
        player_tags="1boy, black hair, brown eyes, jacket",
        npc_tags=["1girl, blonde hair, blue eyes, dress"],
    )
    frames = _scene_character_frames(
        with_npc, player_prompt="player prompt", nsfw_mode=False
    )
    assert frames[0]["prompt"] == "player prompt"
    assert frames[0]["position"] == (0.55, 0.5)
    assert frames[0]["negative_prompt"] == "blonde hair, blue eyes"
    assert frames[1]["position"] == (0.18, 0.5)
    assert frames[1]["negative_prompt"] == "black hair, brown eyes"
    assert "1girl, blonde hair, blue eyes, dress" in frames[1]["prompt"]

    solo = AdventureImagePromptOutput(
        scene_tags="street", player_tags="1boy, black hair, jacket"
    )
    solo_frames = _scene_character_frames(
        solo, player_prompt="player prompt", nsfw_mode=False
    )
    assert len(solo_frames) == 1
    assert "negative_prompt" not in solo_frames[0]


@pytest.mark.asyncio
async def test_generate_image_passes_cross_identity_negatives_to_novelai(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    current_path = tmp_path / "current.png"
    current_path.write_bytes(b"current")
    run = SimpleNamespace(
        id="run-1",
        turn_count=0,
        current_image_path=str(current_path),
        initial_image_path=str(current_path),
        state_json="{}",
        text_model=None,
        nsfw_mode=False,
        preset="generated",
    )
    persisted_run = SimpleNamespace(
        id="run-1",
        current_image_path=str(current_path),
        updated_at=None,
        state_json="{}",
    )
    generate_image = AsyncMock(return_value=SimpleNamespace(images=[b"generated"]))
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.session_store.get_user_settings",
        AsyncMock(return_value={"nsfw_mode": False, "language": "ja"}),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_text",
        AsyncMock(
            return_value=SimpleNamespace(
                content=json.dumps(
                    {
                        "scene_tags": "street, night",
                        "player_tags": "1girl, blonde hair, blue eyes, navy dress",
                        "npc_tags": ["1boy, black hair, brown eyes, suit"],
                        "identity_tags": "1girl, blonde hair, blue eyes",
                    }
                )
            )
        ),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.image_service.generate_image",
        generate_image,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, None): persisted_run}),
    )

    await service.generate_image("run-1", redraw_from_reference=True)

    characters = generate_image.await_args.kwargs["characters"]
    assert characters[0]["negative_prompt"] == "black hair, brown eyes"
    assert characters[1]["negative_prompt"] == "blonde hair, blue eyes"
    # last_image_prompt は従来どおり 3 キー(identity_tags は持たない)
    saved = json.loads(persisted_run.state_json)
    assert set(saved["last_image_prompt"]) == {"scene_tags", "player_tags", "npc_tags"}


@pytest.mark.asyncio
async def test_generate_partner_portrait_unlocked_applies_signature(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run = SimpleNamespace(
        id="run-1",
        state_json=json.dumps(
            {
                "partner_identity_tags": "1girl, silver hair, red eyes",
                "sim": {"partner_name": "美咲"},
            }
        ),
        nsfw_mode=False,
    )
    generate_image = patch_portrait_generation(monkeypatch, service, run)

    await service._generate_partner_portrait_unlocked(
        "run-1", partner_tags="1girl, black hair, smile, dress", turn_number=2
    )
    prompt = generate_image.await_args.args[0]
    assert prompt.startswith("1girl, silver hair, red eyes, smile, dress")
    assert "black hair" not in prompt

    # 手番中は override が保存済みの署名より優先される
    await service._generate_partner_portrait_unlocked(
        "run-1",
        partner_tags="1girl, black hair, smile, dress",
        turn_number=3,
        partner_identity_override="1girl, pink hair",
    )
    prompt = generate_image.await_args.args[0]
    assert prompt.startswith("1girl, pink hair, smile, dress")


def test_partner_portrait_tags_from_state_applies_signature() -> None:
    state = {
        "partner_identity_tags": "1girl, silver hair",
        "sim": {"partner_name": "美咲", "partner_appearance": "1girl, black hair"},
        "visual_state": {
            "main_characters": [{"name": "美咲", "clothing": "dress"}],
        },
        "last_image_prompt": {"npc_tags": ["1girl, black hair, dress, smile"]},
    }
    tags = AdventureService._partner_portrait_tags_from_state(state)
    assert tags == "1girl, silver hair, dress, smile"

    # 相手が居ない手番の補完(sim の外見 + 服装)にも署名が付く
    state["visual_state"]["main_characters"] = []
    assert AdventureService._partner_portrait_tags_from_state(state) == (
        "1girl, silver hair"
    )

    # 署名が無ければ従来どおり
    del state["partner_identity_tags"]
    assert AdventureService._partner_portrait_tags_from_state(state) == (
        "1girl, black hair"
    )


@pytest.mark.asyncio
async def test_prepare_turn_state_backfills_identity_and_seed() -> None:
    service = AdventureService()
    run = SimpleNamespace(turn_count=2, opening_state_json="{}")
    state = {
        "appearance_lock": "1girl, blonde hair, long hair",
        "last_image_prompt": {
            "scene_tags": "park",
            "player_tags": "1girl, blonde hair, blue eyes, dress",
            "npc_tags": ["1boy, black hair, suit"],
        },
        "sim": {"partner_name": "太郎", "partner_appearance": "1boy, brown hair"},
        "visual_state": {"main_characters": [{"name": "太郎"}]},
    }

    await service._prepare_turn_state(run, state)

    assert state["identity_tags"] == "1girl, blonde hair, blue eyes"
    assert state["partner_identity_tags"] == "1boy, black hair"
    assert 0 <= state["image_seed"] <= 999_999_999
    seed = state["image_seed"]

    # 2 回目は据え置き(再採番しない)
    await service._prepare_turn_state(run, state)
    assert state["image_seed"] == seed

    # 画像タグが無い旧 run は外見ロックと sim の外見から起こす
    legacy = {
        "appearance_lock": "1boy, black hair, short hair",
        "sim": {"partner_name": "花子", "partner_appearance": "1girl, red hair"},
        "visual_state": {"main_characters": []},
    }
    await service._prepare_turn_state(run, legacy)
    assert legacy["identity_tags"] == "1boy, black hair, short hair"
    assert legacy["partner_identity_tags"] == "1girl, red hair"


def _visual_for_refresh(
    *, player_tags: str, identity_tags: str = "", appearance: str = "少女"
) -> AdventureVisualOutput:
    return AdventureVisualOutput(
        scene_tags="park",
        player_tags=player_tags,
        identity_tags=identity_tags,
        visual_state=AdventureVisualState(location="park", appearance=appearance),
    )


def test_refresh_identity_tags_uses_turn_output_not_old_signature() -> None:
    """現実改変の手番は、この手番の出力だけから署名を作り直す(旧署名は補完に使わない)。"""
    service = AdventureService()
    state = {"identity_tags": "1boy, black hair, brown eyes"}
    visual = _visual_for_refresh(
        player_tags="1girl, silver hair, long hair, dress",
        identity_tags="",
        appearance="1girl, silver hair, long hair, blue eyes",
    )

    service._refresh_identity_tags(state, visual, template=None, template_resolution={})

    assert state["identity_tags"] == "1girl, silver hair, long hair, blue eyes"

    # LLM が identity_tags に旧署名を写しても player_tags が優先される
    visual = _visual_for_refresh(
        player_tags="1girl, silver hair, long hair, dress",
        identity_tags="1boy, black hair, brown eyes",
    )
    service._refresh_identity_tags(state, visual, template=None, template_resolution={})
    assert state["identity_tags"] == "1girl, silver hair, long hair, brown eyes"

    # 同一性タグの無い出力は据え置き
    service._refresh_identity_tags(
        state,
        _visual_for_refresh(player_tags="dress, smile"),
        template=None,
        template_resolution={},
    )
    assert state["identity_tags"] == "1girl, silver hair, long hair, brown eyes"


def test_refresh_identity_tags_applies_template_transform_on_perfect_score() -> None:
    service = AdventureService()
    template = SCENARIO_TEMPLATES["princess_locked_room"]
    state = {"identity_tags": "1boy, black hair, short hair"}
    # LLM が変身を取りこぼした出力でも、テンプレートの変換で女性化される
    visual = _visual_for_refresh(player_tags="1boy, black hair, short hair, dress")

    service._refresh_identity_tags(
        state, visual, template=template, template_resolution={"event": "perfect_score"}
    )

    signature = state["identity_tags"]
    assert "1boy" not in signature
    assert signature.startswith("1girl, ")
    assert "long hair" in signature
    assert "short hair" not in signature
    assert "black hair" in signature


def test_refresh_partner_identity_tags_uses_turn_npc_tags() -> None:
    from gateway.services.adventure_models import AdventureVisualCharacter

    service = AdventureService()
    state = {"partner_identity_tags": "1girl, blonde hair"}
    visual = AdventureVisualOutput(
        scene_tags="park",
        player_tags="1boy",
        npc_tags=["1boy, black hair, short hair, suit"],
        visual_state=AdventureVisualState(
            location="park",
            appearance="x",
            main_characters=[AdventureVisualCharacter(name="美咲", description="x")],
        ),
    )

    service._refresh_partner_identity_tags(state, visual, {"partner_name": "美咲"})
    assert state["partner_identity_tags"] == "1boy, black hair, short hair"

    # 相手が居ない手番は据え置き
    service._refresh_partner_identity_tags(state, visual, {"partner_name": "花子"})
    assert state["partner_identity_tags"] == "1boy, black hair, short hair"


def test_sync_partner_identity_tags_follows_changed_appearance_only() -> None:
    service = AdventureService()
    state = {
        "partner_identity_tags": "1girl, blonde hair, long hair, blue eyes",
        "sim": {"partner_appearance": "1girl, blonde hair"},
    }
    # 外見が変わっていなければ、npc_tags 由来の詳しい署名を残す
    service._sync_partner_identity_tags(state, previous_appearance="1girl, blonde hair")
    assert state["partner_identity_tags"] == "1girl, blonde hair, long hair, blue eyes"

    state["sim"]["partner_appearance"] = "1boy, black hair"
    service._sync_partner_identity_tags(state, previous_appearance="1girl, blonde hair")
    assert state["partner_identity_tags"] == "1boy, black hair"


@pytest.mark.asyncio
async def test_persist_opening_identity_prefers_llm_identity_tags(monkeypatch) -> None:
    service = AdventureService()
    persisted = SimpleNamespace(id="run-1", state_json="{}")
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, "run-1"): persisted}),
    )
    state = {
        "identity_tags": "1boy",
        "sim": {"partner_name": "美咲"},
        "visual_state": {"main_characters": [{"name": "美咲"}]},
    }
    image_prompt = AdventureImagePromptOutput(
        scene_tags="campus",
        player_tags="1boy, black hair, short hair, uniform",
        npc_tags=["1girl, blonde hair, dress"],
        identity_tags="1boy, black hair, brown eyes",
    )

    await service._persist_opening_identity("run-1", state, image_prompt)

    saved = json.loads(persisted.state_json)
    # identity_tags を優先し、欠けたカテゴリ(髪の長さ)は player_tags で補う
    assert saved["identity_tags"] == "1boy, black hair, short hair, brown eyes"
    assert saved["partner_identity_tags"] == "1girl, blonde hair"
    assert state["identity_tags"] == saved["identity_tags"]
    assert state["partner_identity_tags"] == saved["partner_identity_tags"]


@pytest.mark.asyncio
async def test_stream_turn_shares_run_seed_and_passes_partner_identity(
    monkeypatch, tmp_path
) -> None:
    """立ち絵の seed は run 固定の値で、署名は in-memory の値が override で渡る。"""
    service = AdventureService()
    service._images_dir = tmp_path
    run, persisted = _companion_stream_run(stale_status="scene_unchanged")
    partner_path = tmp_path / "run-1" / "partner-4-abcd1234.png"
    partner_path.parent.mkdir(parents=True)
    partner_path.write_bytes(b"png")
    partner = AsyncMock(return_value=partner_path)

    events = await _run_companion_turn(
        service,
        monkeypatch,
        run,
        persisted,
        visual=AsyncMock(return_value=_companion_visual(scene_tags="campus, sunset")),
        partner=partner,
    )

    assert events[-1]["event"] == "complete"
    saved = json.loads(persisted.state_json)
    kwargs = partner.await_args.kwargs
    assert kwargs["seed_override"] == saved["image_seed"]
    # 旧 run は last_image_prompt の npc_tags から署名をバックフィルする
    assert saved["partner_identity_tags"] == "1girl"
    assert kwargs["partner_identity_override"] == "1girl"


def test_visual_prompts_carry_identity_signature() -> None:
    from gateway.services.adventure_service import _visual_user_payload

    service = AdventureService()
    system_prompt = service._visual_system_prompt("ja", romance=True)
    assert '"identity_tags":"..."' in system_prompt
    assert "required_identity_tags" in system_prompt
    assert "romance_partner.identity_tags" in system_prompt

    payload = json.loads(
        _visual_user_payload(
            narrative="x",
            turn_context={},
            previous_visual={},
            appearance_lock="lock",
            previous_image_tags=None,
            romance_partner=None,
            identity_tags="1girl, blonde hair",
        )
    )
    assert payload["required_identity_tags"] == "1girl, blonde hair"
    blank = json.loads(
        _visual_user_payload(
            narrative="x",
            turn_context={},
            previous_visual={},
            appearance_lock="lock",
            previous_image_tags=None,
            romance_partner=None,
        )
    )
    assert blank["required_identity_tags"] is None


@pytest.mark.asyncio
async def test_image_prompt_converter_passes_required_identity_tags(
    monkeypatch,
) -> None:
    service = AdventureService()
    captured: dict[str, str] = {}

    async def fake_generate_validated(
        _model, *, generate, system_prompt, user_prompt, repair_prompt
    ):
        captured["system"] = system_prompt
        captured["user"] = user_prompt
        return AdventureImagePromptOutput(scene_tags="park", player_tags="1girl")

    monkeypatch.setattr(
        "gateway.services.adventure_service.generate_validated",
        fake_generate_validated,
    )

    await service._generate_image_prompt_output(
        {"location": "park"}, "glm-4-6", required_identity_tags="1girl, blonde hair"
    )

    assert '"identity_tags":"..."' in captured["system"]
    assert "copy it into identity_tags verbatim" in captured["system"]
    assert (
        json.loads(captured["user"])["required_identity_tags"] == "1girl, blonde hair"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("signature", "appearance", "expected_age"),
    [
        ("1boy, black hair", "adult, black hair", "adult"),
        ("1boy, young adult, black hair", "child, black hair", "young adult"),
        ("1boy, black hair", "black hair", ""),
        ("", "adult, black hair", "adult"),
    ],
)
async def test_age_prepare_uses_current_appearance_without_mutating_raw(
    monkeypatch, signature, appearance, expected_age
) -> None:
    service = AdventureService()
    _patch_user_settings(monkeypatch)
    override = AdventureImagePromptOutput(
        scene_tags="garden", player_tags="1boy, black hair, white shirt"
    )
    state = {"identity_tags": signature, "appearance_lock": appearance}
    prompt, *_rest, raw = await service._prepare_image_prompt(
        _signature_run(), state, redraw_from_reference=False, prompt_override=override
    )
    assert raw is override
    assert override.player_tags == "1boy, black hair, white shirt"
    assert "black hair" in prompt.player_tags
    assert "1boy" in prompt.player_tags
    if expected_age:
        assert expected_age in prompt.player_tags
    else:
        assert "adult" not in prompt.player_tags
    assert "child" not in prompt.player_tags


@pytest.mark.asyncio
async def test_age_turn_override_does_not_restore_old_adult_setting(
    monkeypatch,
) -> None:
    service = AdventureService()
    _patch_user_settings(monkeypatch)
    state = {
        "identity_tags": "1boy, adult, black hair",
        "appearance_lock": "adult, black hair",
    }
    visual = _visual_for_refresh(
        player_tags="1boy, child, black hair, coat",
        identity_tags="1boy, adult, black hair",
        appearance="child, black hair",
    )
    service._refresh_identity_tags(state, visual, template=None, template_resolution={})
    assert "child" in state["identity_tags"]
    assert "adult" not in state["identity_tags"]
    stale_state = {"identity_tags": "1boy, adult", "appearance_lock": "adult"}
    prompt, *_rest = await service._prepare_image_prompt(
        _signature_run(),
        stale_state,
        redraw_from_reference=False,
        prompt_override=visual,
        identity_tags_override=state["identity_tags"],
    )
    assert "child" in prompt.player_tags
    assert "adult" not in prompt.player_tags

    # 人物タグから年齢が漏れても、更新後の外見を旧署名より優先する。
    visual.player_tags = "1boy, black hair, coat"
    service._refresh_identity_tags(state, visual, template=None, template_resolution={})
    assert "child" in state["identity_tags"]
    assert "adult" not in state["identity_tags"]


@pytest.mark.asyncio
async def test_age_user_edit_overrides_existing_age(monkeypatch) -> None:
    service = AdventureService()
    _patch_user_settings(monkeypatch)
    state = {
        "identity_tags": "1boy, child, black hair",
        "appearance_lock": "child, black hair",
        "last_image_prompt": {"player_tags": "1boy, child, black hair, coat"},
    }
    prompt, *_rest = await service._prepare_image_prompt(
        _signature_run(),
        state,
        redraw_from_reference=False,
        prompt_override=AdventureImagePromptOutput(
            scene_tags="garden", player_tags="1boy, young adult, black hair, coat"
        ),
        honor_user_edits=True,
    )
    assert "young adult" in state["identity_tags"]
    assert "young adult" in prompt.player_tags
    assert "child" not in prompt.player_tags


@pytest.mark.asyncio
async def test_age_backfill_and_normal_turn_keep_current_player_and_partner_age() -> (
    None
):
    service = AdventureService()
    state = {
        "identity_tags": "1boy, black hair",
        "appearance_lock": "young adult, black hair",
        "initial_appearance_lock": "child, black hair",
        "partner_identity_tags": "1girl, blonde hair",
        "sim": {"partner_name": "美咲", "partner_appearance": "adult, blonde hair"},
        "visual_state": {"main_characters": [{"name": "美咲"}]},
        "last_image_prompt": {
            "player_tags": "1boy, black hair, coat",
            "npc_tags": ["1girl, blonde hair, dress"],
        },
    }
    await service._prepare_turn_state(SimpleNamespace(turn_count=1), state)
    assert "young adult" in state["identity_tags"]
    assert "adult" in state["partner_identity_tags"]
    assert "child" not in state["identity_tags"]
    service._complete_current_age_signatures(
        state, {"player_tags": "1boy, child", "npc_tags": ["1girl, child"]}
    )
    assert "young adult" in state["identity_tags"]
    assert "child" not in state["partner_identity_tags"]


@pytest.mark.asyncio
async def test_age_opening_preserves_source_age_when_converter_omits_it(
    monkeypatch,
) -> None:
    service = AdventureService()
    persisted = SimpleNamespace(id="run-1", state_json="{}")
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, "run-1"): persisted}),
    )
    state = {
        "identity_tags": "1boy, young adult, black hair",
        "sim": {"partner_name": "美咲", "partner_appearance": "adult, blonde hair"},
        "visual_state": {"main_characters": [{"name": "美咲"}]},
    }
    await service._persist_opening_identity(
        "run-1",
        state,
        AdventureImagePromptOutput(
            scene_tags="garden",
            player_tags="1boy, black hair, coat",
            identity_tags="1boy, black hair",
            npc_tags=["1girl, blonde hair, dress"],
        ),
    )
    saved = json.loads(persisted.state_json)
    assert "young adult" in saved["identity_tags"]
    assert "adult" in saved["partner_identity_tags"]


@pytest.mark.asyncio
async def test_age_scene_portraits_and_preview_share_effective_identity(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    _patch_user_settings(monkeypatch)
    model = "nai-diffusion-4-5-full"
    initial = tmp_path / "initial.png"
    initial.write_bytes(b"initial")
    override = AdventureImagePromptOutput(
        scene_tags="garden",
        player_tags="1boy, black hair, white shirt",
        npc_tags=["1girl, blonde hair, blue dress"],
    )
    state = {
        "identity_tags": "1boy, black hair",
        "appearance_lock": "young adult, black hair",
        "partner_identity_tags": "1girl, blonde hair",
        "sim": {"partner_name": "美咲", "partner_appearance": "adult, blonde hair"},
        "visual_state": {"main_characters": [{"name": "美咲"}]},
        "last_image_prompt": override.model_dump(),
    }
    run = SimpleNamespace(
        id="run-1",
        turn_count=0,
        preset="romance",
        state_json=json.dumps(state),
        initial_image_path=str(initial),
        current_image_path=str(initial),
        portrait_image_path=None,
        nsfw_mode=False,
        text_model="glm-4-6",
        image_model=model,
    )
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(service, "_resolve_image_model", AsyncMock(return_value=model))
    monkeypatch.setattr(
        service,
        "_resolve_provider_and_model",
        AsyncMock(return_value=("novelai", model)),
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        fake_database_factory({(AdventureRun, "run-1"): run}),
    )
    dispatch = AsyncMock(return_value=SimpleNamespace(images=[b"image"]))
    monkeypatch.setattr(service, "_dispatch_image_generation", dispatch)
    preview = await service._preview_image_prompts(run, state)
    assert preview is not None
    assert run.state_json == json.dumps(state)
    await service._generate_portrait_unlocked(
        run.id, prompt_override=override, turn_number=0, seed_override=123
    )
    assert dispatch.await_args.args[0] == preview["portrait_prompt"]
    assert "young adult" in dispatch.await_args.args[0]
    assert "adult proportions" in dispatch.await_args.args[0]
    await service._generate_partner_portrait_unlocked(
        run.id, partner_tags=override.npc_tags[0], turn_number=0, seed_override=123
    )
    assert dispatch.await_args.args[0] == preview["partner_prompt"]
    assert "adult proportions" in dispatch.await_args.args[0]
    await service._generate_image_unlocked(
        run.id, None, prompt_override=override, turn_number=0, seed_override=123
    )
    assert dispatch.await_args.args[0] == preview["scene_prompt"]
    frames = dispatch.await_args.kwargs["characters"]
    assert frames[0]["prompt"] == preview["player_prompt"]
    assert "young adult" in frames[0]["prompt"]
    assert "adult" in frames[1]["prompt"]
    assert all(call.kwargs["seed"] == 123 for call in dispatch.await_args_list)


def test_image_prompt_output_tolerates_garbage_identity_tags() -> None:
    assert (
        AdventureImagePromptOutput(
            scene_tags="x", player_tags="y", identity_tags=None
        ).identity_tags
        == ""
    )
    assert (
        AdventureImagePromptOutput(
            scene_tags="x", player_tags="y", identity_tags=["1girl", "blonde hair"]
        ).identity_tags
        == "1girl, blonde hair"
    )
    overlong = AdventureImagePromptOutput(
        scene_tags="x", player_tags="y", identity_tags="a" * 2000
    )
    assert len(overlong.identity_tags) == 400
    assert (
        AdventureImagePromptOutput(scene_tags="x", player_tags="y").identity_tags == ""
    )


# ---- 改変の代償(reality_cost_enabled) ----


def test_reality_cost_prompts_only_when_enabled() -> None:
    service = AdventureService()
    assert "active_reality_costs" not in service._narrative_system_prompt("ja")
    assert "active_reality_costs" in service._narrative_system_prompt(
        "ja", reality_cost=True
    )
    plain = service._resolution_system_prompt("ja")
    assert "resolved_reality_cost_ids" not in plain
    tracking = service._resolution_system_prompt("ja", reality_cost=True)
    assert '"resolved_reality_cost_ids":[]' in tracking
    assert '"reality_cost":' not in tracking
    due = service._resolution_system_prompt(
        "ja", reality_cost=True, reality_cost_due=True
    )
    assert '"reality_cost":{"text":"...","severity":"minor"}' in due
    assert "costs money to settle" not in due
    romance_due = service._resolution_system_prompt(
        "ja", romance=True, reality_cost=True, reality_cost_due=True
    )
    assert "costs money to settle" in romance_due


def test_build_turn_contexts_marks_alteration_turns_as_reality_cost_due() -> None:
    service = AdventureService()
    run = make_romance_run(turn_count=1)
    run.turns = []
    run.objective = "仲良くなる"
    run.language = "ja"
    state = json.loads(run.state_json)
    state["reality_cost_enabled"] = True
    state["reality_costs"] = [
        {"id": "cost1", "text": "罰金", "amount": 3000, "resolved_turn": None},
        {"id": "cost2", "text": "済んだ噂", "resolved_turn": 1},
    ]

    altered = service._build_turn_contexts(
        run,
        json.loads(json.dumps(state)),
        user_input="現実改変：主人公は豪邸の主である",
        input_kind="free_text",
        gift_id=None,
        epilogue=False,
    )
    assert altered.reality_cost_enabled is True
    assert altered.reality_cost_source == "主人公は豪邸の主である"
    assert altered.turn_context["reality_cost_due"] is True
    assert altered.turn_context["active_reality_costs"] == [
        {"id": "cost1", "text": "罰金", "kind": "bill", "amount": 3000}
    ]
    assert "reality_costs" not in altered.turn_context["state"]
    assert "reality_cost_enabled" not in altered.turn_context["state"]

    talk = service._build_turn_contexts(
        run,
        json.loads(json.dumps(state)),
        user_input="話しかける",
        input_kind="free_text",
        gift_id=None,
        epilogue=False,
    )
    assert talk.reality_cost_source is None
    assert "reality_cost_due" not in talk.turn_context

    # エピローグでは代償を発生させない
    epilogue = service._build_turn_contexts(
        run,
        json.loads(json.dumps(state)),
        user_input="現実改変：主人公は王女である",
        input_kind="free_text",
        gift_id=None,
        epilogue=True,
    )
    assert epilogue.reality_cost_source is None

    state["reality_cost_enabled"] = False
    off = service._build_turn_contexts(
        run,
        json.loads(json.dumps(state)),
        user_input="現実改変：主人公は豪邸の主である",
        input_kind="free_text",
        gift_id=None,
        epilogue=False,
    )
    assert off.reality_cost_enabled is False
    assert "active_reality_costs" not in off.turn_context


def test_rewind_keep_keys_cover_reality_cost_setting_only() -> None:
    assert "reality_cost_enabled" in AdventureService._REWIND_KEEP_KEYS
    assert "reality_costs" not in AdventureService._REWIND_KEEP_KEYS


async def _run_reality_cost_turn(
    service: AdventureService,
    monkeypatch,
    run: SimpleNamespace,
    persisted: SimpleNamespace,
    *,
    resolution,
    romance_resolution: dict,
    reality_cost_source: str | None,
    input_kind: str = "free_text",
    user_input: str = "話す",
) -> list[dict]:
    from gateway.services.adventure_service import _TurnContexts

    def fake_contexts(_run, state, **_kwargs):
        return _TurnContexts(
            turn_context={"player_input": user_input},
            visual_turn_context={"player_input": user_input},
            input_kind=input_kind,
            narration_voice="second_person",
            narration_pronoun="あなた",
            speech_rule="",
            appearance_update_allowed=False,
            template=None,
            template_resolution={},
            romance_sim=state["sim"],
            romance_resolution=romance_resolution,
            appearance_lock="",
            previous_choice_key=(),
            script_names=("美咲", "主人公"),
            reality_cost_enabled=True,
            reality_cost_source=reality_cost_source,
        )

    async def fake_stream(system_prompt, user_prompt, **kwargs):
        yield "美咲「えっ」"

    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        service, "_companion_outfit_options", AsyncMock(return_value=[])
    )
    monkeypatch.setattr(service, "_build_turn_contexts", fake_contexts)
    monkeypatch.setattr(
        "gateway.services.adventure_service.llm_service.generate_feeling_stream",
        fake_stream,
    )
    monkeypatch.setattr(
        service, "_generate_resolution_output", AsyncMock(return_value=resolution)
    )
    monkeypatch.setattr(
        service, "_generate_visual_output", AsyncMock(return_value=_companion_visual())
    )
    monkeypatch.setattr(
        service, "_ensure_romance_background_unlocked", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(
        service, "_generate_partner_portrait_unlocked", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service._image_calls_parallelizable",
        lambda: False,
    )
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        _fake_database(persisted),
    )
    return [
        event
        async for event in service.stream_turn(
            run_id="run-1",
            client_turn_id="c-4",
            user_input=user_input,
            input_kind=input_kind,
            generate_partner_portrait=False,
        )
    ]


def _reality_cost_stream_run(costs: list[dict] | None = None):
    run, persisted = _companion_stream_run()
    state = json.loads(run.state_json)
    state["reality_cost_enabled"] = True
    if costs is not None:
        state["reality_costs"] = costs
        state["reality_cost_next_id"] = len(costs) + 1
    run.state_json = json.dumps(state, ensure_ascii=False)
    persisted.state_json = run.state_json
    return run, persisted


_TALK_RESOLUTION = {
    "kind": "talk",
    "day": 2,
    "slot": "day",
    "next_day": 2,
    "next_slot": "night",
    "total_days": 7,
    "money_delta": 0,
    "affection_delta": 0,
}


@pytest.mark.asyncio
async def test_stream_turn_alteration_creates_bill_and_gates_dating_success(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run, persisted = _reality_cost_stream_run()
    resolution = _romance_resolution(
        start_dating=True,
        reality_cost={
            "text": "交際の噂で大学から呼び出し料が届く",
            "severity": "major",
        },
        # 宣言手番の解決申告は無視される
        resolved_reality_cost_ids=["cost1"],
    )

    events = await _run_reality_cost_turn(
        service,
        monkeypatch,
        run,
        persisted,
        resolution=resolution,
        romance_resolution={**_TALK_RESOLUTION, "kind": "alter"},
        reality_cost_source="美咲と主人公は付き合っている",
        input_kind="reality_alter",
        user_input="現実改変：美咲と主人公は付き合っている",
    )

    turn = _turn_payload(events)
    assert turn["reality_costs_applied"] == [
        {
            "type": "created",
            "id": "cost1",
            "text": "交際の噂で大学から呼び出し料が届く",
            "amount": 6000,
        }
    ]
    assert turn["reality_costs"][0]["resolved_turn"] is None
    # 改変で交際を始めても、未払いの請求が残る限り部分成功に留まる
    assert turn["run_status"] == "partial"
    assert "未解決の代償" in turn["ending_summary"]
    assert persisted.status == "partial"
    saved = json.loads(persisted.state_json)
    assert saved["reality_costs"][0]["source_rule"] == "美咲と主人公は付き合っている"


@pytest.mark.asyncio
async def test_stream_turn_ignores_story_resolution_for_bills_and_clears_record(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run, persisted = _reality_cost_stream_run(
        [
            {
                "id": "cost1",
                "text": "罰金",
                "severity": "minor",
                "amount": 3000,
                "created_turn": 1,
                "resolved_turn": None,
            }
        ]
    )
    state = json.loads(run.state_json)
    state["reality_costs_applied"] = [{"type": "created", "id": "cost1"}]
    run.state_json = json.dumps(state, ensure_ascii=False)
    persisted.state_json = run.state_json

    events = await _run_reality_cost_turn(
        service,
        monkeypatch,
        run,
        persisted,
        resolution=_romance_resolution(resolved_reality_cost_ids=["cost1"]),
        romance_resolution=_TALK_RESOLUTION,
        reality_cost_source=None,
    )

    turn = _turn_payload(events)
    # 請求は物語では解決しない。前手番の発生記録は残さない
    assert turn["reality_costs"][0]["resolved_turn"] is None
    assert turn["reality_costs_applied"] == []
    assert turn["run_status"] == "active"


@pytest.mark.asyncio
async def test_pay_reality_cost_updates_money_without_spending_a_turn(
    monkeypatch,
) -> None:
    service = AdventureService()
    run, persisted = _reality_cost_stream_run(
        [
            {
                "id": "cost1",
                "text": "罰金",
                "severity": "minor",
                "amount": 3000,
                "created_turn": 1,
                "resolved_turn": None,
            }
        ]
    )
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        _fake_database(persisted),
    )
    # 配信形の組み立ては別テストで確かめるため、ここでは state だけを返す
    monkeypatch.setattr(
        service,
        "_serialize_run",
        lambda run, _turns: {
            "turn_count": run.turn_count,
            **json.loads(run.state_json),
        },
    )

    result = await service.pay_reality_cost("run-1", "cost1")

    assert result["reality_costs"][0]["resolution"] == "paid"
    assert result["reality_costs"][0]["resolved_turn"] == 3
    assert result["sim"]["money"] == 2000
    assert result["turn_count"] == 3
    saved = json.loads(persisted.state_json)
    assert saved["sim"]["money"] == 2000

    with pytest.raises(AdventureError) as again:
        await service.pay_reality_cost("run-1", "cost1")
    assert again.value.code == "reality_cost_already_resolved"

    run.status = "partial"
    with pytest.raises(AdventureError) as ended:
        await service.pay_reality_cost("run-1", "cost1")
    assert ended.value.code == "run_completed"


def test_serialize_run_and_turn_expose_reality_costs() -> None:
    service = AdventureService()
    turn = make_serializable_turn(
        {
            "reality_cost_enabled": True,
            "reality_costs": [
                {
                    "id": "cost1",
                    "text": "噂",
                    "severity": "minor",
                    "resolved_turn": None,
                }
            ],
            "reality_costs_applied": [
                {"type": "created", "id": "cost1", "text": "噂", "amount": None}
            ],
        }
    )
    payload = service._serialize_turn(turn)
    assert payload["reality_costs"][0]["text"] == "噂"
    assert payload["reality_costs_applied"][0]["type"] == "created"
    plain = service._serialize_turn(make_serializable_turn({"clues": []}))
    assert "reality_costs" not in plain


@pytest.mark.asyncio
async def test_novelai_turn_leaves_images_for_draw_clicks(
    monkeypatch, tmp_path
) -> None:
    """NovelAI では手番中に描かず、描く順と材料を残して images_pending を送る。"""
    monkeypatch.setattr(adventure_module, "drawing_needs_click", lambda *_args: True)
    service = AdventureService()
    service._images_dir = tmp_path
    run, persisted = _companion_stream_run(stale_status="generated")
    monkeypatch.setattr(
        service, "_romance_background_needs_drawing", AsyncMock(return_value=False)
    )
    partner = AsyncMock()

    events = await _run_companion_turn(
        service,
        monkeypatch,
        run,
        persisted,
        visual=AsyncMock(return_value=_companion_visual(scene_tags="campus, sunset")),
        partner=partner,
    )

    assert events[-1]["event"] == "complete"
    partner.assert_not_awaited()
    pending = [event for event in events if event["event"] == "images_pending"]
    assert [event["data"]["steps"] for event in pending] == [["partner"]]
    saved = json.loads(persisted.state_json)
    assert saved["pending_images"]["steps"] == ["partner"]
    assert saved["pending_images"]["partner_tags"]
    assert saved["pending_images"]["seed"] == saved["image_seed"]
    assert saved["partner_portrait_status"] == "pending"


@pytest.mark.asyncio
async def test_draw_pending_image_draws_one_step_per_call(
    monkeypatch, tmp_path
) -> None:
    service = AdventureService()
    service._images_dir = tmp_path
    run, persisted = _companion_stream_run()
    partner_path = tmp_path / "run-1" / "partner-4-abcd1234.png"
    partner_path.parent.mkdir(parents=True)
    partner_path.write_bytes(b"png")
    state = json.loads(run.state_json)
    state["partner_portrait_path"] = str(partner_path)
    state["pending_images"] = {
        "phase": "turn",
        "turn_number": 4,
        "steps": ["partner", "composite"],
        "drawn": [],
        "prompt": _companion_visual().model_dump(mode="json"),
        "redraw_from_reference": False,
        "worn_items": None,
        "seed": 7,
        "identity": "1boy",
        "partner_identity": "1girl",
        "background": None,
        "partner_tags": "1girl, smile",
    }
    run.state_json = persisted.state_json = json.dumps(state, ensure_ascii=False)
    partner = AsyncMock(return_value=partner_path)
    composite = AsyncMock()
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(service, "_generate_partner_portrait_unlocked", partner)
    monkeypatch.setattr(service, "_generate_image_unlocked", composite)
    monkeypatch.setattr(
        "gateway.services.adventure_service.async_session_factory",
        _fake_database(persisted),
    )

    drawn = await service.draw_pending_image("run-1")

    assert drawn["event"] == "partner_image"
    assert drawn["remaining"] == ["composite"]
    partner.assert_awaited_once()
    assert partner.await_args.kwargs["partner_tags"] == "1girl, smile"
    assert partner.await_args.kwargs["seed_override"] == 7
    composite.assert_not_awaited()
    saved = json.loads(persisted.state_json)
    assert saved["pending_images"]["steps"] == ["composite"]
    assert saved["pending_images"]["drawn"] == ["partner"]
    assert saved["partner_portrait_status"] == "generated"


@pytest.mark.asyncio
async def test_draw_pending_image_without_plan_is_refused(monkeypatch) -> None:
    service = AdventureService()
    run, _persisted = _companion_stream_run()
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))

    with pytest.raises(AdventureError) as caught:
        await service.draw_pending_image("run-1")
    assert caught.value.code == "no_pending_image"
