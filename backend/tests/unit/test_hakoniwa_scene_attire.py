"""AI箱庭の場面の絵の服装: 場面だけ着替えさせる(住民の姿は変えない)。"""

from __future__ import annotations

import json

import pytest

from gateway.services import hakoniwa_generation as gen
from gateway.services import hakoniwa_logic as logic
from gateway.services.hakoniwa_prompts import scene_tags_prompts
from gateway.services.hakoniwa_scene import (
    SceneAction,
    dress_for_scene,
    scene_request,
    strip_clothing_tags,
)

AOI_TAGS = logic.preset_resident("aoi")["base_tags"]


def _state():
    return logic.new_world_state(
        [logic.preset_resident("aoi"), logic.preset_resident("ren")]
    )


def test_strip_clothing_keeps_hair_and_body():
    stripped = strip_clothing_tags(AOI_TAGS)

    assert "long brown hair" in stripped
    assert "brown eyes" in stripped
    for clothing in ("delivery uniform", "cap", "casual jacket"):
        assert clothing not in stripped


def test_strip_clothing_catches_compound_words():
    stripped = strip_clothing_tags(
        "1girl, long hair, glasses, sundress, swimsuit, thighhighs, holding book"
    )

    assert stripped == "1girl, long hair, glasses"


def test_dress_for_scene_swaps_the_outfit_only():
    towel = dress_for_scene(AOI_TAGS, "towel", "female", nsfw=True)

    assert towel.endswith("naked towel, bath towel")
    assert "casual jacket" not in towel
    assert "long brown hair" in towel


def test_dress_for_scene_uses_male_tags_for_a_male_body():
    tags = dress_for_scene("1boy, short hair, apron", "swimsuit", "male", nsfw=True)

    assert tags == "1boy, short hair, swim trunks, topless male"


def test_nude_becomes_a_towel_when_nsfw_is_off():
    assert "nude" not in dress_for_scene(AOI_TAGS, "nude", "female", nsfw=False)
    assert "naked towel" in dress_for_scene(AOI_TAGS, "nude", "female", nsfw=False)
    assert "completely nude" in dress_for_scene(AOI_TAGS, "nude", "female", nsfw=True)


@pytest.mark.parametrize("attire", [None, "as_is", "space suit"])
def test_unknown_or_as_is_keeps_the_look(attire):
    assert dress_for_scene(AOI_TAGS, attire, "female", nsfw=True) == AOI_TAGS


def test_scene_request_dresses_each_character():
    state = _state()
    event = {"participants": ["aoi", "ren"], "area": "living", "location": "bathroom"}

    request = scene_request(
        state, event, "bathing", {"aoi": "nude", "ren": "towel"}, nsfw=True
    )

    aoi, ren = (frame["prompt"] for frame in request["characters"])
    assert "completely nude" in aoi
    assert "casual jacket" not in aoi
    assert "towel around waist" in ren
    assert "apron" not in ren
    # 住民の姿そのものは変えない
    assert "casual jacket" in logic.find_resident(state, "aoi")["base_tags"]


# --- 場面のタグと服装の生成 ---


def _stub(monkeypatch, outputs):
    calls: list[tuple[str, str]] = []
    queue = list(outputs)

    async def fake(system, user, *, novelai_model, max_tokens=1400):
        calls.append((system, user))
        return queue.pop(0) if queue else ""

    monkeypatch.setattr(gen, "_generate_text", fake)
    return calls


@pytest.mark.asyncio
async def test_scene_tags_map_attire_by_name(monkeypatch):
    _stub(
        monkeypatch,
        [
            json.dumps(
                {
                    "tags": "bathing, steam, smile",
                    "attire": {
                        "高瀬葵": "nude",
                        "苑田 蓮": "space suit",
                        "誰か": "towel",
                    },
                },
                ensure_ascii=False,
            )
        ],
    )
    event = {"title": "湯けむり", "narration": "二人は湯船に浸かった。", "lines": []}
    event["participants"] = ["aoi", "ren"]
    names = {"aoi": "高瀬 葵", "ren": "苑田 蓮"}

    scene = await gen.convert_scene_to_tags(
        event, names, "bathroom", novelai_model=None, nsfw=True
    )

    assert scene is not None
    assert scene.tags == "bathing, steam, smile"
    assert scene.attire == {"aoi": "nude"}


@pytest.mark.asyncio
async def test_scene_tags_offer_nude_only_with_nsfw(monkeypatch):
    calls = _stub(monkeypatch, ['{"tags": "smile", "attire": {}}'] * 2)
    event = {"title": "t", "narration": "n", "lines": [], "participants": ["aoi"]}
    names = {"aoi": "高瀬 葵"}

    await gen.convert_scene_to_tags(event, names, "x", novelai_model=None, nsfw=False)
    await gen.convert_scene_to_tags(event, names, "x", novelai_model=None, nsfw=True)

    assert "nude" not in calls[0][0]
    assert "nude" in calls[1][0]
    assert '"高瀬 葵": "one of the attire ids"' in calls[1][0]


def test_covered_attire_adds_a_nude_negative():
    state = _state()
    event = {"participants": ["aoi", "ren"], "area": "living", "location": "beach"}

    request = scene_request(
        state, event, "splashing", {"aoi": "swimsuit", "ren": "nude"}, nsfw=True
    )

    aoi, ren = request["characters"]
    assert "nipples" in aoi["negative_prompt"]
    # 裸に選ばれた人物には付けない
    assert "completely nude" not in ren.get("negative_prompt", "")


# --- 誰が誰にする動作か・その場面だけの服 ---


def test_scene_action_marks_the_doer_and_the_receiver():
    state = _state()
    event = {"participants": ["aoi", "ren"], "area": "living"}
    action = SceneAction(tag="dressing another", source_id="ren", target_id="aoi")

    request = scene_request(state, event, "smile", nsfw=True, action=action)

    aoi, ren = (frame["prompt"] for frame in request["characters"])
    assert aoi.endswith("target#dressing another")
    assert ren.endswith("source#dressing another")
    assert "#" not in request["prompt"]
    # NovelAI 以外には向きを付けずに動作だけ渡す
    assert "dressing another" in request["flat_prompt"]
    assert "#" not in request["flat_prompt"]


def test_mutual_action_goes_to_both_and_unknown_ids_are_ignored():
    state = _state()
    event = {"participants": ["aoi", "ren"], "area": "living"}

    mutual = scene_request(
        state,
        event,
        "smile",
        action=SceneAction(tag="hug", source_id="aoi", target_id="ren", mutual=True),
    )
    assert all(frame["prompt"].endswith("mutual#hug") for frame in mutual["characters"])

    stray = scene_request(
        state,
        event,
        "smile",
        action=SceneAction(tag="hug", source_id="aoi", target_id="tamako"),
    )
    assert all("#" not in frame["prompt"] for frame in stray["characters"])


def test_outfit_replaces_the_clothes_and_keeps_them_on():
    state = _state()
    event = {"participants": ["aoi", "ren"], "area": "living"}

    request = scene_request(
        state,
        event,
        "dancing",
        {"aoi": "nude"},
        nsfw=True,
        outfits={"aoi": "silver bikini top, orange pelvic curtain"},
    )

    aoi = request["characters"][0]
    assert "silver bikini top" in aoi["prompt"]
    assert "casual jacket" not in aoi["prompt"]
    assert "completely nude" not in aoi["prompt"]
    assert "nipples" in aoi["negative_prompt"]
    assert "casual jacket" in logic.find_resident(state, "aoi")["base_tags"]


@pytest.mark.asyncio
async def test_scene_tags_read_action_and_outfits_by_name(monkeypatch):
    calls = _stub(
        monkeypatch,
        [
            json.dumps(
                {
                    "tags": "smile, garden",
                    "attire": {"高瀬 葵": "as_is", "苑田 蓮": "as_is"},
                    "outfits": {"苑田蓮": "silver bra, orange skirt", "誰か": "hat"},
                    "action": {
                        "tag": "dressing another",
                        "by": "高瀬 葵",
                        "to": "苑田 蓮",
                    },
                },
                ensure_ascii=False,
            )
        ],
    )
    event = {
        "title": "踊り子",
        "narration": "葵は蓮に衣装を着せた。",
        "lines": [],
        "participants": ["aoi", "ren"],
        "instruction": "蓮に、葵が踊り子の衣装を着せてあげる",
    }
    names = {"aoi": "高瀬 葵", "ren": "苑田 蓮"}

    scene = await gen.convert_scene_to_tags(
        event, names, "garden", novelai_model=None, nsfw=False
    )

    assert scene is not None
    assert scene.outfits == {"ren": "silver bra, orange skirt"}
    assert scene.action == SceneAction(
        tag="dressing another", source_id="aoi", target_id="ren"
    )
    system, user = calls[0]
    assert "never swap them" in system
    assert "蓮に、葵が踊り子の衣装を着せてあげる" in user


@pytest.mark.asyncio
async def test_broken_action_or_outfits_keep_the_tags(monkeypatch):
    _stub(
        monkeypatch,
        [
            json.dumps(
                {
                    "tags": "smile",
                    "attire": {},
                    "outfits": "silver bra",
                    "action": {"tag": "hug", "by": "高瀬 葵", "to": "高瀬 葵"},
                },
                ensure_ascii=False,
            )
        ],
    )
    event = {
        "title": "t",
        "narration": "n",
        "lines": [],
        "participants": ["aoi", "ren"],
    }
    names = {"aoi": "高瀬 葵", "ren": "苑田 蓮"}

    scene = await gen.convert_scene_to_tags(
        event, names, "x", novelai_model=None, nsfw=False
    )

    assert scene is not None
    assert scene.tags == "smile"
    assert scene.outfits == {}
    assert scene.action is None


# --- 胸のある男性の体・動作に関わる枠のネガティブ ---


def _with_look(state, resident_id, tags):
    resident = logic.find_resident(state, resident_id)
    resident["transformation"] = {"image": f"tf_{resident_id}.png", "tags": tags}
    return state


def test_male_body_with_breasts_is_emphasized_in_the_frame():
    state = _with_look(
        _with_look(
            _state(),
            "ren",
            "1boy, young man, short dark green hair, flat chest, large breasts, white shirt",
        ),
        "aoi",
        "1girl, adult woman, long brown hair, large breasts, cap",
    )
    event = {"participants": ["aoi", "ren"], "area": "living"}

    request = scene_request(state, event, "smile")

    aoi, ren = request["characters"]
    assert ren["prompt"].startswith(
        "1boy, 2::male with breasts, large breasts::, young man"
    )
    assert "flat chest" not in ren["prompt"]
    assert "flat chest, pectorals" in ren["negative_prompt"]
    # 女性の体はそのまま
    assert aoi["prompt"] == "1girl, adult woman, long brown hair, large breasts, cap"
    assert "flat chest" not in aoi.get("negative_prompt", "")
    # NovelAI 以外へ送る1行には強調の書き方を入れない
    assert "male with breasts, large breasts" in request["flat_prompt"]
    assert "::" not in request["flat_prompt"]


def test_male_body_without_breasts_keeps_the_frame():
    state = _state()
    event = {"participants": ["aoi", "ren"], "area": "living"}

    request = scene_request(state, event, "smile")

    ren = request["characters"][1]
    assert "male with breasts" not in ren["prompt"]
    assert "flat chest" not in ren.get("negative_prompt", "")


def test_acting_frame_drops_penis_from_the_covered_negative_in_nsfw():
    state = _state()
    event = {"participants": ["aoi", "ren"], "area": "living"}
    attire = {"aoi": "as_is", "ren": "as_is"}
    action = SceneAction(tag="fellatio", source_id="aoi", target_id="ren")

    acting = scene_request(state, event, "blush", attire, nsfw=True, action=action)
    assert "penis" not in acting["characters"][1]["negative_prompt"]
    assert "completely nude" in acting["characters"][1]["negative_prompt"]

    # 動作に関わらない枠・NSFW でない場面では残す
    idle = scene_request(state, event, "blush", attire, nsfw=True)
    assert "penis" in idle["characters"][1]["negative_prompt"]
    safe = scene_request(state, event, "blush", attire, action=action)
    assert "penis" in safe["characters"][1]["negative_prompt"]


# --- NSFW の場面で指示した行為を描かせる ---


def test_nsfw_scene_tags_ask_for_the_act_and_keep_clothes_on():
    event = {
        "participants": ["aoi", "ren"],
        "title": "t",
        "narration": "n",
        "lines": [],
        "instruction": "蓮が葵に挿入する",
    }
    names = {"aoi": "高瀬 葵", "ren": "苑田 蓮"}

    system, _ = scene_tags_prompts(event, names, "bedroom", nsfw=True)
    assert "explicit tags are allowed" in system
    assert "do not soften it into a hug or a kiss" in system
    # 性行為だけでは脱がせない(地の文や指示に脱ぐとなければ着衣のまま)
    assert "sex alone does not undress anyone" in system
    assert "undressing or sex" not in system
    assert "sex, handjob, grabbing another's breast" in system
    assert "Do not repeat this tag in tags" not in system

    safe, _ = scene_tags_prompts(event, names, "bedroom", nsfw=False)
    assert "explicit tags" not in safe
    assert "handjob" not in safe
    assert "Do not repeat this tag in tags" in safe


def test_nsfw_action_tag_also_goes_into_the_scene_prompt_once():
    state = _state()
    event = {"participants": ["aoi", "ren"], "area": "living"}
    action = SceneAction(tag="handjob", source_id="aoi", target_id="ren")

    request = scene_request(state, event, "blush", nsfw=True, action=action)
    assert request["prompt"].count("handjob") == 1
    assert request["flat_prompt"].count("handjob") == 1
    already = scene_request(state, event, "handjob, blush", nsfw=True, action=action)
    assert already["prompt"].count("handjob") == 1

    # NSFW でない場面の全体のプロンプトは今のまま(枠にだけ付ける)
    safe = scene_request(
        state,
        event,
        "smile",
        action=SceneAction(tag="hug", source_id="aoi", target_id="ren"),
    )
    assert "hug" not in safe["prompt"]


def test_invite_event_is_drawn_from_the_players_eyes():
    state = _state()
    event = {
        "participants": ["aoi"],
        "area": "living",
        "with_player": {"gender": "male", "invite_kind": "intimate"},
    }

    request = scene_request(state, event, "sex, blush", nsfw=True)
    assert request["prompt"].startswith("1girl, 1boy, ")
    assert "male pov, sex, blush" in request["prompt"]
    assert len(request["characters"]) == 1

    female = scene_request(
        state, {**event, "with_player": {"gender": "female"}}, "smile"
    )
    assert female["prompt"].startswith("2girls, ")
    assert "female pov" in female["prompt"]
