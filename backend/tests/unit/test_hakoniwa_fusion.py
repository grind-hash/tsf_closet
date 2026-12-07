"""AI箱庭: 住民の融合。複数の住民を1人にまとめ、元の住民へ完全に戻せる。"""

from __future__ import annotations

import json
import random
from copy import deepcopy

import pytest

from gateway.consts.hakoniwa import HAKONIWA_MAX_RESIDENTS
from gateway.services import hakoniwa_fusion as fusion
from gateway.services import hakoniwa_invite as invite
from gateway.services import hakoniwa_logic as logic
from gateway.services import hakoniwa_play as play
from gateway.services import hakoniwa_story as story
from gateway.services import hakoniwa_story_text as story_text
from gateway.services.hakoniwa_errors import HakoniwaError

PROFILE = {
    "gender": "female",
    "gender_label": "",
    "age": "20代後半",
    "job": "配達員",
    "personality": "明るく世話好きで、頼まれると断れない。",
    "pronoun": "あたし",
    "voice": "くだけた口調",
    "story": "配達の仕事を続けながら、喫茶店の手伝いもしてきた。",
    "appearance_text": "茶色の髪を後ろで束ねている",
    "base_tags": "1girl, brown hair, ponytail",
}


def _world(*preset_ids: str):
    state = logic.new_world_state(
        [logic.preset_resident(preset_id) for preset_id in preset_ids]
    )
    return logic.normalize_state(state)


def _fuse(state, center, partners, weights=None, *, new_id="fusion_1", origin="event"):
    members = fusion.validate_members(state, center, partners)
    return fusion.fuse_residents(
        state,
        members,
        fusion.normalize_weights(members, weights),
        PROFILE,
        origin=origin,
        instruction="光に包まれて溶け合う",
        new_id=new_id,
        language="ja",
    )


def _by_id(state):
    return {resident["id"]: resident for resident in state["residents"]}


def _rich_world():
    """記憶・会話・好感度・記録を持たせた4人の世界。"""
    state = _world("aoi", "shiori", "tamako", "ren")
    state = logic.set_resident_relations(
        state,
        "aoi",
        player_affinity=20,
        affinities={"shiori": 30, "ren": -10, "tamako": 12},
        intimacy={"ren": 2, "player": 1},
    )
    state = logic.set_resident_relations(
        state, "tamako", player_affinity=-10, affinities={"shiori": 10, "ren": 40}
    )
    state = story.add_memory(state, "aoi", {"kind": "event", "title": "庭の朝"})
    state = story.add_memory(state, "tamako", {"kind": "event", "title": "仕込み"})
    state = play.append_chat(state, "aoi", [{"role": "player", "text": "おはよう"}])
    return logic.normalize_state(state)


class TestWeights:
    def test_equal_split_sums_to_100(self):
        assert fusion.normalize_weights(["a", "b", "c"], None) == {
            "a": 34,
            "b": 33,
            "c": 33,
        }

    def test_given_weights_are_scaled_to_100(self):
        assert fusion.normalize_weights(["a", "b"], {"a": 30, "b": 10}) == {
            "a": 75,
            "b": 25,
        }

    def test_weights_must_cover_every_member(self):
        with pytest.raises(HakoniwaError) as error:
            fusion.normalize_weights(["a", "b"], {"a": 30})
        assert error.value.code == "invalid_fusion_weights"

    def test_out_of_range_weight_is_rejected(self):
        with pytest.raises(HakoniwaError):
            fusion.normalize_weights(["a", "b"], {"a": 0, "b": 50})

    def test_name_comes_from_the_largest_share_and_ties_go_to_the_center(self):
        assert fusion.main_member_id(["a", "b"], {"a": 50, "b": 50}) == "a"
        assert fusion.main_member_id(["a", "b"], {"a": 30, "b": 70}) == "b"


class TestMembers:
    def test_partner_is_required(self):
        state = _world("aoi", "shiori", "ren")
        with pytest.raises(HakoniwaError) as error:
            fusion.validate_members(state, "aoi", ["aoi"])
        assert error.value.code == "fusion_partners_required"

    def test_too_many_partners(self):
        state = _world("aoi", "shiori", "tamako", "ren")
        with pytest.raises(HakoniwaError) as error:
            fusion.validate_members(state, "aoi", ["shiori", "tamako", "ren"])
        assert error.value.code == "fusion_too_many_partners"

    def test_unknown_partner(self):
        state = _world("aoi", "shiori", "ren")
        with pytest.raises(HakoniwaError) as error:
            fusion.validate_members(state, "aoi", ["nobody"])
        assert error.value.code == "resident_not_found"

    def test_swapped_resident_cannot_fuse(self):
        state = {
            **_world("aoi", "shiori", "ren"),
            "active_rules": ["swap"],
            "swap_pair": ["aoi", "ren"],
        }
        with pytest.raises(HakoniwaError) as error:
            fusion.validate_members(state, "aoi", ["shiori"])
        assert error.value.code == "fusion_in_swap"


class TestFuse:
    def test_members_become_one_resident_with_the_main_name(self):
        state = _rich_world()
        fused_state = _fuse(state, "aoi", ["tamako"], {"aoi": 70, "tamako": 30})

        assert [item["id"] for item in fused_state["residents"]] == [
            "fusion_1",
            "shiori",
            "ren",
        ]
        fused = _by_id(fused_state)["fusion_1"]
        assert fused["name"] == "高瀬 葵"
        assert fused["source"] == "custom"
        assert fused["pronoun"] == "あたし"
        assert fused["base_tags"] == "1girl, brown hair, ponytail"
        sources = fused["fusion"]["sources"]
        assert [(item["resident"]["id"], item["weight"]) for item in sources] == [
            ("aoi", 70),
            ("tamako", 30),
        ]
        assert fused["fusion"]["origin"] == "event"
        assert fused["fusion"]["story"] == PROFILE["story"]

    def test_name_follows_the_partner_with_the_largest_share(self):
        fused_state = _fuse(_rich_world(), "aoi", ["tamako"], {"aoi": 20, "tamako": 80})
        assert _by_id(fused_state)["fusion_1"]["name"] == "大島 珠子"

    def test_numbers_are_blended_by_share(self):
        state = _rich_world()
        fused_state = _fuse(state, "aoi", ["tamako"], {"aoi": 50, "tamako": 50})
        residents = _by_id(fused_state)
        fused = residents["fusion_1"]
        # 葵 20 と 珠子 -10 の平均
        assert fused["player_affinity"] == 5
        # 栞への好感度: 葵 30 と 珠子 10 の平均。相手の側にも同じ値を付ける
        assert fused["affinities"]["shiori"] == 20
        assert residents["shiori"]["affinities"]["fusion_1"] == 20
        assert set(residents["shiori"]["affinities"]) == {"ren", "fusion_1"}
        # エッチの記録は合計を引き継ぎ、相手の側にも付く
        assert fused["intimacy"]["ren"]["count"] == 2
        assert residents["ren"]["intimacy"]["fusion_1"]["count"] == 2
        assert fused["intimacy"]["player"]["count"] == 1

    def test_related_data_moves_into_the_sources(self):
        state = _rich_world()
        fused_state = _fuse(state, "aoi", ["tamako"])
        assert "aoi" not in fused_state["memories"]
        assert "aoi" not in fused_state["chat_histories"]
        sources = {
            item["resident"]["id"]: item
            for item in _by_id(fused_state)["fusion_1"]["fusion"]["sources"]
        }
        assert sources["aoi"]["memories"][0]["title"] == "庭の朝"
        assert sources["aoi"]["chat_history"][0]["text"] == "おはよう"
        # ほかの住民が葵に持っていた値を控える(一緒に融合する珠子の分は入れない)
        assert sources["aoi"]["relations_from"]["shiori"]["affinity"] == 30
        assert sources["aoi"]["relations_from"]["ren"]["intimacy"]["count"] == 2
        assert "tamako" not in sources["aoi"]["relations_from"]
        assert set(fused_state["former_residents"]) == {"aoi", "tamako"}

    def test_pending_reactions_of_members_are_dropped(self):
        state = _rich_world()
        state = play.add_pending_reaction(
            state,
            "r1",
            resident_id="aoi",
            kind="transform",
            change_text="メイド服",
            bystander_ids=["shiori"],
        )
        state = play.add_pending_reaction(
            state,
            "r2",
            resident_id="shiori",
            kind="transform",
            change_text="巫女服",
            bystander_ids=["tamako", "ren"],
        )
        fused_state = _fuse(state, "aoi", ["tamako"])
        reactions = play.pending_reactions(fused_state)
        assert [item["id"] for item in reactions] == ["r2"]
        assert reactions[0]["bystander_ids"] == ["ren"]

    def test_state_survives_reload(self):
        fused_state = _fuse(_rich_world(), "aoi", ["tamako"])
        reloaded = logic.normalize_state(fused_state)
        assert reloaded["residents"] == fused_state["residents"]
        assert reloaded["former_residents"] == fused_state["former_residents"]

    def test_broken_fusion_record_becomes_a_plain_resident(self):
        fused_state = _fuse(_rich_world(), "aoi", ["tamako"])
        broken = _by_id(fused_state)["fusion_1"]
        broken["fusion"] = {"sources": [{"resident": "壊れた値"}]}
        reloaded = logic.normalize_state(fused_state)
        assert _by_id(reloaded)["fusion_1"]["fusion"] is None


class TestRelease:
    def test_release_restores_every_member(self):
        state = _rich_world()
        fused_state = logic.normalize_state(_fuse(state, "aoi", ["tamako"]))
        released, restored_ids = fusion.release_fusion(fused_state, "fusion_1")

        assert restored_ids == ["aoi", "tamako"]
        assert _by_id(released) == _by_id(state)
        assert released["memories"]["aoi"] == state["memories"]["aoi"]
        assert released["memories"]["tamako"] == state["memories"]["tamako"]
        assert released["chat_histories"]["aoi"] == state["chat_histories"]["aoi"]
        # 戻った住民は外れ、融合していた住民の名前と顔が残る
        assert set(released["former_residents"]) == {"fusion_1"}
        assert logic.former_resident_name(released, "fusion_1", "ja") == "高瀬 葵"

    def test_release_keeps_the_current_area(self):
        fused_state = _fuse(_rich_world(), "aoi", ["tamako"])
        _by_id(fused_state)["fusion_1"]["current_area"] = "garden"
        released, _ = fusion.release_fusion(fused_state, "fusion_1")
        residents = _by_id(released)
        assert residents["aoi"]["current_area"] == "garden"
        assert residents["tamako"]["current_area"] == "garden"

    def test_progress_while_fused_is_not_carried_back(self):
        state = _rich_world()
        fused_state = _fuse(state, "aoi", ["tamako"])
        fused_state = logic.set_resident_relations(
            fused_state, "fusion_1", player_affinity=50, affinities={"shiori": -40}
        )
        released, _ = fusion.release_fusion(fused_state, "fusion_1")
        residents = _by_id(released)
        assert residents["aoi"]["player_affinity"] == 20
        assert residents["shiori"]["affinities"]["aoi"] == 30
        assert "fusion_1" not in residents["shiori"]["affinities"]

    def test_resident_added_while_fused_gets_zero_affinity(self):
        fused_state = _fuse(_rich_world(), "aoi", ["tamako"])
        fused_state = logic.add_resident(fused_state, logic.preset_resident("ritsu"))
        released, _ = fusion.release_fusion(fused_state, "fusion_1")
        residents = _by_id(released)
        assert residents["aoi"]["affinities"]["ritsu"] == 0
        assert residents["ritsu"]["affinities"]["aoi"] == 0
        assert "fusion_1" not in residents["ritsu"]["affinities"]

    def test_plain_resident_cannot_be_released(self):
        with pytest.raises(HakoniwaError) as error:
            fusion.release_fusion(_rich_world(), "aoi")
        assert error.value.code == "fusion_not_fused"


class TestRepeatedFusion:
    def test_a_fused_resident_is_stashed_whole(self):
        state = _fuse(_rich_world(), "aoi", ["tamako"], new_id="fusion_1")
        state = {**state, "day": 3}
        state = _fuse(
            state, "fusion_1", ["ren"], {"fusion_1": 60, "ren": 40}, new_id="fusion_2"
        )
        fused = _by_id(state)["fusion_2"]
        # 融合した住民は元の住民へ開かず、融合する直前の1人として控える
        assert [
            (item["resident"]["id"], item["weight"], item["fused_day"])
            for item in fused["fusion"]["sources"]
        ] == [("fusion_1", 60, 3), ("ren", 40, 3)]
        inner = fused["fusion"]["sources"][0]["resident"]
        assert [item["resident"]["id"] for item in inner["fusion"]["sources"]] == [
            "aoi",
            "tamako",
        ]
        # 中にいる元の住民は、割合を掛け合わせて奥まで引ける
        assert [
            (item["resident"]["id"], item["weight"], item["fused_day"])
            for item in logic.fusion_originals(fused)
        ] == [("aoi", 30.0, 1), ("tamako", 30.0, 1), ("ren", 40.0, 3)]
        assert [item["resident"]["id"] for item in logic.stashed_sources(fused)] == [
            "fusion_1",
            "aoi",
            "tamako",
            "ren",
        ]
        # 名前は、この融合で割合が最大だった住民(先に融合していた住民)から引き継ぐ
        assert fused["name"] == "高瀬 葵"

    def test_release_goes_back_one_fusion_at_a_time(self):
        state = _fuse(_rich_world(), "aoi", ["tamako"], new_id="fusion_1")
        state = play.append_chat(
            {**state, "day": 2}, "fusion_1", [{"role": "player", "text": "調子はどう?"}]
        )
        before = deepcopy(_by_id(state)["fusion_1"])
        history = deepcopy(state["chat_histories"]["fusion_1"])
        state = _fuse({**state, "day": 3}, "fusion_1", ["ren"], new_id="fusion_2")

        released, restored_ids = fusion.release_fusion(state, "fusion_2")

        # 1つ前の融合した住民と、そのとき加わった住民が戻る(元の住民までは開かない)
        assert restored_ids == ["fusion_1", "ren"]
        assert set(_by_id(released)) == {"fusion_1", "ren", "shiori"}
        back = _by_id(released)["fusion_1"]
        assert back["name"] == before["name"]
        assert back["fusion"]["story"] == before["fusion"]["story"]
        assert [item["resident"]["id"] for item in back["fusion"]["sources"]] == [
            "aoi",
            "tamako",
        ]
        # 融合した住民として過ごした間の会話も、融合する直前のまま戻る
        assert released["chat_histories"]["fusion_1"] == history
        assert set(released["former_residents"]) == {"fusion_2", "aoi", "tamako"}

        again, restored_ids = fusion.release_fusion(released, "fusion_1")
        assert restored_ids == ["aoi", "tamako"]
        assert set(_by_id(again)) == {"aoi", "tamako", "ren", "shiori"}
        assert set(again["former_residents"]) == {"fusion_1", "fusion_2"}

    def test_release_to_originals_returns_everyone_at_once(self):
        state = _fuse(_rich_world(), "aoi", ["tamako"], new_id="fusion_1")
        state = _fuse(state, "fusion_1", ["ren"], new_id="fusion_2")

        released, restored_ids = fusion.release_fusion(
            state, "fusion_2", to_originals=True
        )

        assert restored_ids == ["aoi", "tamako", "ren"]
        assert [resident["id"] for resident in released["residents"]][:3] == [
            "aoi",
            "tamako",
            "ren",
        ]
        assert set(_by_id(released)) == {"aoi", "tamako", "ren", "shiori"}
        # 融合していた住民は、どちらも名前を引けるように残る
        assert set(released["former_residents"]) == {"fusion_1", "fusion_2"}
        stepwise, _ = fusion.release_fusion(state, "fusion_2")
        stepwise, _ = fusion.release_fusion(stepwise, "fusion_1")
        assert released["residents"] == stepwise["residents"]

    def test_every_original_is_kept_however_often_fused(self):
        state = _fuse(_rich_world(), "aoi", ["tamako"], {"aoi": 40, "tamako": 60})
        state = {**state, "day": 3}
        state = _fuse(state, "fusion_1", ["ren"], new_id="fusion_2")
        state = {**state, "day": 5}
        state = _fuse(state, "fusion_2", ["shiori"], new_id="fusion_3")
        fused = _by_id(state)["fusion_3"]
        # 3回重ねても、元の住民は全員ぶんを融合した日の姿で控えている
        assert [
            (item["resident"]["id"], item["weight"], item["fused_day"])
            for item in logic.fusion_originals(fused)
        ] == [
            ("aoi", 10.0, 1),
            ("tamako", 15.0, 1),
            ("ren", 25.0, 3),
            ("shiori", 50.0, 5),
        ]
        assert logic.head_count(state) == 4
        assert logic.known_resident_ids(state) == {
            "fusion_3",
            "fusion_2",
            "fusion_1",
            "aoi",
            "tamako",
            "ren",
            "shiori",
        }

        released, restored_ids = fusion.release_fusion(state, "fusion_3")
        assert restored_ids == ["fusion_2", "shiori"]
        assert logic.head_count(released) == 4

        released, restored_ids = fusion.release_fusion(
            state, "fusion_3", to_originals=True
        )
        assert restored_ids == ["aoi", "tamako", "ren", "shiori"]
        assert set(_by_id(released)) == {"aoi", "tamako", "ren", "shiori"}

    def test_a_full_world_can_fuse_into_one_and_come_back(self):
        state = _world("aoi", "shiori", "tamako", "ren", "ritsu")
        extras = []
        while logic.head_count(state) < HAKONIWA_MAX_RESIDENTS:
            extra = logic.custom_resident(
                name=f"住民{len(extras) + 1}",
                personality="物静かで几帳面。",
                gender="female",
                appearance_text="黒髪のショートヘア",
                base_tags="1girl, black hair, short hair",
            )
            extras.append(extra["id"])
            state = logic.add_resident(state, extra)
        everyone = [resident["id"] for resident in state["residents"]]

        center = everyone[0]
        rest = everyone[1:]
        step = 0
        while rest:
            partners, rest = rest[:2], rest[2:]
            step += 1
            state = _fuse(state, center, partners, new_id=f"fusion_{step}")
            center = f"fusion_{step}"

        # 世界の住民の上限(控えも数える)まで、誰も失わずに1人へ融合できる
        assert [resident["id"] for resident in state["residents"]] == [center]
        originals = logic.fusion_originals(_by_id(state)[center])
        assert [item["resident"]["id"] for item in originals] == everyone
        assert sum(item["weight"] for item in originals) == pytest.approx(100)
        assert logic.head_count(state) == HAKONIWA_MAX_RESIDENTS
        with pytest.raises(HakoniwaError) as error:
            logic.add_resident(
                state,
                logic.custom_resident(
                    name="11人目",
                    personality="明るい。",
                    gender="female",
                    appearance_text="金髪",
                    base_tags="1girl, blonde hair",
                ),
            )
        assert error.value.code == "too_many_residents"
        state = logic.finish_day(state, random.Random(0))
        # 保存し直しても、重ねた融合の内側の控えは減らない
        state = logic.normalize_state(json.loads(json.dumps(state)))
        assert logic.head_count(state) == HAKONIWA_MAX_RESIDENTS

        # 1段ずつ解いていくと、重ねた順の逆に戻っていく
        stepwise = state
        current = center
        while logic.is_fused(_by_id(stepwise).get(current, {})):
            stepwise, restored_ids = fusion.release_fusion(stepwise, current)
            assert logic.head_count(stepwise) == HAKONIWA_MAX_RESIDENTS
            current = restored_ids[0]
        assert [resident["id"] for resident in stepwise["residents"]] == everyone

        released, restored_ids = fusion.release_fusion(state, center, to_originals=True)
        assert restored_ids == everyone
        assert [resident["id"] for resident in released["residents"]] == everyone


class TestHeadCount:
    def test_fused_resident_counts_as_its_sources(self):
        state = _world("aoi", "shiori", "tamako", "ren", "ritsu")
        fused_state = _fuse(state, "aoi", ["tamako", "ren"])
        assert len(fused_state["residents"]) == 3
        assert logic.head_count(fused_state) == 5

    def test_source_cannot_be_added_again_while_fused(self):
        fused_state = _fuse(_rich_world(), "aoi", ["tamako"])
        with pytest.raises(HakoniwaError) as error:
            logic.add_resident(fused_state, logic.preset_resident("aoi"))
        assert error.value.code == "duplicate_resident"


class TestGuards:
    def test_minor_markers_of_a_source_stay_on_the_fused_resident(self):
        state = _world("aoi", "shiori", "ren")
        young = logic.custom_resident(
            name="ミナ",
            personality="元気いっぱい。",
            gender="female",
            appearance_text="",
            base_tags="1girl, short hair",
            age="16歳",
        )
        state = logic.add_resident(state, young)
        assert invite.minor_markers(state, logic.find_resident(state, young["id"]))
        fused_state = _fuse(state, "aoi", [young["id"]])
        fused = _by_id(fused_state)["fusion_1"]
        # 融合した住民の年齢は成人でも、元の住民の目印を引き継ぐ
        assert fused["age"] == "20代後半"
        assert invite.minor_markers(fused_state, fused)

    def test_minor_markers_reach_inside_a_repeated_fusion(self):
        state = _world("aoi", "shiori", "ren")
        young = logic.custom_resident(
            name="ミナ",
            personality="元気いっぱい。",
            gender="female",
            appearance_text="",
            base_tags="1girl, short hair",
            age="16歳",
        )
        state = logic.add_resident(state, young)
        state = _fuse(state, "aoi", [young["id"]], new_id="fusion_1")
        state = _fuse(state, "fusion_1", ["ren"], new_id="fusion_2")
        # 重ねた融合の内側に控えた住民の目印も引き継ぐ
        assert invite.minor_markers(state, _by_id(state)["fusion_2"])

    def test_adult_sources_do_not_add_markers(self):
        fused_state = _fuse(_rich_world(), "aoi", ["tamako"])
        assert not invite.minor_markers(fused_state, _by_id(fused_state)["fusion_1"])

    def test_name_of_a_fused_away_resident_is_still_resolved(self):
        fused_state = _fuse(_rich_world(), "aoi", ["tamako"])
        assert story_text._name_of(fused_state, "tamako", "ja") == "大島 珠子"
        assert story_text._name_of(fused_state, "tamako", "en") != "?"
        assert story_text._name_of(fused_state, "nobody", "ja") == "?"


class TestSingleResidentWorld:
    def _alone(self):
        return _fuse(_world("aoi", "tamako", "ritsu"), "ritsu", ["aoi", "tamako"])

    def test_everyone_can_fuse_into_one(self):
        state = self._alone()
        assert [item["id"] for item in state["residents"]] == ["fusion_1"]
        assert _by_id(state)["fusion_1"]["affinities"] == {}

    def test_daily_groups_are_solo(self):
        groups = logic.choose_groups(self._alone(), random.Random(1))
        assert groups
        assert all(len(group) == 1 for group in groups)

    def test_swap_rule_is_refused_instead_of_crashing(self):
        with pytest.raises(HakoniwaError) as error:
            logic.set_rule(self._alone(), "swap", True, random.Random(1))
        assert error.value.code == "swap_needs_two_residents"


class TestMemoFusion:
    def test_marker_words(self):
        assert fusion.memo_fusion_marked("葵と珠子は融合して1人になっている")
        assert fusion.memo_fusion_marked("Aoi and Tamako MERGE into one")
        assert not fusion.memo_fusion_marked("住民は全員メイドとして過ごす")

    def test_group_status_follows_the_current_residents(self):
        state = {**_rich_world(), "world_memo": "葵と珠子は融合している"}
        state = fusion.set_memo_fusion(
            state, [{"member_ids": ["aoi", "tamako"], "weights": [70, 30], "note": ""}]
        )
        group = fusion.memo_fusion_groups(state)[0]
        assert fusion.resolve_memo_group(state, group) == {
            "resident_ids": ["aoi", "tamako"],
            "weights": {"aoi": 70, "tamako": 30},
            "status": "pending",
            "reason": None,
        }
        fused_state = _fuse(state, "aoi", ["tamako"], origin="memo")
        resolved = fusion.resolve_memo_group(fused_state, group)
        assert resolved["status"] == "applied"
        assert resolved["resident_ids"] == ["fusion_1"]

    def test_unknown_member_makes_the_group_invalid(self):
        state = fusion.set_memo_fusion(
            _rich_world(), [{"member_ids": ["aoi", "nobody"], "weights": []}]
        )
        resolved = fusion.resolve_memo_group(state, state["memo_fusion"]["groups"][0])
        assert (resolved["status"], resolved["reason"]) == ("invalid", "member_missing")

    def test_members_inside_a_repeated_fusion_resolve_to_the_holder(self):
        state = _fuse(_rich_world(), "aoi", ["tamako"], new_id="fusion_1")
        state = _fuse(state, "fusion_1", ["ren"], new_id="fusion_2")
        # 重ねた融合の内側の住民も、いま控えている住民へたどれる
        assert fusion.holder_of(state, "tamako")["id"] == "fusion_2"
        assert fusion.holder_of(state, "fusion_1")["id"] == "fusion_2"
        assert fusion.member_name(state, "tamako", "ja") == "大島 珠子"
        resolved = fusion.resolve_memo_group(
            state, {"member_ids": ["aoi", "tamako"], "weights": []}
        )
        assert resolved["status"] == "applied"
        assert resolved["resident_ids"] == ["fusion_2"]

    def test_missing_note_only_after_the_memo_was_read_again(self):
        state = {**_rich_world(), "world_memo": "葵と珠子は融合している"}
        state = fusion.set_memo_fusion(
            state, [{"member_ids": ["aoi", "tamako"], "weights": [], "note": ""}]
        )
        state = _fuse(state, "aoi", ["tamako"], origin="memo")
        fused = _by_id(state)["fusion_1"]
        assert not fusion.memo_fusion_missing(state, fused)
        # メモを書き換えただけ(読み取り直していない)では、まだ分からない
        rewritten = {**state, "world_memo": "みんな仲良し"}
        assert not fusion.memo_fusion_missing(rewritten, fused)
        # 読み取り直して融合の記述が無いと分かったら、注記を出す(自動では戻さない)
        reread = fusion.set_memo_fusion(rewritten, [])
        assert fusion.memo_fusion_missing(reread, fused)
        assert logic.is_fused(_by_id(reread)["fusion_1"])

    def test_event_fusion_never_reports_a_missing_memo(self):
        state = fusion.set_memo_fusion(_rich_world(), [])
        state = _fuse(state, "aoi", ["tamako"], origin="event")
        assert not fusion.memo_fusion_missing(state, _by_id(state)["fusion_1"])

    def test_memo_fusion_survives_reload(self):
        state = {**_rich_world(), "world_memo": "葵と珠子は融合している"}
        state = fusion.set_memo_fusion(
            state, [{"member_ids": ["aoi", "tamako"], "weights": [70, 30], "note": "x"}]
        )
        assert logic.normalize_state(state)["memo_fusion"] == state["memo_fusion"]
