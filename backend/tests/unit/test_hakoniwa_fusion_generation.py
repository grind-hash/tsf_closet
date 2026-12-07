"""AI箱庭: 融合の計画・融合した住民の説明・世界のメモからの読み取り。"""

from __future__ import annotations

import json

import pytest

from gateway.services import hakoniwa_fusion as fusion
from gateway.services import hakoniwa_generation as gen
from gateway.services import hakoniwa_logic as logic
from gateway.services import hakoniwa_prompts as prompts
from gateway.services.hakoniwa_errors import HakoniwaError

PROFILE = {
    "gender": "female",
    "gender_label": "",
    "age": "30代",
    "job": "配達もこなす喫茶店主",
    "personality": "世話好きで噂好き。知りたいことは調べずにいられない。",
    "pronoun": "あたし",
    "voice": "くだけた口調で、語尾は柔らかい",
    "story": "大学に通いながら配達の仕事を続け、長年喫茶店を営んでいる。",
    "appearance_text": "茶色の髪を後ろで束ねた、落ち着いた雰囲気の女性",
    "base_tags": "1girl, solo, brown hair, ponytail, apron",
}

PLAN = {
    "gender": "female",
    "gender_label": "",
    "age": "30代",
    "job": "配達もこなす喫茶店主",
    "personality": "世話好きで噂好き。知りたいことは調べずにいられない。",
    "pronoun": "あたし",
    "voice": "くだけた口調で、語尾は柔らかい",
    "story": "大学に通いながら配達の仕事を続け、長年喫茶店を営んでいる。",
    "appearance": "茶色の髪を後ろで束ねた、落ち着いた雰囲気の女性",
    "appearance_tags": "brown hair, ponytail, brown eyes, apron",
}


def _world(*preset_ids: str):
    state = logic.new_world_state(
        [logic.preset_resident(preset_id) for preset_id in preset_ids]
    )
    return logic.normalize_state(state)


def _members(state, center, partners, weights=None):
    members = fusion.validate_members(state, center, partners)
    return members, fusion.normalize_weights(members, weights)


def _fused_world(*, origin="event", weights=None):
    """九条 薫・高瀬 葵・大島 珠子が融合し、苑田 蓮が残る世界。"""
    state = _world("ritsu", "aoi", "tamako", "ren")
    members, shares = _members(state, "ritsu", ["aoi", "tamako"], weights)
    return fusion.fuse_residents(
        state,
        members,
        shares,
        PROFILE,
        origin=origin,
        instruction="光に包まれて溶け合う",
        new_id="fusion_1",
        language="ja",
    )


def _listed(user: str) -> list[dict]:
    """計画のプロンプトに載せた、融合する住民の一覧。"""
    body = user.split("Source residents:\n")[1]
    return json.JSONDecoder().raw_decode(body)[0]


def _stub(monkeypatch, *outputs: str) -> list[tuple[str, str]]:
    """文章生成を差し替える。返り値は呼ばれた (system, user) の一覧。"""
    calls: list[tuple[str, str]] = []
    queue = list(outputs)

    async def fake(system, user, *, novelai_model, max_tokens=1400):
        calls.append((system, user))
        return queue.pop(0) if len(queue) > 1 else queue[0]

    monkeypatch.setattr(gen, "_generate_text", fake)
    return calls


async def _plan(state, center, partners, instruction="", weights=None):
    members, shares = _members(state, center, partners, weights)
    outcome = fusion.fusion_outcome(state, members, shares, "ja")
    return await gen.plan_fusion(
        state, members, outcome, instruction, "ja", novelai_model=None
    )


class TestPlanFusion:
    @pytest.mark.asyncio
    async def test_profile_is_cleaned_in_python(self, monkeypatch):
        state = _world("ritsu", "aoi", "tamako")
        _stub(
            monkeypatch,
            json.dumps(
                {
                    **PLAN,
                    "appearance_tags": "2girls, 1boy, solo, multiple girls, "
                    "brown hair, ponytail, apron",
                },
                ensure_ascii=False,
            ),
        )

        profile = await _plan(state, "ritsu", ["aoi", "tamako"])

        # 人数・性別のタグは外し、体の性別のトークンと solo を先頭に置く
        assert profile["base_tags"] == "1girl, solo, brown hair, ponytail, apron"
        assert profile["gender"] == "female"
        assert profile["pronoun"] == "あたし"
        assert profile["story"] == PLAN["story"]
        assert profile["appearance_text"] == PLAN["appearance"]
        assert "name" not in profile

    @pytest.mark.asyncio
    async def test_unknown_pronoun_falls_back_to_the_main_resident(self, monkeypatch):
        state = _world("ritsu", "aoi", "tamako")
        _stub(
            monkeypatch, json.dumps({**PLAN, "pronoun": "わらわ"}, ensure_ascii=False)
        )

        profile = await _plan(
            state,
            "ritsu",
            ["aoi", "tamako"],
            weights={"ritsu": 60, "aoi": 20, "tamako": 20},
        )

        # 元の住民の一人称でも指示の語でもないので、割合が最大の住民(九条 薫)の「僕」にする
        assert profile["pronoun"] == "僕"

    @pytest.mark.asyncio
    async def test_pronoun_named_in_the_instruction_is_kept(self, monkeypatch):
        state = _world("ritsu", "aoi", "tamako")
        _stub(
            monkeypatch, json.dumps({**PLAN, "pronoun": "わらわ"}, ensure_ascii=False)
        )

        profile = await _plan(
            state, "ritsu", ["aoi", "tamako"], instruction="一人称は「わらわ」の姫に"
        )

        assert profile["pronoun"] == "わらわ"

    @pytest.mark.asyncio
    async def test_broken_gender_uses_the_main_body_and_label_needs_the_instruction(
        self, monkeypatch
    ):
        state = _world("ritsu", "aoi")
        _stub(
            monkeypatch,
            json.dumps(
                {**PLAN, "gender": "both", "gender_label": "ふたなり", "pronoun": "僕"},
                ensure_ascii=False,
            ),
        )

        profile = await _plan(state, "ritsu", ["aoi"], weights={"ritsu": 70, "aoi": 30})

        assert profile["gender"] == "male"
        assert profile["base_tags"].startswith("1boy, solo, ")
        # 指示に書かれていない呼び名は通さない
        assert profile["gender_label"] == ""

    @pytest.mark.asyncio
    async def test_gender_label_from_the_instruction_is_kept(self, monkeypatch):
        state = _world("ritsu", "aoi")
        _stub(
            monkeypatch,
            json.dumps({**PLAN, "gender_label": "オトコのコ"}, ensure_ascii=False),
        )

        profile = await _plan(
            state, "ritsu", ["aoi"], instruction="性別の呼び名はオトコのコにする"
        )

        assert profile["gender_label"] == "オトコのコ"

    @pytest.mark.asyncio
    async def test_long_story_is_cut_at_a_sentence(self, monkeypatch):
        state = _world("ritsu", "aoi")
        _stub(
            monkeypatch,
            json.dumps(
                {**PLAN, "story": "配達を続けてきた。" * 60}, ensure_ascii=False
            ),
        )

        profile = await _plan(state, "ritsu", ["aoi"])

        assert len(profile["story"]) <= 300
        assert profile["story"].endswith("。")

    @pytest.mark.asyncio
    async def test_broken_output_fails_without_a_template(self, monkeypatch):
        state = _world("ritsu", "aoi")
        calls = _stub(monkeypatch, "申し訳ありませんが、お答えできません。")

        with pytest.raises(HakoniwaError) as error:
            await _plan(state, "ritsu", ["aoi"])

        assert error.value.code == "fusion_plan_failed"
        # 生成と、形の修復の依頼の2回まで
        assert len(calls) == 2

    @pytest.mark.asyncio
    async def test_japanese_tags_fail(self, monkeypatch):
        state = _world("ritsu", "aoi")
        _stub(
            monkeypatch,
            json.dumps(
                {**PLAN, "appearance_tags": "茶色の髪、ポニーテール"},
                ensure_ascii=False,
            ),
        )

        with pytest.raises(HakoniwaError) as error:
            await _plan(state, "ritsu", ["aoi"])

        assert error.value.code == "fusion_plan_failed"

    @pytest.mark.asyncio
    async def test_prompt_lists_sources_with_shares(self, monkeypatch):
        state = _world("ritsu", "aoi", "tamako")
        calls = _stub(monkeypatch, json.dumps(PLAN, ensure_ascii=False))

        await _plan(
            state,
            "ritsu",
            ["aoi", "tamako"],
            instruction="猫耳を生やす",
            weights={"ritsu": 60, "aoi": 30, "tamako": 10},
        )

        system, user = calls[0]
        listed = _listed(user)
        assert [
            (item["name"], item["share_percent"], item["role"]) for item in listed
        ] == [
            ("九条 薫", 60, "main"),
            ("高瀬 葵", 30, "strong"),
            ("大島 珠子", 10, "light"),
        ]
        assert listed[0]["body_sex"] == "male"
        assert listed[0]["first_person"] == "僕"
        assert "猫耳を生やす" in user
        # 名前は出させない
        assert '"name"' not in system

    @pytest.mark.asyncio
    async def test_scenery_and_other_sex_tags_are_dropped(self, monkeypatch):
        state = _world("ritsu", "aoi", "tamako")
        _stub(
            monkeypatch,
            json.dumps(
                {
                    **PLAN,
                    "appearance_tags": "androgynous, bishounen, male focus, silver hair, "
                    "witch hat, cafe interior, foliage, soft lighting, white background",
                },
                ensure_ascii=False,
            ),
        )

        profile = await _plan(state, "ritsu", ["aoi", "tamako"])

        # 女性の体に合わない性別のタグと、背景・光のタグは立ち絵の土台に残さない
        assert (
            profile["base_tags"] == "1girl, solo, androgynous, silver hair, witch hat"
        )

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("tags", "expected"),
        [
            # 先に書かれた長さにそろえる
            (
                "ash blonde hair, bob cut, long hair, blue eyes",
                "ash blonde hair, bob cut, blue eyes",
            ),
            (
                "long hair, black hair, two-tone hair, bob cut, hime cut",
                "long hair, black hair, two-tone hair, hime cut",
            ),
            # 色が付いたタグは、長さの語だけを外して色を残す
            (
                "very long hair, silver hair, ash blonde bob cut, short brown hair",
                "very long hair, silver hair, ash blonde hair, brown hair",
            ),
            # 長さがぶつかっていないタグ・髪以外の long / short はそのまま
            (
                "shoulder length hair, bob cut, long sleeves, short skirt",
                "shoulder length hair, bob cut, long sleeves, short skirt",
            ),
            (
                "long hair, very long hair, short sleeves, shorts",
                "long hair, very long hair, short sleeves, shorts",
            ),
        ],
    )
    async def test_conflicting_hair_lengths_keep_the_first(
        self, monkeypatch, tags, expected
    ):
        state = _world("ritsu", "aoi", "tamako")
        _stub(
            monkeypatch,
            json.dumps({**PLAN, "appearance_tags": tags}, ensure_ascii=False),
        )

        profile = await _plan(state, "ritsu", ["aoi", "tamako"])

        assert profile["base_tags"] == f"1girl, solo, {expected}"

    @pytest.mark.asyncio
    async def test_quote_marks_are_removed_from_the_texts(self, monkeypatch):
        state = _world("ritsu", "aoi", "tamako")
        _stub(
            monkeypatch,
            json.dumps(
                {**PLAN, "voice": "明るい口調で、語尾を「〜だね」「〜だよ」で締める"},
                ensure_ascii=False,
            ),
        )

        profile = await _plan(state, "ritsu", ["aoi", "tamako"])

        # 「」を残すと、この文を載せた先の生成で出力の JSON が壊れることがある
        assert profile["voice"] == "明るい口調で、語尾を〜だね、〜だよで締める"

    @pytest.mark.asyncio
    async def test_default_sex_follows_a_clear_main_source(self, monkeypatch):
        state = _world("ritsu", "aoi", "tamako")
        calls = _stub(monkeypatch, json.dumps(PLAN, ensure_ascii=False))

        await _plan(
            state,
            "ritsu",
            ["aoi", "tamako"],
            weights={"ritsu": 60, "aoi": 30, "tamako": 10},
        )
        await _plan(state, "ritsu", ["aoi", "tamako"])

        # 割合が主の住民がはっきりしていれば、その体の性別を既定として伝える
        assert "Default sex of the fused body: male" in calls[0][1]
        # 均等なら既定は伝えず、混ぜ方から決めさせる
        assert "Default sex of the fused body" not in calls[1][1]

    @pytest.mark.asyncio
    async def test_sources_use_the_look_and_facts_of_the_moment(self, monkeypatch):
        state = _world("ritsu", "aoi", "tamako")
        state = logic.set_transformation(
            state,
            "aoi",
            {
                "description": "猫耳のメイド",
                "tags": "1girl, silver hair, cat ears, maid",
                "image": "transform_aoi.png",
                "day": 1,
            },
        )
        state, _ = logic.add_reality(
            state, "tamako", "ずっと前から看護師として働いている"
        )
        calls = _stub(monkeypatch, json.dumps(PLAN, ensure_ascii=False))

        await _plan(state, "ritsu", ["aoi", "tamako"])

        listed = {item["name"]: item for item in _listed(calls[0][1])}
        # 姿は最初のタグではなく、変身したいまの姿のタグ。変身の説明も添える
        assert listed["高瀬 葵"]["look_tags"] == "1girl, silver hair, cat ears, maid"
        assert listed["高瀬 葵"]["current_form"] == "猫耳のメイド"
        # 住民の改変は、その住民の常識として渡す
        assert listed["大島 珠子"]["world_facts"] == [
            "ずっと前から看護師として働いている"
        ]
        assert "current_form" not in listed["九条 薫"]
        assert "world_facts" not in listed["九条 薫"]

    @pytest.mark.asyncio
    async def test_refusion_blends_the_fused_resident_as_it_is_now(self, monkeypatch):
        state = _fused_world()
        state = logic.set_transformation(
            state,
            "fusion_1",
            {
                "description": "銀髪の魔女",
                "tags": "1girl, solo, silver hair, witch hat",
                "image": "transform_fusion.png",
                "day": 2,
            },
        )
        calls = _stub(monkeypatch, json.dumps(PLAN, ensure_ascii=False))

        await _plan(state, "fusion_1", ["ren"], weights={"fusion_1": 70, "ren": 30})

        user = calls[0][1]
        listed = _listed(user)
        # 控えている元の住民へは開かず、融合した住民のいまの姿と身の上を1人ぶんとして渡す
        assert [(item["name"], item["share_percent"]) for item in listed] == [
            ("九条 薫", 70),
            ("苑田 蓮", 30),
        ]
        fused = listed[0]
        assert fused["look_tags"] == "1girl, solo, silver hair, witch hat"
        assert fused["current_form"] == "銀髪の魔女"
        assert fused["life"] == PROFILE["story"]
        assert fused["way_of_speaking"] == PROFILE["voice"]
        assert fused["job"] == PROFILE["job"]
        assert "life" not in listed[1]
        assert "高瀬 葵" not in user

    @pytest.mark.asyncio
    async def test_refusion_may_keep_a_stashed_pronoun(self, monkeypatch):
        state = _fused_world()
        _stub(monkeypatch, json.dumps({**PLAN, "pronoun": "僕"}, ensure_ascii=False))

        profile = await _plan(state, "fusion_1", ["ren"])

        # 融合した住民の一人称は「あたし」でも、控えている九条 薫の「僕」を選べる
        assert profile["pronoun"] == "僕"


class TestFusionNote:
    def test_note_names_sources_and_fixes_the_pronoun(self):
        state = _fused_world()
        fused = logic.find_resident(state, "fusion_1")

        note = prompts.fusion_note(fused, "ja")

        for name in ("九条 薫", "高瀬 葵", "大島 珠子"):
            assert name in note
        assert PROFILE["story"] in note
        assert "Always says 'あたし' for the first person" in note
        assert "'僕'" in note and "'私'" in note
        assert "never give them lines" in note
        assert "know that they fused" in note

    def test_note_of_a_repeated_fusion_names_every_original(self):
        state = _fused_world()
        members, shares = _members(
            state, "fusion_1", ["ren"], {"fusion_1": 60, "ren": 40}
        )
        state = fusion.fuse_residents(
            state,
            members,
            shares,
            {**PROFILE, "pronoun": "俺"},
            origin="event",
            instruction="",
            new_id="fusion_2",
            language="ja",
        )

        note = prompts.fusion_note(logic.find_resident(state, "fusion_2"), "ja")

        # 重ねた融合は元の住民まで開き、割合は外側の割合を掛け合わせる
        assert "九条 薫 (as they were on day 1, 20%)" in note
        assert "大島 珠子 (as they were on day 1, 20%)" in note
        assert "苑田 蓮 (as they were on day 1, 40%)" in note
        # 途中の融合した住民の一人称も、使わない語に挙げる
        assert "Always says '俺' for the first person" in note
        assert "'あたし'" in note and "'僕'" in note and "'私'" in note
        # 途中の融合した住民は名前を引き継いでいるので、同じ名前は一度だけ挙げる
        assert (
            "九条 薫, 高瀬 葵, 大島 珠子, 苑田 蓮 are not here as separate residents"
            in note
        )
        # メモの融合で名指しできるのは、元の住民の id
        assert gen.memo_fusion_candidates(state, "ja") == {
            "九条 薫": "ritsu",
            "高瀬 葵": "aoi",
            "大島 珠子": "tamako",
            "苑田 蓮": "ren",
        }

    def test_memo_fusion_is_common_sense(self):
        state = _fused_world(origin="memo")

        note = prompts.fusion_note(logic.find_resident(state, "fusion_1"), "ja")

        assert "it has always been this way" in note
        assert "know that they fused" not in note

    def test_ordinary_resident_has_no_note(self):
        state = _fused_world()

        assert prompts.fusion_note(logic.find_resident(state, "ren"), "ja") == ""

    def test_note_is_in_every_resident_description(self):
        state = _fused_world()
        fused = logic.find_resident(state, "fusion_1")
        ren = logic.find_resident(state, "ren")
        marker = "formed when these residents fused together"

        assert marker in prompts.residents_text(state, "ja")
        assert marker in prompts.resident_profile_text(state, fused, "ja")
        assert marker not in prompts.resident_profile_text(state, ren, "ja")
        _, user = prompts.transform_reaction_prompts(
            state, fused, "光に包まれて溶け合う", [ren], "ja", nsfw=False, fusion=True
        )
        assert marker in user

    def test_reaction_prompt_describes_the_fusion_moment(self):
        state = _fused_world()
        fused = logic.find_resident(state, "fusion_1")
        ren = logic.find_resident(state, "ren")

        system, user = prompts.transform_reaction_prompts(
            state, fused, "", [ren], "ja", nsfw=False, fusion=True
        )

        assert "melted together into one single resident" in system
        assert "just formed from 九条 薫, 高瀬 葵, 大島 珠子" in user
        assert "instruction for the fusion" not in user


class TestFusionReaction:
    @pytest.mark.asyncio
    async def test_failure_falls_back_to_the_fusion_template(self, monkeypatch):
        state = _fused_world()
        fused = logic.find_resident(state, "fusion_1")
        ren = logic.find_resident(state, "ren")
        _stub(monkeypatch, "not json")

        event = await gen.generate_transform_reaction(
            state, fused, "", [ren], "ja", novelai_model=None, nsfw=False, fusion=True
        )

        assert event["source"] == "template"
        assert event["title"] == "ひとつになって"
        assert event["participants"] == ["fusion_1", "ren"]
        assert {line["speaker"] for line in event["lines"]} == {"fusion_1", "ren"}

    @pytest.mark.asyncio
    async def test_solo_template_when_nobody_else_is_there(self, monkeypatch):
        state = _fused_world()
        fused = logic.find_resident(state, "fusion_1")
        _stub(monkeypatch, "not json")

        event = await gen.generate_transform_reaction(
            state, fused, "", [], "ja", novelai_model=None, nsfw=False, fusion=True
        )

        assert event["participants"] == ["fusion_1"]
        assert [line["speaker"] for line in event["lines"]] == ["fusion_1"]


class TestPlanMemoFusion:
    @pytest.mark.asyncio
    async def test_names_become_resident_ids(self, monkeypatch):
        state = {
            **_world("ritsu", "aoi", "tamako", "ren"),
            "world_memo": "薫と葵は融合している",
        }
        calls = _stub(
            monkeypatch,
            '{"fusions": [{"members": ["九条 薫", "高瀬葵", "管理人"], '
            '"weights": [70, 30, 10], "note": "猫耳の姿"}]}',
        )

        groups = await gen.plan_memo_fusion(state, "ja", novelai_model=None)

        # 一覧に無い名前は外し、空白の違いは同じ名前とみなす
        assert groups == [
            {"member_ids": ["ritsu", "aoi"], "weights": [70, 30], "note": "猫耳の姿"}
        ]
        assert "九条 薫" in calls[0][1]

    @pytest.mark.asyncio
    async def test_groups_need_two_residents_and_do_not_share_one(self, monkeypatch):
        state = {**_world("ritsu", "aoi", "tamako", "ren"), "world_memo": "融合"}
        _stub(
            monkeypatch,
            '{"fusions": [{"members": ["九条 薫", "高瀬 葵"], "weights": [], "note": ""}, '
            '{"members": ["高瀬 葵", "大島 珠子"], "weights": [], "note": ""}, '
            '{"members": ["苑田 蓮", "大島 珠子"], "weights": ["多め", 1], "note": ""}]}',
        )

        groups = await gen.plan_memo_fusion(state, "ja", novelai_model=None)

        assert [group["member_ids"] for group in groups] == [
            ["ritsu", "aoi"],
            ["ren", "tamako"],
        ]
        # 数でない割合は捨てる(均等に混ぜる)
        assert groups[1]["weights"] == []

    @pytest.mark.asyncio
    async def test_stashed_residents_are_named_by_their_own_ids(self, monkeypatch):
        state = {**_fused_world(), "world_memo": "葵と蓮は融合している"}
        calls = _stub(
            monkeypatch,
            '{"fusions": [{"members": ["高瀬 葵", "苑田 蓮"], "weights": [], "note": ""}]}',
        )

        groups = await gen.plan_memo_fusion(state, "ja", novelai_model=None)

        assert groups[0]["member_ids"] == ["aoi", "ren"]
        # 控えている住民の名前も候補に出す(融合した住民の名前は元の住民と重なる)
        listed = json.loads(calls[0][1].split("Residents: ")[1].split("\nMemo:")[0])
        assert listed == ["九条 薫", "高瀬 葵", "大島 珠子", "苑田 蓮"]
        resolved = fusion.resolve_memo_group(state, groups[0])
        assert resolved["resident_ids"] == ["fusion_1", "ren"]
        assert resolved["status"] == "pending"

    @pytest.mark.asyncio
    async def test_no_memo_means_no_generation(self, monkeypatch):
        calls = _stub(monkeypatch, '{"fusions": []}')

        groups = await gen.plan_memo_fusion(
            _world("ritsu", "aoi"), "ja", novelai_model=None
        )

        assert groups == []
        assert calls == []

    @pytest.mark.asyncio
    async def test_broken_output_fails(self, monkeypatch):
        state = {**_world("ritsu", "aoi"), "world_memo": "融合"}
        _stub(monkeypatch, "わかりません")

        with pytest.raises(HakoniwaError) as error:
            await gen.plan_memo_fusion(state, "ja", novelai_model=None)

        assert error.value.code == "memo_fusion_failed"
