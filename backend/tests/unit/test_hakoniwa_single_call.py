"""箱庭を「1 回の操作で NovelAI の文章生成は 1 回まで」にした流れのテスト。

NovelAI だけの構成で、各操作(1日進める・掟の切り替え・変身・改変・会話・指示した
出来事・おまかせの住民)が送る文章の回数を novelai_text_attempts で数える。
画像の生成は小さな PNG を返す偽物にする。制限の無い構成で従来の流れのままなことは、
test_hakoniwa_router.py と、このファイルの最後のテストで確かめる。
"""

from __future__ import annotations

import json
import random
from io import BytesIO
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from gateway.databases.models import User
from gateway.routes.hakoniwa_router import router
from gateway.services import aux_text_routing, providers
from gateway.services import hakoniwa_generation as gen_module
from gateway.services import hakoniwa_logic as logic
from gateway.services import hakoniwa_service as service_module
from gateway.services.hakoniwa_prompts import DayEventPlan
from gateway.services.llm_json import SECTION_MARKER
from gateway.services.session import DEFAULT_USER_ID
from gateway.settings.config import settings

AOI = "高瀬 葵"
REN = "苑田 蓮"
TAGS = "1girl, brown hair, maid outfit"


def _png() -> bytes:
    buffer = BytesIO()
    Image.new("RGBA", (4, 4), (255, 0, 0, 255)).save(buffer, format="PNG")
    return buffer.getvalue()


def _event(names: list[str], title: str = "朝の食卓") -> dict[str, Any]:
    return {
        "title": title,
        "narration": "朝の光が差す食卓で、ふたりは並んで湯気の立つ味噌汁を飲んだ。",
        "lines": [{"speaker": name, "text": f"{title}だね。"} for name in names],
        "participants": names,
        "mood_delta": dict.fromkeys(names, 3),
        "affinity_delta": 2,
    }


def _events_json(*events: dict[str, Any]) -> str:
    return json.dumps({"events": list(events)}, ensure_ascii=False)


@pytest.fixture
def drawn(monkeypatch) -> list[str]:
    """描いた絵のタグ(描いた枚数を数える)。"""
    images: list[str] = []

    async def fake_avatar(tags, *, image_model, nsfw_mode, reference_bytes=None):
        images.append(tags)
        return _png()

    monkeypatch.setattr(service_module, "generate_avatar_bytes", fake_avatar)
    return images


@pytest.fixture
def client(
    isolated_db, monkeypatch, tmp_path, drawn, novelai_only, novelai_text_attempts
) -> TestClient:
    """NovelAI だけの構成の箱庭。文章は novelai_text_attempts が返す。"""
    monkeypatch.setattr(settings, "tavily_api_key", "")
    with isolated_db.sync_factory() as db:
        db.add(User(id=DEFAULT_USER_ID))
        db.commit()
    monkeypatch.setattr(settings, "history_images_dir", tmp_path / "history_images")
    app = FastAPI()
    app.include_router(router, prefix="/api")
    return TestClient(app)


def _create(client: TestClient, presets=("aoi", "ren"), **extra) -> dict:
    response = client.post(
        "/api/hakoniwa/worlds",
        json={"name": "星屑荘", "preset_ids": list(presets), "language": "ja", **extra},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _fixed_groups(monkeypatch, *groups: tuple[str, ...]) -> None:
    """その日の主役の組を固定する(生成の代役が返す名前と合わせるため)。"""

    def choose(state, _rng, count=3):
        by_id = {resident["id"]: resident for resident in state["residents"]}
        return [tuple(by_id[pid] for pid in group) for group in groups]

    monkeypatch.setattr(logic, "choose_groups", choose)


# --- 1日進める ---


def test_advance_day_sends_one_text_for_all_events(
    client: TestClient, novelai_text_attempts, monkeypatch
) -> None:
    _fixed_groups(monkeypatch, ("aoi", "ren"), ("aoi",), ("ren",))
    world = _create(client)
    novelai_text_attempts.queue(
        _events_json(
            _event([AOI, REN], "朝の食卓"),
            _event([AOI], "ひとりの午後"),
            _event([REN], "夜の散歩"),
        )
    )

    body = client.post(
        f"/api/hakoniwa/worlds/{world['id']}/day", json={"language": "ja"}
    ).json()

    assert novelai_text_attempts.attempts == 1
    assert [event["title"] for event in body["new_events"]] == [
        "朝の食卓",
        "ひとりの午後",
        "夜の散歩",
    ]
    assert all(event["source"] == "llm" for event in body["new_events"])
    assert body["world"]["day"] == 2
    # 割り当ては番号つきで 1 回のプロンプトに入る(世界の説明は 1 度だけ)
    system, user = novelai_text_attempts.prompts[0]
    assert '{"events": [event 1, event 2, ...]}' in system
    assert user.count("Residents:\n") == 1
    assert "Assignment 1\n" in user and "Assignment 3\n" in user
    assert user.rstrip().endswith("in the order of the assignments.")


def test_advance_day_fills_missing_events_with_templates(
    client: TestClient, novelai_text_attempts, monkeypatch
) -> None:
    _fixed_groups(monkeypatch, ("aoi", "ren"), ("aoi",), ("ren",))
    world = _create(client)
    # 2 件目の話し手が主役でない(検証に落ちる)。3 件目は書かれていない
    broken = _event([AOI], "ひとりの午後")
    broken["lines"] = [{"speaker": "知らない人", "text": "こんにちは"}]
    novelai_text_attempts.queue(_events_json(_event([AOI, REN]), broken))

    body = client.post(
        f"/api/hakoniwa/worlds/{world['id']}/day", json={"language": "ja"}
    ).json()

    # やり直しも修復も送らない
    assert novelai_text_attempts.attempts == 1
    assert [event["source"] for event in body["new_events"]] == [
        "llm",
        "template",
        "template",
    ]


def test_advance_day_survives_an_unreadable_reply(
    client: TestClient, novelai_text_attempts
) -> None:
    world = _create(client)
    novelai_text_attempts.queue("今日は何も思いつきませんでした。")

    body = client.post(
        f"/api/hakoniwa/worlds/{world['id']}/day", json={"language": "ja"}
    ).json()

    assert novelai_text_attempts.attempts == 1
    assert len(body["new_events"]) == 3
    assert all(event["source"] == "template" for event in body["new_events"])


def test_advance_day_stays_one_text_when_aux_moved(
    client: TestClient, novelai_text_attempts, monkeypatch
) -> None:
    """補助を別のプロバイダーへ移しても、本文が NovelAI なら 1 日は 1 回でまとめる。"""
    monkeypatch.setattr(providers.settings, "openrouter_api_key", "test-key")
    aux_text_routing.set_aux_text_provider("openrouter")
    world = _create(client)

    client.post(f"/api/hakoniwa/worlds/{world['id']}/day", json={"language": "ja"})

    assert novelai_text_attempts.attempts == 1


@pytest.mark.asyncio
async def test_day_events_match_groups_even_when_reordered(monkeypatch) -> None:
    state = logic.new_world_state(
        [logic.preset_resident("aoi"), logic.preset_resident("ren")]
    )
    aoi, ren = state["residents"]
    plans = [
        DayEventPlan(group=(aoi,), area_id="living"),
        DayEventPlan(group=(aoi, ren), area_id="living"),
    ]

    async def fake(system, user, *, novelai_model, max_tokens=1400):
        # 割り当てと逆の順で書かれ、最後は途中で切れている
        return (
            _events_json(_event([AOI, REN], "ふたりの朝"), _event([AOI], "ひとり"))[:-2]
            + ', {"title": "切れた'
        )

    monkeypatch.setattr(gen_module, "_generate_text", fake)

    events = await gen_module.generate_day_events(
        state, plans, "ja", random.Random(0), novelai_model=None, nsfw=False
    )

    assert [event["title"] for event in events] == ["ひとり", "ふたりの朝"]
    assert events[0]["participants"] == ["aoi"]
    assert events[1]["participants"] == ["aoi", "ren"]


# --- 対面 ---


def test_rule_toggle_does_not_write_the_confrontation(
    client: TestClient, novelai_text_attempts
) -> None:
    world = _create(client, ("aoi", "ren", "ritsu"), player_presence="hidden")
    wid = world["id"]

    body: dict[str, Any] = {}
    for index in range(10):
        body = client.put(
            f"/api/hakoniwa/worlds/{wid}/rules/dress",
            json={"active": index % 2 == 0, "language": "ja"},
        ).json()
        assert body["new_events"] == []

    # 掟の切り替えでは文章を生成せず、到達点に達した状態だけが残る
    assert novelai_text_attempts.attempts == 0
    assert body["world"]["dissonance"]["confrontation_pending"] is True
    assert body["world"]["dissonance"]["acknowledged"] is False

    confronted = client.post(
        f"/api/hakoniwa/worlds/{wid}/confrontation", json={"language": "ja"}
    )

    assert confronted.status_code == 200, confronted.text
    assert novelai_text_attempts.attempts == 1
    result = confronted.json()
    assert result["new_events"][0]["kind"] == "confrontation"
    assert result["world"]["dissonance"]["acknowledged"] is True
    assert result["world"]["dissonance"]["confrontation_pending"] is False

    again = client.post(
        f"/api/hakoniwa/worlds/{wid}/confrontation", json={"language": "ja"}
    )
    assert again.status_code == 400
    assert again.json()["detail"]["code"] == "no_confrontation"
    assert novelai_text_attempts.attempts == 1


# --- 変身・改変 ---


def test_transform_draws_first_and_reacts_on_the_second_click(
    client: TestClient, novelai_text_attempts, drawn
) -> None:
    world = _create(client)
    wid = world["id"]
    novelai_text_attempts.queue(TAGS)

    body = client.post(
        f"/api/hakoniwa/worlds/{wid}/residents/aoi/transform",
        json={"instruction": "メイド服", "language": "ja"},
    ).json()

    # 1 回目の操作: タグづくりの 1 回と絵 1 枚。出来事の記録は生成しない
    assert novelai_text_attempts.attempts == 1
    assert len(drawn) == 1
    assert [event["kind"] for event in body["new_events"]] == ["transform"]
    pending = body["world"]["pending_reactions"]
    assert [(item["resident_id"], item["kind"]) for item in pending] == [
        ("aoi", "transform")
    ]
    assert pending[0]["change_text"] == "メイド服"

    novelai_text_attempts.reset()
    reaction = _event([AOI], "鏡の前で")
    reaction["affinity_delta"] = 0
    novelai_text_attempts.queue(json.dumps(reaction, ensure_ascii=False))
    url = f"/api/hakoniwa/worlds/{wid}/reactions/{pending[0]['id']}"
    reacted = client.post(url, json={"language": "ja"})

    # 2 回目の操作: 反応の 1 回。絵は描かない
    assert reacted.status_code == 200, reacted.text
    assert novelai_text_attempts.attempts == 1
    assert len(drawn) == 1
    result = reacted.json()
    assert result["new_events"][0]["title"] == "鏡の前で"
    assert result["world"]["pending_reactions"] == []
    assert result["history"] is None

    gone = client.post(url, json={"language": "ja"})
    assert gone.status_code == 404
    assert gone.json()["detail"]["code"] == "reaction_not_found"
    assert novelai_text_attempts.attempts == 1


def test_unseen_reaction_is_dropped_when_the_day_advances(
    client: TestClient, novelai_text_attempts
) -> None:
    world = _create(client)
    wid = world["id"]
    novelai_text_attempts.queue(TAGS)
    body = client.post(
        f"/api/hakoniwa/worlds/{wid}/residents/aoi/transform",
        json={"instruction": "メイド服", "language": "ja"},
    ).json()
    assert len(body["world"]["pending_reactions"]) == 1

    advanced = client.post(
        f"/api/hakoniwa/worlds/{wid}/day", json={"language": "ja"}
    ).json()

    assert advanced["world"]["pending_reactions"] == []


def test_reality_without_a_new_look_reacts_in_one_click(
    client: TestClient, novelai_text_attempts, drawn
) -> None:
    world = _create(client)
    wid = world["id"]
    novelai_text_attempts.queue(
        json.dumps(_event([AOI, REN], "いつもの朝"), ensure_ascii=False)
    )

    body = client.post(
        f"/api/hakoniwa/worlds/{wid}/residents/aoi/realities",
        json={"instruction": "猫の耳がある", "change_look": False, "language": "ja"},
    ).json()

    assert novelai_text_attempts.attempts == 1
    assert drawn == []
    assert [event["kind"] for event in body["new_events"]] == ["reality"]
    assert body["world"]["pending_reactions"] == []


def test_reality_with_a_new_look_reacts_on_the_second_click(
    client: TestClient, novelai_text_attempts, drawn
) -> None:
    world = _create(client)
    wid = world["id"]
    novelai_text_attempts.queue("1girl, brown hair, cat ears")

    body = client.post(
        f"/api/hakoniwa/worlds/{wid}/residents/aoi/realities",
        json={"instruction": "猫の耳がある", "change_look": True, "language": "ja"},
    ).json()

    assert novelai_text_attempts.attempts == 1
    assert len(drawn) == 1
    assert body["new_events"] == []
    pending = body["world"]["pending_reactions"]
    assert [item["kind"] for item in pending] == ["reality"]

    novelai_text_attempts.reset()
    novelai_text_attempts.queue(
        json.dumps(_event([AOI, REN], "いつもの朝"), ensure_ascii=False)
    )
    reacted = client.post(
        f"/api/hakoniwa/worlds/{wid}/reactions/{pending[0]['id']}",
        json={"language": "ja"},
    ).json()

    assert novelai_text_attempts.attempts == 1
    assert reacted["new_events"][0]["kind"] == "reality"
    assert reacted["new_events"][0]["change_text"] == "猫の耳がある"


# --- 会話 ---


def _chat(client: TestClient, wid: str, message: str, **extra) -> dict[str, Any]:
    response = client.post(
        f"/api/hakoniwa/worlds/{wid}/residents/aoi/chat",
        json={"message": message, "language": "ja", **extra},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_chat_reply_and_judgements_come_from_one_text(
    client: TestClient, novelai_text_attempts
) -> None:
    world = _create(client)
    novelai_text_attempts.queue(
        f'うん、今日はいい天気だね。散歩に行きたいな。\n{SECTION_MARKER}\n{{"delta": 2}}'
    )

    body = _chat(client, world["id"], "おはよう。今日も元気そうだね")

    assert novelai_text_attempts.attempts == 1
    assert body["reply"]["text"] == "うん、今日はいい天気だね。散歩に行きたいな。"
    assert body["reply"]["affinity_delta"] == 2
    assert body["alteration"]["action"] == "none"
    assert [entry["role"] for entry in body["history"]] == ["player", "resident"]
    system, user = novelai_text_attempts.prompts[0]
    assert SECTION_MARKER in system
    assert '"delta"' in system
    # 服や姿に触れていない発言では、変身の指示かの分類を書かせない
    assert '"alteration"' not in system
    assert user.rstrip().endswith("The response is incomplete without part 2.")


def test_chat_keeps_the_reply_when_the_data_is_broken(
    client: TestClient, novelai_text_attempts
) -> None:
    world = _create(client)
    novelai_text_attempts.queue(f'ふふ、ありがとう。\n{SECTION_MARKER}\n{{"delta": ')

    body = _chat(client, world["id"], "その髪型、似合ってるね")

    assert novelai_text_attempts.attempts == 1
    assert body["reply"]["text"] == "ふふ、ありがとう。"
    # 判断が読めなければ好感度は動かさない
    assert "affinity_delta" not in body["reply"] or not body["reply"]["affinity_delta"]


def test_chat_transform_by_rule_waits_for_the_draw_click_without_text(
    client: TestClient, novelai_text_attempts, drawn
) -> None:
    world = _create(client)
    wid = world["id"]

    asked = _chat(client, wid, "メイド服に着替えて")

    # はっきりした指示は規則で決め、文章も絵も生成しない
    assert novelai_text_attempts.attempts == 0
    assert asked["alteration"]["needs_confirmation"] is True
    assert asked["reply"] is None
    assert drawn == []

    novelai_text_attempts.queue(TAGS)
    done = _chat(
        client,
        wid,
        "メイド服に着替えて",
        confirmed_instruction=asked["alteration"]["instruction"],
    )

    # 「描く」の操作: タグづくりの 1 回と絵 1 枚。反応はあとから見る
    assert novelai_text_attempts.attempts == 1
    assert len(drawn) == 1
    assert done["alteration"]["executed"] is True
    assert [entry["role"] for entry in done["history"]] == ["player", "system"]
    pending = done["world"]["pending_reactions"]
    assert len(pending) == 1

    novelai_text_attempts.reset()
    reaction = _event([AOI], "鏡の前で")
    reaction["lines"] = [{"speaker": AOI, "text": "わ、ほんとに変わった……！"}]
    reaction["player_delta"] = 3
    novelai_text_attempts.queue(json.dumps(reaction, ensure_ascii=False))
    reacted = client.post(
        f"/api/hakoniwa/worlds/{wid}/reactions/{pending[0]['id']}",
        json={"language": "ja"},
    ).json()

    # 反応の 1 回で、本人の台詞を会話に残し、プレイヤーへの好感度も動かす
    assert novelai_text_attempts.attempts == 1
    last = reacted["history"][-1]
    assert (last["role"], last["kind"]) == ("resident", "alteration_reaction")
    assert last["text"] == "わ、ほんとに変わった……！"
    assert last["affinity_delta"] == 3
    assert '"player_delta"' in novelai_text_attempts.prompts[0][0]


def test_chat_transform_found_by_the_reply_keeps_the_message_once(
    client: TestClient, novelai_text_attempts, drawn
) -> None:
    world = _create(client)
    wid = world["id"]
    data = {"delta": 1, "alteration": {"action": "transform", "instruction": "眼鏡"}}
    novelai_text_attempts.queue(
        "眼鏡かあ、かけてみたいな。\n"
        f"{SECTION_MARKER}\n{json.dumps(data, ensure_ascii=False)}"
    )

    asked = _chat(client, wid, "その服に眼鏡も合うと思うな")

    # 返事と同じ生成で変身の指示と分かった: 返事は残し、絵は「描く」の操作を待つ
    assert novelai_text_attempts.attempts == 1
    assert '"alteration"' in novelai_text_attempts.prompts[0][0]
    assert asked["reply"]["text"] == "眼鏡かあ、かけてみたいな。"
    assert asked["alteration"] == {
        "action": "transform",
        "instruction": "眼鏡",
        "executed": False,
        "needs_confirmation": True,
    }
    assert drawn == []
    assert [entry["role"] for entry in asked["history"]] == ["player", "resident"]

    novelai_text_attempts.reset()
    novelai_text_attempts.queue("1girl, brown hair, glasses")
    done = _chat(
        client,
        wid,
        "その服に眼鏡も合うと思うな",
        confirmed_instruction="眼鏡",
        message_recorded=True,
    )

    assert novelai_text_attempts.attempts == 1
    assert len(drawn) == 1
    # 発言を二重に残さない
    assert [entry["role"] for entry in done["history"]] == [
        "player",
        "resident",
        "system",
    ]


# --- 指示した出来事・おまかせの住民・メモの姿 ---


def test_directed_event_is_tried_once(
    client: TestClient, novelai_text_attempts
) -> None:
    world = _create(client)
    novelai_text_attempts.queue("うまく書けませんでした。")

    failed = client.post(
        f"/api/hakoniwa/worlds/{world['id']}/residents/aoi/event",
        json={"instruction": "ひとりで映画を見る", "scope": "solo", "language": "ja"},
    )

    # 修復もやり直しも送らない
    assert novelai_text_attempts.attempts == 1
    assert failed.status_code == 502
    assert failed.json()["detail"]["code"] == "event_generation_failed"


def test_directed_event_changes_looks_in_a_later_click(
    client: TestClient, novelai_text_attempts
) -> None:
    world = _create(client)
    novelai_text_attempts.queue(
        json.dumps(_event([AOI], "映画の夜"), ensure_ascii=False)
    )

    created = client.post(
        f"/api/hakoniwa/worlds/{world['id']}/residents/aoi/event",
        json={"instruction": "ひとりで映画を見る", "scope": "solo", "language": "ja"},
    )

    # 出来事の指示は文章 1 回。姿の変化は、まだ決めていない
    assert created.status_code == 200, created.text
    assert novelai_text_attempts.attempts == 1
    event = created.json()["new_events"][0]
    assert event["looks_planned"] is False

    novelai_text_attempts.reset()
    novelai_text_attempts.queue('{"changes": []}')
    planned = client.post(
        f"/api/hakoniwa/worlds/{world['id']}/events/{event['id']}/looks/plan",
        json={"language": "ja"},
    )

    # あとから押した 1 回で決め、決めたことを出来事に残す(もう一度は出さない)
    assert planned.status_code == 200, planned.text
    assert novelai_text_attempts.attempts == 1
    assert planned.json()["changes"] == []
    stored = next(
        item for item in planned.json()["world"]["events"] if item["id"] == event["id"]
    )
    assert stored["looks_planned"] is True


def test_random_residents_do_not_translate_tags_one_by_one(
    client: TestClient, novelai_text_attempts
) -> None:
    residents = [
        {
            "name": "佐倉 美咲",
            "gender": "female",
            "age": "20代後半",
            "job": "花屋の店主",
            "personality": "朗らかで世話好き。",
            "pronoun": "私",
            "address_style": "given_san",
            "appearance": "栗色の長い髪に、エプロン姿。",
            "appearance_tags": "栗色の髪、エプロン",
        },
        {
            "name": "三浦 航",
            "gender": "male",
            "age": "30代前半",
            "job": "システムエンジニア",
            "personality": "物静かで几帳面。",
            "pronoun": "僕",
            "address_style": "family_san",
            "appearance": "短い黒髪に、眼鏡とシャツ。",
            "appearance_tags": "1boy, solo, short black hair, glasses, shirt",
        },
    ]
    novelai_text_attempts.queue(json.dumps({"residents": residents}))

    body = client.post(
        "/api/hakoniwa/random-residents",
        json={"count": 2, "exclude_names": [], "language": "ja"},
    ).json()

    # タグが使えなかった住民のために、2 回目の生成を送らない
    assert novelai_text_attempts.attempts == 1
    assert body["source"] == "llm"
    first, second = body["residents"]
    assert first["base_tags"].startswith("1girl")
    assert second["base_tags"] == "1boy, solo, short black hair, glasses, shirt"


def test_memo_look_refuses_drawing_everyone_in_one_request(
    client: TestClient, novelai_text_attempts, drawn
) -> None:
    world = _create(client)
    wid = world["id"]
    # メモが空だと姿を直せないので、先にメモを書く(保存では文章を生成しない)
    client.patch(
        f"/api/hakoniwa/worlds/{wid}/settings",
        json={"world_memo": "みんなに猫の耳がある"},
    )
    edited = client.put(
        f"/api/hakoniwa/worlds/{wid}/memo-look",
        json={
            "female": {"tags": "cat ears", "body_gender": None},
            "male": {"tags": "cat ears", "body_gender": None},
            "language": "ja",
        },
    )
    assert edited.status_code == 200, edited.text

    refused = client.post(f"/api/hakoniwa/worlds/{wid}/memo-look", json={})

    assert refused.status_code == 400
    assert refused.json()["detail"]["code"] == "one_image_per_click"
    assert drawn == []
    assert novelai_text_attempts.attempts == 0

    novelai_text_attempts.queue("1girl, brown hair, cat ears")
    one = client.post(
        f"/api/hakoniwa/worlds/{wid}/memo-look", json={"resident_id": "aoi"}
    ).json()
    assert (one["generated"], one["failed"]) == (1, 0)
    assert novelai_text_attempts.attempts == 1
    assert len(drawn) == 1


# --- 融合 ---

FUSION_PLAN = json.dumps(
    {
        "gender": "female",
        "gender_label": "",
        "age": "20代後半",
        "job": "庭の手入れもする配達員",
        "personality": "明るく世話好きで、草木の話になると止まらない。",
        "pronoun": "私",
        "voice": "はきはきした口調",
        "story": "配達の仕事を続けながら、下宿の庭の手入れもしてきた。",
        "appearance": "茶色の髪を後ろで束ねた、日に焼けた女性",
        "appearance_tags": "brown hair, ponytail, tan, work gloves",
    },
    ensure_ascii=False,
)


def _fusion(client: TestClient, wid: str, center: str, partners: list[str]):
    return client.post(
        f"/api/hakoniwa/worlds/{wid}/residents/{center}/fusion",
        json={"partner_ids": partners, "language": "ja"},
    )


def test_fusion_plans_and_draws_first_and_reacts_on_the_second_click(
    client: TestClient, novelai_text_attempts, drawn
) -> None:
    world = _create(client, ("aoi", "ren", "ritsu"))
    wid = world["id"]
    novelai_text_attempts.queue(FUSION_PLAN)

    response = _fusion(client, wid, "aoi", ["ren"])

    # 1 回目の操作: 人物像づくりの 1 回と立ち絵 1 枚。場面は生成しない
    assert response.status_code == 200, response.text
    body = response.json()
    assert novelai_text_attempts.attempts == 1
    assert drawn == ["1girl, solo, brown hair, ponytail, tan, work gloves"]
    assert [event["kind"] for event in body["new_events"]] == ["fusion"]
    fused_id = body["resident_id"]
    pending = body["world"]["pending_reactions"]
    assert [(item["resident_id"], item["kind"]) for item in pending] == [
        (fused_id, "fusion")
    ]

    novelai_text_attempts.reset()
    residents = body["world"]["residents"]
    fused = next(item for item in residents if item["id"] == fused_id)
    names = [fused["name"]] + [
        item["name"]
        for item in residents
        if item["id"] != fused_id and item["current_area"] == fused["current_area"]
    ]
    reaction = _event(names, "ひとつの体で")
    reaction["affinity_delta"] = 0
    novelai_text_attempts.queue(json.dumps(reaction, ensure_ascii=False))
    reacted = client.post(
        f"/api/hakoniwa/worlds/{wid}/reactions/{pending[0]['id']}",
        json={"language": "ja"},
    )

    # 2 回目の操作: 場面の 1 回。絵は描かない
    assert reacted.status_code == 200, reacted.text
    assert novelai_text_attempts.attempts == 1
    assert len(drawn) == 1
    assert reacted.json()["new_events"][0]["title"] == "ひとつの体で"
    assert reacted.json()["world"]["pending_reactions"] == []
    # 融合の場面のプロンプトには、融合した住民の説明が入る
    assert (
        "formed when these residents fused together"
        in (novelai_text_attempts.prompts[0][1])
    )

    novelai_text_attempts.reset()
    released = client.post(
        f"/api/hakoniwa/worlds/{wid}/residents/{fused_id}/fusion/release", json={}
    )

    # 元に戻す操作は、文章も絵も作らない
    assert released.status_code == 200, released.text
    assert novelai_text_attempts.attempts == 0
    assert len(drawn) == 1


def test_fusion_plan_is_tried_once_and_fails_without_a_change(
    client: TestClient, novelai_text_attempts, drawn
) -> None:
    world = _create(client)
    wid = world["id"]
    novelai_text_attempts.queue("申し訳ありませんが、お答えできません。")

    response = _fusion(client, wid, "aoi", ["ren"])

    # 形の修復は 2 回目の生成になるので頼まない
    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "fusion_plan_failed"
    assert novelai_text_attempts.attempts == 1
    assert drawn == []
    after = client.get(f"/api/hakoniwa/worlds/{wid}").json()
    assert [item["id"] for item in after["residents"]] == ["aoi", "ren"]


def test_memo_fusion_reads_in_one_click_and_applies_in_another(
    client: TestClient, novelai_text_attempts, drawn
) -> None:
    world = _create(client)
    wid = world["id"]

    saved = client.patch(
        f"/api/hakoniwa/worlds/{wid}/settings",
        json={"world_memo": "葵と蓮は融合して1人になっている"},
    )

    # メモの保存では文章を生成しない(読み取りはボタンで行う)
    assert saved.status_code == 200, saved.text
    assert novelai_text_attempts.attempts == 0
    assert saved.json()["memo_fusion"]["planned"] is False

    novelai_text_attempts.queue(
        json.dumps(
            {"fusions": [{"members": [AOI, REN], "weights": [], "note": ""}]},
            ensure_ascii=False,
        )
    )
    planned = client.post(f"/api/hakoniwa/worlds/{wid}/memo-fusion/plan", json={})
    assert planned.status_code == 200, planned.text
    assert novelai_text_attempts.attempts == 1
    assert planned.json()["world"]["memo_fusion"]["groups"][0]["status"] == "pending"
    assert drawn == []

    novelai_text_attempts.reset()
    novelai_text_attempts.queue(FUSION_PLAN)
    applied = client.post(
        f"/api/hakoniwa/worlds/{wid}/memo-fusion/apply", json={"index": 0}
    )

    # 反映: 人物像づくりの 1 回と立ち絵 1 枚。場面は作らず、あとから見る反応も残さない
    assert applied.status_code == 200, applied.text
    assert novelai_text_attempts.attempts == 1
    assert len(drawn) == 1
    assert applied.json()["world"]["pending_reactions"] == []
    assert len(applied.json()["world"]["residents"]) == 1


# --- 制限の無い構成 ---


def test_unlimited_setup_keeps_the_previous_flow(
    isolated_db, monkeypatch, tmp_path, drawn
) -> None:
    """NovelAI 以外の構成では、1 日は 3 回の生成で、変身は反応まで 1 回の操作で進む。"""
    monkeypatch.setattr(settings, "tavily_api_key", "")
    with isolated_db.sync_factory() as db:
        db.add(User(id=DEFAULT_USER_ID))
        db.commit()
    monkeypatch.setattr(settings, "history_images_dir", tmp_path / "history_images")
    calls: list[str] = []
    replies: list[str] = []

    async def fake(system, user, *, novelai_model, max_tokens=1400):
        calls.append(user)
        if replies:
            return replies.pop(0)
        raise RuntimeError("LLM is not available in tests")

    monkeypatch.setattr(gen_module, "_generate_text", fake)
    app = FastAPI()
    app.include_router(router, prefix="/api")
    client = TestClient(app)
    world = _create(client)
    wid = world["id"]

    # 変身: タグづくりと反応の 2 回を、1 回の操作で続けて生成する
    # (作ったばかりの世界では葵のそばに誰もいないので、反応は葵だけの場面)
    reaction = _event([AOI], "鏡の前で")
    replies.extend([TAGS, json.dumps(reaction, ensure_ascii=False)])
    body = client.post(
        f"/api/hakoniwa/worlds/{wid}/residents/aoi/transform",
        json={"instruction": "メイド服", "language": "ja"},
    ).json()

    assert len(calls) == 2
    assert [event.get("kind") for event in body["new_events"]] == ["transform", None]
    assert body["world"]["pending_reactions"] == []

    # 1 日: 出来事ごとに 3 回生成する(まとめたプロンプトは使わない)
    calls.clear()
    day = client.post(f"/api/hakoniwa/worlds/{wid}/day", json={"language": "ja"}).json()

    assert len(calls) == 3
    assert all("Assignment 1" not in user for user in calls)
    assert len(day["new_events"]) == 3
