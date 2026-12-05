"""TSFシナリオを「1 回の操作で NovelAI の文章生成は 1 回まで」にした流れのテスト。

NovelAI だけの構成では、手番は本文と判定を 1 回の生成で受け取り、絵のためのタグは
最初の「絵を描く」で作る。恋愛シミュレーションの開始は、攻略対象の設定と開幕を
別々の操作で作る。送信の回数は novelai_text_attempts で数える(枠の例外は
握りつぶされることが多いため、例外ではなく回数で確かめる)。
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from gateway.consts.adventure_romance import ROMANCE_BACKGROUND_CACHE_MAX
from gateway.databases.models import AdventureRun, AdventureTurn
from gateway.services import adventure_service as adventure_module
from gateway.services import novelai_generation_guard as generation_guard
from gateway.services.adventure_models import (
    AdventureLookChange,
    AdventureResolutionOutput,
)
from gateway.services.adventure_service import (
    PRESETS,
    AdventureError,
    AdventureService,
    _choice_label_key,
    _lean_state_for_llm,
    _salvage_turn_resolution,
    _turn_user_prompt,
    _TurnContexts,
    _unread_scene_material,
)
from gateway.services.llm_json import SECTION_MARKER

NARRATIVE = "君は裏口の扉を押し開け、厨房へ足を踏み入れた。壁には{合言葉}と書かれた紙が貼ってある。"
CHOICES = [
    {"id": "a", "label": "棚を調べる"},
    {"id": "b", "label": "料理人に話しかける"},
    {"id": "c", "label": "廊下へ出る"},
]
RESOLUTION = {
    "choices": CHOICES,
    "discovered_clues": ["裏口の鍵は壊れている"],
    "completed_milestones": [],
    "ending_status": "continue",
    "look_change": {"location": "厨房", "clothing": None, "appearance": None},
}
VISUAL = {
    "visual_state": {
        "location": "厨房",
        "appearance": "開始時の姿",
        "clothing": "黒いスーツ",
        "surroundings": "湯気の立つ鍋が並んでいる",
        "main_characters": [
            {
                "name": "料理人",
                "description": "白衣の男",
                "clothing": "コックコート",
                "action": "鍋をかき混ぜている",
            }
        ],
    },
    "scene_tags": "kitchen, steam",
    "player_tags": "1boy, black suit",
    "npc_tags": ["1man, chef coat"],
    "identity_tags": "1boy, short black hair",
}


def _reply(narrative: str = NARRATIVE, data: dict[str, Any] | None = None) -> str:
    payload = json.dumps(data or RESOLUTION, ensure_ascii=False)
    return f"{narrative}\n{SECTION_MARKER}\n{payload}"


class _Database:
    """run と最新の手番を 1 件ずつ持つ疑似セッション。"""

    def __init__(self, run: SimpleNamespace, turns: list[Any]) -> None:
        self._run = run
        self._turns = turns

    async def __aenter__(self) -> _Database:
        return self

    async def __aexit__(self, *_exc: object) -> None:
        return None

    async def get(self, model: type, record_id: str) -> Any:
        if model is AdventureRun:
            return self._run
        if model is AdventureTurn:
            return next((turn for turn in self._turns if turn.id == record_id), None)
        return None

    async def scalar(self, _statement: object) -> Any:
        return self._turns[-1] if self._turns else None

    def add(self, record: Any) -> None:
        if isinstance(record, AdventureTurn):
            self._turns.append(record)

    async def commit(self) -> None:
        return None

    async def refresh(self, _record: object) -> None:
        return None


def _run(state: dict[str, Any], *, preset: str = "infiltration") -> SimpleNamespace:
    """stream_turn / draw_pending_image を駆動できる最小の run。

    読み込みと保存で同じオブジェクトを使い、保存した state が次の読み込みに出る。
    """
    return SimpleNamespace(
        id="run-1",
        preset=preset,
        status="active",
        language="ja",
        text_model="glm-4-6",
        nsfw_mode=False,
        objective="屋敷の奥の書斎へたどり着く",
        max_turns=8,
        turn_count=0,
        turns=[],
        opening_state_json="{}",
        current_image_path=None,
        portrait_image_path=None,
        initial_image_path=None,
        background_image_path=None,
        ending_title=None,
        ending_summary=None,
        updated_at=None,
        state_json=json.dumps(state, ensure_ascii=False),
    )


def _mission_state() -> dict[str, Any]:
    return {
        "milestones": PRESETS["infiltration"]["milestones"],
        "completed_milestones": [],
        "clues": [],
        "setting": "夜の屋敷",
        "reality_rules": [],
        "appearance_lock": "開始時の姿",
        "identity_tags": "1boy, short black hair",
        "image_seed": 7,
        "enable_composite_scene": True,
        "visual_state": {
            "location": "裏口",
            "appearance": "開始時の姿",
            "clothing": "黒いスーツ",
            "surroundings": "",
            "main_characters": [],
        },
        "choices": [{"id": "x", "label": "裏口から入る"}],
    }


def _service(monkeypatch, run: SimpleNamespace, tmp_path: Path) -> AdventureService:
    service = AdventureService()
    service._images_dir = tmp_path
    turns: list[Any] = []
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    monkeypatch.setattr(
        adventure_module, "async_session_factory", lambda: _Database(run, turns)
    )
    # 画像プロンプトの準備がユーザー設定を読む。DB には接続しない
    monkeypatch.setattr(
        adventure_module.session_store,
        "get_user_settings",
        AsyncMock(return_value={}),
    )
    return service


async def _play_turn(service: AdventureService, **kwargs: Any) -> list[dict[str, Any]]:
    return [
        event
        async for event in service.stream_turn(
            run_id="run-1",
            client_turn_id=kwargs.pop("client_turn_id", "c-1"),
            user_input=kwargs.pop("user_input", "裏口から入る"),
            input_kind="choice",
            **kwargs,
        )
    ]


def _narrative_text(events: list[dict[str, Any]]) -> str:
    return "".join(
        event["data"]["chunk"]
        for event in events
        if event["event"] == "narrative_chunk"
    )


def _turn(events: list[dict[str, Any]]) -> dict[str, Any]:
    return next(event for event in events if event["event"] == "turn")["data"]


@pytest.mark.asyncio
async def test_turn_sends_one_text_and_takes_the_resolution_from_it(
    monkeypatch, tmp_path, novelai_only, novelai_text_attempts
) -> None:
    run = _run(_mission_state())
    service = _service(monkeypatch, run, tmp_path)
    novelai_text_attempts.queue(_reply())

    events = await _play_turn(service)

    assert novelai_text_attempts.attempts == 1
    system, _user = novelai_text_attempts.prompts[0]
    assert SECTION_MARKER in system
    assert "look_change" in system
    # 画面へ流れるのは本文だけ。波かっこを含む本文も削られない
    assert _narrative_text(events).strip() == NARRATIVE
    turn = _turn(events)
    assert turn["narrative"] == NARRATIVE
    assert [choice["label"] for choice in turn["choices"]] == [
        choice["label"] for choice in CHOICES
    ]
    assert [event["event"] for event in events if event["event"] == "error"] == []
    state = json.loads(run.state_json)
    assert state["clues"] == ["裏口の鍵は壊れている"]
    # 場所の変化は判定から受け取り、同行者などは場面を読み取るまで前のまま
    assert state["visual_state"]["location"] == "厨房"
    assert state["visual_state"]["clothing"] == "黒いスーツ"
    assert state["visual_state"]["appearance"] == "開始時の姿"


@pytest.mark.asyncio
async def test_turn_leaves_an_unread_scene_for_the_first_draw_click(
    monkeypatch, tmp_path, novelai_only, novelai_text_attempts
) -> None:
    run = _run(_mission_state())
    service = _service(monkeypatch, run, tmp_path)
    novelai_text_attempts.queue(_reply())

    events = await _play_turn(service)

    pending = [event for event in events if event["event"] == "images_pending"]
    assert [event["data"]["steps"] for event in pending] == [["portrait", "composite"]]
    plan = json.loads(run.state_json)["pending_images"]
    # 絵のためのタグは作らず、場面の読み取りに使う材料だけを残す
    assert plan["prompt"] is None
    assert plan["turn_number"] == 1
    assert plan["scene"]["narratives"] == [NARRATIVE]
    assert plan["scene"]["context"]["player_input"] == "裏口から入る"
    # 手番の記録にも同じ段取りが残る(巻き戻しても「絵を描く」が出る)
    delta = json.loads(_latest_turn(service).state_delta_json)
    assert delta["pending_images"]["prompt"] is None


def _latest_turn(service: AdventureService) -> Any:
    # stream_turn が保存した手番(_Database が持つ)を取り出す
    database = adventure_module.async_session_factory()
    return database._turns[-1]


@pytest.mark.asyncio
async def test_first_draw_click_reads_the_scene_once_and_draws_one_image(
    monkeypatch, tmp_path, novelai_only, novelai_text_attempts
) -> None:
    run = _run(_mission_state())
    service = _service(monkeypatch, run, tmp_path)
    novelai_text_attempts.queue(_reply())
    await _play_turn(service)
    portrait_path = tmp_path / "run-1" / "portrait.png"
    portrait = AsyncMock(return_value=(portrait_path, None))
    composite = AsyncMock(return_value=(tmp_path / "run-1" / "scene.png", None))
    monkeypatch.setattr(service, "_generate_portrait_unlocked", portrait)
    monkeypatch.setattr(service, "_generate_image_unlocked", composite)

    # 1 回目: 場面の読み取り(文章 1 回)と、絵 1 枚
    novelai_text_attempts.reset()
    novelai_text_attempts.queue(json.dumps(VISUAL, ensure_ascii=False))
    first = await service.draw_pending_image("run-1")

    assert novelai_text_attempts.attempts == 1
    _system, user = novelai_text_attempts.prompts[0]
    assert json.loads(user)["narrative"] == NARRATIVE
    assert first["step"] == "portrait"
    assert first["remaining"] == ["composite"]
    portrait.assert_awaited_once()
    composite.assert_not_awaited()
    assert portrait.await_args.kwargs["prompt_override"].scene_tags == "kitchen, steam"
    state = json.loads(run.state_json)
    assert state["visual_state"]["main_characters"][0]["name"] == "料理人"
    plan = state["pending_images"]
    assert plan["prompt"]["player_tags"] == "1boy, black suit"
    assert plan["steps"] == ["composite"]
    assert "scene" not in plan
    # 手番の記録(巻き戻し・フレーム表示)も、読み取った後の値にそろう
    delta = json.loads(_latest_turn(service).state_delta_json)
    assert delta["visual_state"]["main_characters"][0]["name"] == "料理人"
    assert delta["pending_images"]["steps"] == ["composite"]

    # 2 回目以降: 絵だけ
    novelai_text_attempts.reset()
    second = await service.draw_pending_image("run-1")

    assert novelai_text_attempts.attempts == 0
    assert second["step"] == "composite"
    assert second["remaining"] == []
    composite.assert_awaited_once()
    assert json.loads(run.state_json)["pending_images"] is None


@pytest.mark.asyncio
async def test_failed_scene_read_keeps_the_plan_for_another_click(
    monkeypatch, tmp_path, novelai_only, novelai_text_attempts
) -> None:
    run = _run(_mission_state())
    service = _service(monkeypatch, run, tmp_path)
    novelai_text_attempts.queue(_reply())
    await _play_turn(service)
    portrait = AsyncMock()
    monkeypatch.setattr(service, "_generate_portrait_unlocked", portrait)

    novelai_text_attempts.reset()
    novelai_text_attempts.queue("読み取れない出力")
    with pytest.raises(AdventureError):
        await service.draw_pending_image("run-1")

    # やり直しの生成はせず、絵も描かない。段取りは残り、押し直しでもう一度読み取る
    assert novelai_text_attempts.attempts == 1
    portrait.assert_not_awaited()
    plan = json.loads(run.state_json)["pending_images"]
    assert plan["prompt"] is None
    assert plan["steps"] == ["portrait", "composite"]


@pytest.mark.asyncio
async def test_unreadable_data_keeps_the_narrative_and_falls_back_to_default_choices(
    monkeypatch, tmp_path, novelai_only, novelai_text_attempts
) -> None:
    run = _run(_mission_state())
    service = _service(monkeypatch, run, tmp_path)
    novelai_text_attempts.queue(f"{NARRATIVE}\n{SECTION_MARKER}\n" + '{"choices": [')

    events = await _play_turn(service)

    # 修復の生成は送らない(2 回目の生成になるため)
    assert novelai_text_attempts.attempts == 1
    assert _narrative_text(events).strip() == NARRATIVE
    turn = _turn(events)
    assert turn["narrative"] == NARRATIVE
    assert len(turn["choices"]) == 3
    errors = [event["data"] for event in events if event["event"] == "error"]
    assert [error["phase"] for error in errors] == ["clue_check"]
    assert events[-1]["event"] == "complete"
    # 絵はまだ描いていないだけで、失敗ではない(「立ち絵の生成に失敗」と出さない)
    assert turn["image_status"] == "not_requested"
    assert turn["portrait_status"] == "not_requested"
    # 見た目は前の手番のまま
    assert json.loads(run.state_json)["visual_state"]["location"] == "裏口"


# 選択肢の配列の中だけが壊れた出力。どちらも glm-4.6 の形式確認で実際に出た崩れ方
_BROKEN_SEPARATOR = (
    '[{"id":"1","label":"棚を調べる"},{"id":"2","label":"料理人に話しかける"},'
    '{"id":"3":"label":"廊下へ出る"}]'
)
_BROKEN_QUOTE = (
    '[{"id":"1","label":"棚を調べる"},{"id":"2","label：「料理人に話しかける」},'
    '{"id":"3","label":"廊下へ出る"}]'
)
_REST_OF_RESOLUTION = (
    '"discovered_clues":["裏口の鍵は壊れている"],"completed_milestones":[],'
    '"ending_status":"continue",'
    '"look_change":{"location":"厨房","clothing":null,"appearance":null}'
)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("broken_choices", "expected_labels"),
    [
        (
            _BROKEN_SEPARATOR,
            ["棚を調べる", "料理人に話しかける", "周囲を詳しく観察する"],
        ),
        (
            _BROKEN_QUOTE,
            ["棚を調べる", "周囲を詳しく観察する", "近くの人物に話しかける"],
        ),
    ],
)
async def test_broken_choices_array_does_not_discard_the_rest_of_the_resolution(
    monkeypatch,
    tmp_path,
    novelai_only,
    novelai_text_attempts,
    broken_choices: str,
    expected_labels: list[str],
) -> None:
    run = _run(_mission_state())
    service = _service(monkeypatch, run, tmp_path)
    novelai_text_attempts.queue(
        f"{NARRATIVE}\n{SECTION_MARKER}\n"
        + '{"choices":'
        + broken_choices
        + ","
        + _REST_OF_RESOLUTION
        + "}"
    )

    events = await _play_turn(service)

    assert novelai_text_attempts.attempts == 1
    turn = _turn(events)
    assert turn["narrative"] == NARRATIVE
    # 壊れる前に書かれた選択肢は残り、足りない分だけ既定の選択肢になる
    assert [choice["label"] for choice in turn["choices"]] == expected_labels
    assert [event["event"] for event in events if event["event"] == "error"] == []
    # 手掛かりと場所の変化は捨てない
    state = json.loads(run.state_json)
    assert state["clues"] == ["裏口の鍵は壊れている"]
    assert state["visual_state"]["location"] == "厨房"


def test_resolution_salvage_only_covers_a_broken_choices_array() -> None:
    def salvage(raw: str) -> AdventureResolutionOutput | None:
        return _salvage_turn_resolution(
            AdventureResolutionOutput, raw, language="ja", context={"language": "ja"}
        )

    salvaged = salvage(
        '{"choices":' + _BROKEN_SEPARATOR + "," + _REST_OF_RESOLUTION + "}"
    )
    assert salvaged is not None
    assert salvaged.discovered_clues == ["裏口の鍵は壊れている"]
    assert salvaged.look_change is not None
    assert salvaged.look_change.location == "厨房"
    assert len(salvaged.choices) == 3

    # 選択肢の配列の外が壊れている・配列が閉じていない・配列が無いときは救わない
    outside = '{"choices":[],"discovered_clues":["a" "b"],"ending_status":"continue"}'
    assert salvage(outside) is None
    assert salvage('{"choices": [{"id":"1","label":"棚を調べる"}') is None
    assert salvage('{"discovered_clues": []}') is None
    assert salvage("") is None


def test_single_call_turn_repeats_the_output_format_after_the_context() -> None:
    context = {"player_input": "裏口から入る", "state": {"turn": 1}}

    assert json.loads(_turn_user_prompt(context, single_call=False)) == context

    single = json.loads(_turn_user_prompt(context, single_call=True))
    # 入力の最後に置く(途中だと本文だけで終わる出力が増える)
    assert list(single)[-1] == "required_output"
    assert SECTION_MARKER in single["required_output"]
    assert {key: single[key] for key in context} == context
    assert "required_output" not in context


@pytest.mark.usefixtures("previous_behavior_available")
@pytest.mark.asyncio
async def test_previous_behavior_keeps_separate_calls(
    monkeypatch, tmp_path, novelai_only, novelai_text_attempts
) -> None:
    """「NovelAI でも以前の動きを使う」が ON なら、本文・判定・絵の状態を別々に作る。"""
    generation_guard.set_novelai_auto_generation(True)
    run = _run(_mission_state())
    service = _service(monkeypatch, run, tmp_path)
    monkeypatch.setattr(
        service,
        "_generate_portrait_unlocked",
        AsyncMock(return_value=(tmp_path / "p.png", None)),
    )
    monkeypatch.setattr(
        service,
        "_generate_image_unlocked",
        AsyncMock(return_value=(tmp_path / "s.png", None)),
    )
    novelai_text_attempts.default_reply = json.dumps(
        {**RESOLUTION, **VISUAL}, ensure_ascii=False
    )
    novelai_text_attempts.queue(NARRATIVE)

    events = await _play_turn(service)

    assert novelai_text_attempts.attempts == 3
    system, _user = novelai_text_attempts.prompts[0]
    assert SECTION_MARKER not in system
    assert _narrative_text(events) == NARRATIVE
    assert json.loads(run.state_json)["pending_images"] is None


def _contexts(**overrides: Any) -> _TurnContexts:
    values: dict[str, Any] = {
        "turn_context": {"player_input": "着替える"},
        "visual_turn_context": {
            "player_input": "着替える",
            "reality_rules": ["人は猫になる"],
            "reality_rule_declared_this_turn": None,
        },
        "input_kind": "choice",
        "narration_voice": "second_person",
        "narration_pronoun": "あなた",
        "speech_rule": "",
        "appearance_update_allowed": False,
        "template": None,
        "template_resolution": {},
        "romance_sim": None,
        "romance_resolution": None,
        "appearance_lock": "開始時の姿",
        "previous_choice_key": (),
    }
    values.update(overrides)
    return _TurnContexts(**values)


def _look(**values: Any) -> AdventureLookChange:
    return AdventureLookChange.model_validate(values)


def test_look_change_follows_the_turn_rules() -> None:
    service = AdventureService()
    run = _run(_mission_state())

    # 外見は、外見が変わり得る手番でなければ受け付けない
    state = _mission_state()
    visual = service._visual_state_from_look_change(
        run,
        state,
        _contexts(),
        look_change=_look(
            location="書斎", clothing="メイド服", appearance="長い金髪の少女"
        ),
        explicit_clothing=None,
    )
    assert visual.location == "書斎"
    assert visual.clothing == "メイド服"
    assert visual.appearance == "開始時の姿"
    assert state["appearance_lock"] == "開始時の姿"

    # 外見が変わり得る手番(現実改変など)では、新しい外見を以後の基準にする
    state = _mission_state()
    visual = service._visual_state_from_look_change(
        run,
        state,
        _contexts(appearance_update_allowed=True),
        look_change=_look(appearance="長い金髪の少女"),
        explicit_clothing=None,
    )
    assert visual.appearance == "長い金髪の少女"
    assert state["appearance_lock"] == "長い金髪の少女"

    # 入力から検出した明示的な着替えは、判定の値より優先する
    visual = service._visual_state_from_look_change(
        run,
        _mission_state(),
        _contexts(),
        look_change=_look(clothing="ドレス"),
        explicit_clothing="紺のブレザー",
    )
    assert visual.clothing == "紺のブレザー"

    # 判定を読めなかった手番は、前の見た目のまま
    visual = service._visual_state_from_look_change(
        run, _mission_state(), _contexts(), look_change=None, explicit_clothing=None
    )
    assert visual.location == "裏口"
    assert visual.clothing == "黒いスーツ"


def test_look_change_ignores_values_that_mean_no_change() -> None:
    resolution = AdventureResolutionOutput.model_validate(
        {
            "choices": CHOICES,
            "look_change": {"location": " ", "clothing": "null", "appearance": 3},
        },
        context={"fallback_choices": CHOICES, "language": "ja"},
    )
    assert resolution.look_change == AdventureLookChange()
    # 形の崩れた look_change は判定全体を失敗にしない
    broken = AdventureResolutionOutput.model_validate(
        {"choices": CHOICES, "look_change": "厨房"},
        context={"fallback_choices": CHOICES, "language": "ja"},
    )
    assert broken.look_change is None


def test_skipped_turns_are_read_together_at_the_next_draw() -> None:
    first = _unread_scene_material(
        None,
        narrative="一つ目の本文",
        contexts=_contexts(
            appearance_update_allowed=True,
            visual_turn_context={
                "player_input": "現実改変：僕は女の子になる",
                "reality_rule_declared_this_turn": "僕は女の子になる",
            },
        ),
        explicit_clothing=None,
        redraw_from_reference=True,
        generate_portrait=True,
        generate_partner_portrait=True,
    )
    previous_plan = {"phase": "turn", "prompt": None, "scene": first}

    second = _unread_scene_material(
        previous_plan,
        narrative="二つ目の本文",
        contexts=_contexts(),
        explicit_clothing=None,
        redraw_from_reference=False,
        generate_portrait=True,
        generate_partner_portrait=True,
    )

    # 描かずに進めた手番の本文・外見の変化・宣言を持ち越す
    assert second["narratives"] == ["一つ目の本文", "二つ目の本文"]
    assert second["appearance_update_allowed"] is True
    assert second["redraw_from_reference"] is True
    assert second["context"]["reality_rule_declared_this_turn"] == "僕は女の子になる"
    assert second["context"]["player_input"] == "着替える"

    # 読み取り済み(タグのある)段取りからは持ち越さない
    read_plan = {"phase": "turn", "prompt": {"scene_tags": "x"}, "scene": first}
    fresh = _unread_scene_material(
        read_plan,
        narrative="三つ目の本文",
        contexts=_contexts(),
        explicit_clothing=None,
        redraw_from_reference=False,
        generate_portrait=True,
        generate_partner_portrait=True,
    )
    assert fresh["narratives"] == ["三つ目の本文"]
    assert fresh["appearance_update_allowed"] is False


def test_pending_plans_are_not_sent_to_the_story_model() -> None:
    lean = _lean_state_for_llm(
        {
            "clues": ["a"],
            "pending_images": {"scene": {"narratives": ["長い本文"]}},
            "opening_pending": {"prompt": "{}"},
        }
    )
    assert lean == {"clues": ["a"]}


def _romance_state(**overrides: Any) -> dict[str, Any]:
    state = _mission_state()
    state.update(
        milestones=PRESETS["romance"]["milestones"],
        sim={
            "total_days": 7,
            "affection": 10,
            "money": 5000,
            "partner_name": "美咲",
            "partner_appearance": "1girl, long brown hair",
            "player_name": "ユウ",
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
        enable_composite_scene=False,
    )
    state.update(overrides)
    return state


OPENING_REQUEST = {
    "prompt": json.dumps({"task": "Create the opening scene for this adventure."}),
    "language": "ja",
    "text_model": "glm-4-6",
    "narration_voice": "second_person",
    "narration_pronoun": "あなた",
    "speech_rule": "",
    "romance": True,
    "script_names": None,
    "fallback_appearance": "1boy, short black hair",
    "appearance": "1boy, short black hair",
    "clothing": "school uniform",
    "visual_style": None,
}
OPENING = {
    "narrative": "春の風が吹く校門で、美咲が手を振った。",
    "choices": [
        {"id": "a", "label": "手を振り返す"},
        {"id": "b", "label": "駆け寄る"},
        {"id": "c", "label": "様子を見る"},
    ],
    "visual_state": {
        "location": "校門",
        "appearance": "別の姿",
        "clothing": "別の服",
        "surroundings": "桜並木",
        "main_characters": [
            {
                "name": "美咲",
                "description": "笑顔",
                "clothing": "制服",
                "action": "手を振る",
            }
        ],
    },
    "ending_status": "continue",
}


def _pending_romance_run() -> SimpleNamespace:
    state = _romance_state(
        opening_pending=dict(OPENING_REQUEST),
        opening_narrative="",
        choices=[],
        visual_state={
            "location": "",
            "appearance": "1boy, short black hair",
            "clothing": "school uniform",
            "surroundings": "",
            "main_characters": [],
        },
    )
    return _run(state, preset="romance")


@pytest.mark.asyncio
async def test_romance_story_starts_with_its_own_click(
    monkeypatch, tmp_path, novelai_only, novelai_text_attempts
) -> None:
    run = _pending_romance_run()
    service = _service(monkeypatch, run, tmp_path)
    monkeypatch.setattr(service, "get_run", AsyncMock(return_value={"id": "run-1"}))

    # 開幕を作るまでは手番を受け付けない
    with pytest.raises(AdventureError) as caught:
        await _play_turn(service)
    assert caught.value.code == "opening_pending"
    assert novelai_text_attempts.attempts == 0

    novelai_text_attempts.queue(json.dumps(OPENING, ensure_ascii=False))
    await service.start_opening("run-1")

    # 開幕の生成 1 回だけ。絵のためのタグは最初の「絵を描く」で作る
    assert novelai_text_attempts.attempts == 1
    state = json.loads(run.state_json)
    assert "opening_pending" not in state
    assert state["opening_narrative"] == OPENING["narrative"]
    assert [choice["label"] for choice in state["choices"]] == [
        "手を振り返す",
        "駆け寄る",
        "様子を見る",
    ]
    # 主人公の外見と服装は、設定のときに決めた値で上書きする
    assert state["visual_state"]["location"] == "校門"
    assert state["visual_state"]["appearance"] == "1boy, short black hair"
    assert state["visual_state"]["clothing"] == "school uniform"
    plan = state["pending_images"]
    assert plan["phase"] == "opening"
    assert plan["prompt"] is None
    assert plan["steps"] == ["background", "portrait", "partner"]

    with pytest.raises(AdventureError) as caught:
        await service.start_opening("run-1")
    assert caught.value.code == "opening_not_pending"


@pytest.mark.asyncio
async def test_failed_opening_can_be_started_again(
    monkeypatch, tmp_path, novelai_only, novelai_text_attempts
) -> None:
    run = _pending_romance_run()
    service = _service(monkeypatch, run, tmp_path)
    novelai_text_attempts.queue("読み取れない出力")

    with pytest.raises(AdventureError) as caught:
        await service.start_opening("run-1")

    assert caught.value.code == "invalid_model_output"
    assert novelai_text_attempts.attempts == 1
    assert "opening_pending" in json.loads(run.state_json)


@pytest.mark.asyncio
async def test_opening_draw_click_makes_the_tags_once(
    monkeypatch, tmp_path, novelai_only, novelai_text_attempts
) -> None:
    state = _mission_state()
    state["pending_images"] = {
        "phase": "opening",
        "turn_number": 0,
        "steps": ["background", "portrait", "composite"],
        "drawn": [],
        "prompt": None,
        "redraw_from_reference": True,
        "worn_items": None,
        "seed": 7,
        "identity": None,
        "partner_identity": None,
        "background": {
            "scene_tags": "",
            "location": "裏口",
            "slot": None,
            "companion": False,
        },
        "partner_tags": "",
    }
    run = _run(state)
    service = _service(monkeypatch, run, tmp_path)
    background_path = tmp_path / "run-1" / "background.png"
    background = AsyncMock(return_value=background_path)
    portrait = AsyncMock(return_value=(tmp_path / "run-1" / "portrait.png", None))
    monkeypatch.setattr(service, "_generate_background_image_unlocked", background)
    monkeypatch.setattr(service, "_generate_portrait_unlocked", portrait)
    novelai_text_attempts.queue(
        json.dumps(
            {
                "scene_tags": "mansion back door, night",
                "player_tags": "1boy, black suit",
                "npc_tags": [],
                "identity_tags": "1boy, short black hair",
            }
        )
    )

    first = await service.draw_pending_image("run-1")

    assert novelai_text_attempts.attempts == 1
    assert first["step"] == "background"
    assert first["remaining"] == ["portrait", "composite"]
    background.assert_awaited_once()
    assert "mansion back door" in background.await_args.kwargs["scene_tags"]
    portrait.assert_not_awaited()
    plan = json.loads(run.state_json)["pending_images"]
    assert plan["prompt"]["player_tags"] == "1boy, black suit"

    novelai_text_attempts.reset()
    second = await service.draw_pending_image("run-1")

    assert novelai_text_attempts.attempts == 0
    assert second["step"] == "portrait"
    portrait.assert_awaited_once()


def _create_run_service(monkeypatch, tmp_path: Path) -> tuple[AdventureService, dict]:
    service = AdventureService()
    snapshot = {"appearance": "1girl, long brown hair", "clothing": "sailor uniform"}
    monkeypatch.setattr(
        service,
        "_build_snapshot",
        AsyncMock(return_value=(snapshot, tmp_path / "p.png", "1girl", False)),
    )
    monkeypatch.setattr(
        adventure_module.session_store,
        "get_user_settings",
        AsyncMock(return_value={}),
    )
    monkeypatch.setattr(
        service, "_copy_opening_images", lambda *args: (tmp_path / "i.png", None)
    )
    captured: dict[str, Any] = {}

    def build_state(*args: Any, **kwargs: Any) -> dict[str, Any]:
        captured["opening"] = args[3]
        captured["pending_clothing"] = kwargs["pending_clothing"]
        return {}

    async def persist(*_args: Any, **kwargs: Any) -> None:
        captured["state"] = kwargs["state"]

    monkeypatch.setattr(service, "_build_initial_state", build_state)
    monkeypatch.setattr(service, "_persist_new_run", persist)
    monkeypatch.setattr(service, "get_run", AsyncMock(return_value={"id": "r"}))
    captured["director"] = AsyncMock(
        return_value=SimpleNamespace(
            visual_state=SimpleNamespace(appearance="", clothing="")
        )
    )
    captured["plan"] = AsyncMock()
    captured["draw"] = AsyncMock()
    monkeypatch.setattr(service, "_generate_director_output", captured["director"])
    monkeypatch.setattr(service, "_plan_opening_visuals", captured["plan"])
    monkeypatch.setattr(service, "_generate_opening_visuals", captured["draw"])
    return service, captured


@pytest.mark.asyncio
async def test_romance_creation_only_designs_the_partner(
    monkeypatch, tmp_path, novelai_only
) -> None:
    service, captured = _create_run_service(monkeypatch, tmp_path)
    romance = SimpleNamespace(
        setup=SimpleNamespace(
            partner_name="美咲",
            partner_profile="面倒見のいい先輩",
            relationship_origin="同じ部活",
            job_name="カフェ",
        ),
        partner_appearance="1girl, long brown hair",
        partner_image=None,
        partner_speech_style="",
        partner_sample_lines="",
        player_name="ユウ",
        player_ref="char1",
        player_appearance="1boy, short black hair",
        player_image=tmp_path / "player.png",
        player_clothing="school uniform",
        player_persona=None,
    )
    setup = AsyncMock(return_value=romance)
    monkeypatch.setattr(service, "_setup_romance", setup)

    await service.create_run(
        source_session_id="sess", source_history_id="hist", preset="romance"
    )

    # 攻略対象の設定だけを作り、開幕と絵の段取りは「物語を始める」へ回す
    setup.assert_awaited_once()
    captured["director"].assert_not_awaited()
    captured["plan"].assert_not_awaited()
    captured["draw"].assert_not_awaited()
    assert captured["opening"] is None
    assert captured["pending_clothing"] == "school uniform"
    request = captured["state"]["opening_pending"]
    # あとから同じ材料で生成できるよう、JSON にできる値だけを保存する
    assert json.loads(json.dumps(request, ensure_ascii=False)) == request
    prompt = json.loads(request["prompt"])
    assert prompt["romance_setup"]["partner_name"] == "美咲"
    assert request["appearance"] == "1boy, short black hair"
    assert request["clothing"] == "school uniform"


@pytest.mark.asyncio
async def test_other_presets_create_the_opening_and_defer_the_tags(
    monkeypatch, tmp_path, novelai_only
) -> None:
    service, captured = _create_run_service(monkeypatch, tmp_path)

    await service.create_run(
        source_session_id="sess", source_history_id="hist", preset="disguise"
    )

    captured["director"].assert_awaited_once()
    assert captured["opening"] is not None
    assert "opening_pending" not in captured["state"]
    captured["plan"].assert_awaited_once()
    assert captured["plan"].await_args.kwargs == {"defer_prompt": True}
    captured["draw"].assert_not_awaited()


@pytest.mark.usefixtures("previous_behavior_available")
@pytest.mark.asyncio
async def test_choice_regeneration_is_tried_once(
    monkeypatch, novelai_only, novelai_text_attempts
) -> None:
    service = AdventureService()
    run = _run(_mission_state())
    previous = _choice_label_key(CHOICES)
    novelai_text_attempts.default_reply = json.dumps(
        {"choices": CHOICES}, ensure_ascii=False
    )

    async def regenerate() -> list[dict[str, str]]:
        return await service._generate_fresh_choices(
            narrative=NARRATIVE,
            turn_context={"player_input": ""},
            run=run,
            narration_voice="second_person",
            narration_pronoun="あなた",
            previous_choice_key=previous,
        )

    # 同じ 3 択が返っても引き直さない(引き直しは 2 回目の生成になる)
    choices = await regenerate()
    assert novelai_text_attempts.attempts == 1
    assert _choice_label_key(choices) == previous

    generation_guard.set_novelai_auto_generation(True)
    novelai_text_attempts.reset()
    await regenerate()
    assert novelai_text_attempts.attempts == 2


@pytest.mark.asyncio
async def test_background_without_its_file_is_planned_as_a_drawing(
    monkeypatch, tmp_path
) -> None:
    """絵の無い描き置きは描き直しになる。上限に達していても「描く」ほうに数える。"""
    service = AdventureService()
    service._images_dir = tmp_path
    cache = {f"place{index}|day": f"bg{index}.png" for index in range(20)}
    cache = dict(list(cache.items())[:ROMANCE_BACKGROUND_CACHE_MAX])
    run = SimpleNamespace(state_json=json.dumps({"background_cache": cache}))
    monkeypatch.setattr(service, "get_run_orm", AsyncMock(return_value=run))
    stale_location = next(iter(cache)).split("|")[0]

    assert (
        await service._romance_background_needs_drawing(
            "run-1", location=stale_location, slot="day"
        )
        is True
    )
    # 上限に達していて描き置きも無い場所は、描かない
    assert (
        await service._romance_background_needs_drawing(
            "run-1", location="unknown place", slot="day"
        )
        is False
    )
