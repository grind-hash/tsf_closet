"""AI箱庭の関わり方: 世界のメモ・掟の相性・介入・会話の変身指示の判定・タッチ。"""

from __future__ import annotations

import random

import pytest

from gateway.services import hakoniwa_logic as logic
from gateway.services import hakoniwa_play as play
from gateway.services import hakoniwa_story as story
from gateway.services.hakoniwa_errors import HakoniwaError
from gateway.services.hakoniwa_generation import touch_tone
from gateway.services.hakoniwa_prompts import (
    active_rules_text,
    chat_reply_prompts,
    confrontation_prompts,
    event_user_prompt,
    greeting_prompts,
    touch_prompts,
)


def _world(ids=("aoi", "ren")):
    return logic.new_world_state([logic.preset_resident(pid) for pid in ids])


def test_world_memo_is_added_only_when_written():
    state = _world()
    group = tuple(state["residents"])
    assert "Highest-priority" not in event_user_prompt(state, group, "ja", nsfw=False)

    state = {**state, "world_memo": play.validate_world_memo(" 全員が敬語で話す ")}
    text = event_user_prompt(state, group, "ja", nsfw=False)
    assert text.endswith("全員が敬語で話す")
    with pytest.raises(HakoniwaError):
        play.validate_world_memo("あ" * 1001)


def test_player_name_is_one_line_and_limited():
    assert play.validate_player_name("  ユウ \n 太郎 ") == "ユウ 太郎"
    assert play.validate_player_name("") == ""
    with pytest.raises(HakoniwaError) as caught:
        play.validate_player_name("あ" * 21)
    assert caught.value.code == "invalid_player_name"

    state = logic.normalize_state({**_world(), "player_name": " ユウ\n" + "あ" * 40})
    assert len(state["player_name"]) == 20
    assert state["player_name"].startswith("ユウ あ")
    assert play.player_name(logic.normalize_state(_world())) == ""


def _direct_prompts(state):
    resident = state["residents"][0]
    return [
        greeting_prompts(state, resident, "ja", nsfw=False)[0],
        touch_prompts(state, resident, "head", "ja", nsfw=False)[0],
        chat_reply_prompts(state, resident, [], "こんにちは", "ja", nsfw=False)[0],
    ]


def test_direct_talk_addresses_the_player_not_a_housemate():
    # 一言・タッチ・会話: 相手はプレイヤーで、同居人へ挨拶しない。名前が無ければ「あなた」
    for prompt in _direct_prompts(_world()):
        assert "is the player, not a housemate" in prompt
        assert "do not greet or call out to a housemate" in prompt
        assert "the player has no name in this world" in prompt
        assert "「あなた」" in prompt
        assert "「書き手」 or 「書き手さん」" in prompt

    named = {**_world(), "player_name": "ユウ"}
    for prompt in _direct_prompts(named):
        assert 'the residents know the player as "ユウ"' in prompt
        assert "「ユウさん」" in prompt
        assert "has no name in this world" not in prompt


def test_player_address_in_events_only_when_residents_know_the_player():
    # 出来事: 住民がプレイヤーを知っている(顔なじみ・公認後)ときだけ、呼び方を添える
    state = {**_world(), "player_name": "ユウ", "player_presence": "hidden"}
    group = tuple(state["residents"])
    assert "How to call the player" not in event_user_prompt(
        state, group, "ja", nsfw=False
    )

    acknowledged = {**state, "dissonance_acknowledged": True}
    text = event_user_prompt(acknowledged, group, "ja", nsfw=False)
    assert 'the residents know the player as "ユウ"' in text
    assert "is the player, not a housemate" not in text

    # 顔なじみの世界は最初から知っている。違和感を使わなくても呼び方は添える
    known = {**state, "player_presence": "known"}
    assert 'the residents know the player as "ユウ"' in event_user_prompt(
        known, group, "ja", nsfw=False
    )
    known_off = {**known, "dissonance_enabled": False}
    assert 'the residents know the player as "ユウ"' in event_user_prompt(
        known_off, group, "ja", nsfw=False
    )
    hidden_off = {**state, "dissonance_enabled": False}
    assert "How to call the player" not in event_user_prompt(
        hidden_off, group, "ja", nsfw=False
    )

    # 対面の出来事は、公認の前でもプレイヤーへ呼びかけるので必ず添える
    system, _ = confrontation_prompts(state, (group[0], group[1]), "ja", nsfw=False)
    assert 'the residents know the player as "ユウ"' in system
    assert "the writer" not in system


def test_synergy_text_and_card_view():
    state = logic.set_rule(_world(), "dress", True, random.Random(0))
    assert "Rule combinations" not in active_rules_text(state, "ja")
    cards = play.card_synergies(state, "dress", "ja")
    assert {card["with_id"] for card in cards} == {"swap", "ojousama"}
    assert not any(card["active"] for card in cards)

    state = logic.set_rule(state, "ojousama", True, random.Random(0))
    assert "compete in graceful manners" in active_rules_text(state, "ja")
    active = [c for c in play.card_synergies(state, "dress", "ja") if c["active"]]
    assert active[0]["label"] == "お嬢様のドレスパーティ"


def test_intervention_choices_follow_the_world():
    state = {**_world(), "player_presence": "hidden"}
    assert play.available_interventions(state) == ["watch", "nudge", "rewrite"]

    transformed = logic.set_transformation(
        state, "aoi", {"description": "d", "tags": "t", "image": "i.png", "day": 1}
    )
    assert play.available_interventions(transformed)[1] == "adaptation_care"
    stirring = {**transformed, "dissonance": 25}
    assert play.available_interventions(stirring)[2] == "dissonance_push"
    assert (
        play.available_interventions({**stirring, "dissonance_enabled": False})[2]
        == "rewrite"
    )
    # 顔なじみの世界は最初から知られているので、違和感を煽る介入は出さない
    assert (
        play.available_interventions({**stirring, "player_presence": "known"})[2]
        == "rewrite"
    )

    with pytest.raises(HakoniwaError):
        play.set_intervention(state, "dissonance_push")
    chosen = play.set_intervention(transformed, "adaptation_care")
    assert play.pending_intervention(chosen) == "adaptation_care"
    # 状況が変わって選べなくなった介入は効かせない
    assert play.pending_intervention(logic.clear_transformation(chosen, "aoi")) is None
    assert play.pending_intervention(play.set_intervention(state, "watch")) is None


def test_arc_boost_raises_affinity_between_arc_members():
    state = _world(("aoi", "tamako", "ren"))
    for resident in state["residents"]:
        if resident["id"] in ("aoi", "tamako"):
            other = "tamako" if resident["id"] == "aoi" else "aoi"
            resident["affinities"][other] = 25
    state = story.refresh_story_arcs(state)
    assert play.available_interventions(state)[1] == "arc_boost"

    boosted = play.boost_arc_relationships(state)

    assert logic.find_resident(boosted, "aoi")["affinities"]["tamako"] == 28
    assert (
        logic.find_resident(boosted, "aoi")["affinities"]["ren"]
        == (logic.find_resident(state, "aoi")["affinities"]["ren"])
    )


@pytest.mark.parametrize(
    ("message", "action"),
    [
        ("メイド服に着替えて", "transform"),
        ("髪を銀色のロングにして", "transform"),
        ("Please put on a maid outfit", "transform"),
        ("Transform into a magical girl", "transform"),
        ("ニット帽と手編みのマフラーを装備して", "transform"),
        ("冬らしくマフラーを巻いて", "transform"),
        ("元に戻して", "clear"),
        ("Change back, please", "clear"),
        ("メイド服を着てるの？", "none"),
        ("ニット帽を被ってるんだね", "none"),
        ("その服にしてるんだね、似合ってる", "none"),
        ("You wear that well", "none"),
        ("おはよう、今日もいい天気だね", "none"),
    ],
)
def test_detect_chat_alteration(message, action):
    assert play.detect_chat_alteration(message)["action"] == action


def test_alteration_candidate_only_for_look_related_statements():
    assert play.alteration_candidate("その服、もっと派手なのがいいな")
    # 命令形でない書き方(〜を装備する)も分類に回す
    assert play.alteration_candidate(
        "冬にぴったりのニット帽と手編みのマフラーを装備する"
    )
    assert not play.alteration_candidate("その服、どこで買ったの？")
    assert not play.alteration_candidate("おはよう")


def test_touch_mood_and_tone():
    state = _world()
    aoi = logic.find_resident(state, "aoi")
    assert play.touch_mood_delta({**aoi, "mood": 50}, "head") == 2
    assert play.touch_mood_delta({**aoi, "mood": 50}, "lower") == -3
    assert play.touch_mood_delta({**aoi, "mood": 80}, "chest") == 1
    with pytest.raises(HakoniwaError):
        play.validate_touch_part("feet")

    dressed = logic.set_rule(state, "dress", True, random.Random(0))
    assert touch_tone(dressed, logic.find_resident(dressed, "ren"), "chest") == (
        "confused"
    )
    assert touch_tone(dressed, {**aoi, "mood": 80}, "chest") == "tolerant"


def test_chat_history_is_trimmed_and_forgotten_with_the_resident():
    state = _world(("aoi", "ren", "tamako"))
    for index in range(45):
        state = play.append_chat(state, "aoi", [{"role": "player", "text": str(index)}])

    history = play.chat_history(state, "aoi")
    assert len(history) == 40
    assert history[0]["text"] == "5"
    assert "aoi" not in logic.remove_resident(state, "aoi")["chat_histories"]
    assert logic.normalize_state(state)["chat_histories"]["aoi"] == history


def test_japanese_output_drops_simplified_characters_only():
    from gateway.services.hakoniwa_text import normalize_output

    text = "违和感があって、全然违う。镜に映る颜を见た。机の上の叶わない夢"
    assert normalize_output(text, "ja") == (
        "違和感があって、全然違う。鏡に映る顔を見た。机の上の叶わない夢"
    )
    assert normalize_output("违", "en") == "违"


def test_swap_note_names_the_pronoun_to_keep():
    from gateway.services.hakoniwa_prompts import residents_text

    state = logic.set_rule(_world(), "swap", True, random.Random(0))
    text = residents_text(state, "ja")
    assert "Still says their own first person '私', never 苑田 蓮's '俺'." in text


# --- プレイヤーへの好感度 ---


def test_player_affinity_defaults_clamps_and_tiers():
    state = _world()
    assert all(resident["player_affinity"] == 0 for resident in state["residents"])

    raw = {**state, "residents": [dict(r) for r in state["residents"]]}
    raw["residents"][0]["player_affinity"] = 99
    raw["residents"][1]["player_affinity"] = "x"
    normalized = logic.normalize_state(raw)
    assert [r["player_affinity"] for r in normalized["residents"]] == [50, 0]
    old = {**state, "residents": [dict(r) for r in state["residents"]]}
    del old["residents"][0]["player_affinity"]
    assert logic.normalize_state(old)["residents"][0]["player_affinity"] == 0

    moved = play.adjust_player_affinity(state, "aoi", -80)
    assert logic.find_resident(moved, "aoi")["player_affinity"] == -50
    assert logic.find_resident(state, "aoi")["player_affinity"] == 0

    tiers = {
        -25: "hostile",
        -24: "wary",
        -6: "wary",
        -5: "neutral",
        10: "neutral",
        11: "friendly",
        29: "friendly",
        30: "close",
    }
    for value, tier in tiers.items():
        assert play.player_affinity_tier({"player_affinity": value}) == tier
    assert play.clamp_talk_affinity_delta(7) == 3
    assert play.clamp_talk_affinity_delta("-9") == -3
    assert play.clamp_talk_affinity_delta(None) == 0


def test_touch_follows_player_affinity():
    state = _world()
    aoi = {**logic.find_resident(state, "aoi"), "mood": 50}
    fond = {**aoi, "player_affinity": 30}
    averse = {**aoi, "player_affinity": -30}

    assert touch_tone(state, fond, "chest") == "fond"
    assert touch_tone(state, fond, "head") == "fond"
    assert touch_tone(state, averse, "lower") == "averse"
    assert touch_tone(state, averse, "head") == "averse"
    assert touch_tone(state, aoi, "chest") == "standard"
    # 好きな相手なら気分がふつうでも受け入れ側、嫌いなら頭でも上がらない
    assert play.touch_mood_delta(fond, "chest") == 1
    assert play.touch_mood_delta(fond, "lower") == 0
    assert play.touch_mood_delta(averse, "head") == 0
    assert play.touch_mood_delta(averse, "chest") == -2

    close_state = {
        **state,
        "residents": [fond if r["id"] == "aoi" else r for r in state["residents"]],
    }
    _, user = touch_prompts(close_state, fond, "chest", "ja", nsfw=False)
    assert "Do not show disgust" in user
    assert "Your feelings toward the player: you are very fond of them" in user
    _, user = touch_prompts(state, averse, "chest", "ja", nsfw=False)
    assert "open disgust" in user

    # 元男性の戸惑いは好感度より先(この姿で触られる戸惑いを残す)
    dressed = logic.set_rule(state, "dress", True, random.Random(0))
    ren = {**logic.find_resident(dressed, "ren"), "player_affinity": 40}
    assert touch_tone(dressed, ren, "chest") == "confused"


def test_chat_reply_is_longer_and_cut_at_a_sentence_end():
    from gateway.consts.hakoniwa_play import HAKONIWA_CHAT_REPLY_MAX
    from gateway.services.hakoniwa_generation import _clean_chat_reply

    state = _world()
    aoi = logic.find_resident(state, "aoi")
    system, _ = chat_reply_prompts(state, aoi, [], "やあ", "ja", nsfw=False)
    assert "usually three to six sentences" in system
    assert f"at most {HAKONIWA_CHAT_REPLY_MAX // 2} characters" in system

    sentence = "今日はいい天気だね。"
    long_reply = sentence * (HAKONIWA_CHAT_REPLY_MAX // len(sentence) + 5)
    cut = _clean_chat_reply(long_reply)
    assert cut is not None
    assert len(cut) <= HAKONIWA_CHAT_REPLY_MAX
    assert cut.endswith("。")
    assert _clean_chat_reply("「" + "あ" * 700 + "」") == "あ" * HAKONIWA_CHAT_REPLY_MAX
    assert _clean_chat_reply('{"reply": "x"}') is None


def test_player_impression_is_read_and_clamped():
    from gateway.services.hakoniwa_generation import _parse_impression
    from gateway.services.hakoniwa_prompts import player_impression_prompts

    assert _parse_impression('{"delta": 2}') == 2
    assert _parse_impression('考えた結果 {"delta": -8}') == -3
    assert _parse_impression("great") == 0
    assert _parse_impression('{"delta": "a lot"}') == 0

    state = _world()
    aoi = logic.find_resident(state, "aoi")
    history = [{"role": "resident", "text": "おはよう"}]
    system, user = player_impression_prompts(state, aoi, history, "かわいいね", "ja")
    assert '{"delta": an integer from -3 to 3}' in system
    assert "The player's latest message: かわいいね" in user
    assert "高瀬 葵: おはよう" in user


def test_chat_entries_keep_the_day_and_events_read_only_recent_talks():
    state = {**_world(), "day": 1}
    state = play.append_chat(state, "aoi", [{"role": "player", "text": "1日目"}])
    state = {**state, "day": 3}
    state = play.append_chat(
        state,
        "aoi",
        [
            {"role": "player", "text": "ニットに着替える"},
            {"role": "resident", "text": "すごく気に入ったよ"},
        ],
    )
    assert [entry["day"] for entry in play.chat_history(state, "aoi")] == [1, 3, 3]
    # 2日前の会話は渡さない。日の無い古い履歴は直近として扱う
    assert [e["text"] for e in play.recent_chat_for_events(state, "aoi")] == [
        "ニットに着替える",
        "すごく気に入ったよ",
    ]
    legacy = {
        **state,
        "chat_histories": {"aoi": [{"role": "player", "text": "昔の会話"}]},
    }
    assert play.recent_chat_for_events(legacy, "aoi") == [
        {"role": "player", "text": "昔の会話"}
    ]
    for index in range(10):
        state = play.append_chat(state, "aoi", [{"role": "player", "text": str(index)}])
    assert len(play.recent_chat_for_events(state, "aoi")) == 6


def test_greeting_is_in_the_chat_context_but_not_in_events():
    state = {**_world(), "player_name": "はっしゅ"}
    state = play.append_chat(state, "aoi", [{"role": "player", "text": "やあ"}])
    state = play.append_chat_aside(
        state,
        "aoi",
        {"role": "resident", "kind": "greeting", "text": "このブラウス、窮屈だなぁ"},
    )
    # 続けて押した一言は前の一言を置き換える
    state = play.append_chat_aside(
        state,
        "aoi",
        {"role": "resident", "kind": "touch", "text": "ひゃっ、くすぐったい"},
    )
    assert [entry["text"] for entry in play.chat_history(state, "aoi")] == [
        "やあ",
        "ひゃっ、くすぐったい",
    ]
    state = play.append_chat_aside(
        state,
        "aoi",
        {"role": "resident", "kind": "greeting", "text": "このブラウス、窮屈だなぁ"},
    )
    assert [e["text"] for e in play.recent_chat_for_events(state, "aoi")] == ["やあ"]

    resident = logic.find_resident(state, "aoi")
    system, user = chat_reply_prompts(
        state,
        resident,
        play.chat_history(state, "aoi"),
        "今着てる服、窮屈かな？",
        "ja",
        nsfw=False,
    )
    assert "(a passing remark when greeted): このブラウス、窮屈だなぁ" in user
    assert "Stay consistent with what you yourself said earlier" in system


def test_event_prompt_keeps_feelings_from_talks_and_speech_style():
    state = {**_world(("aoi", "tamako")), "player_name": "はっしゅ"}
    group = tuple(state["residents"])
    plain = event_user_prompt(state, group, "ja", nsfw=False)
    assert "Recent talks with the player" not in plain
    # プリセットの一言を口調の手本として JSON の文字列で渡す
    assert (
        'Speech style sample (match this tone; do not reuse the line): "あらあら'
        in (plain)
    )

    state = play.append_chat(
        state,
        "tamako",
        [
            {"role": "player", "text": "ワンピースに着替える"},
            {"role": "resident", "text": "嫌じゃないわ。気に入ったの"},
        ],
    )
    text = event_user_prompt(state, group, "ja", nsfw=False)
    assert "大島 珠子 talking with the player:" in text
    assert '{"speaker": "はっしゅ", "text": "ワンピースに着替える"}' in text
    assert '{"speaker": "大島 珠子", "text": "嫌じゃないわ。気に入ったの"}' in text
    assert "do not make them complain about it or want to change back" in text


def test_chat_reply_does_not_pretend_and_classifier_reads_plain_forms():
    from gateway.services.hakoniwa_prompts import alteration_prompts

    state = _world()
    aoi = logic.find_resident(state, "aoi")
    system, _ = chat_reply_prompts(
        state, aoi, [], "マフラーを装備する", "ja", nsfw=False
    )
    assert "do not act as if you are already wearing or have become it" in system
    system, _ = alteration_prompts("マフラーを装備する", "高瀬 葵", "the usual look")
    assert "「〜を装備する」" in system
    assert "hats, scarves" in system


def test_unseen_player_is_a_voice_until_the_residents_know_them():
    from gateway.services.hakoniwa_prompts import transform_reaction_prompts

    state = {**_world(), "player_name": "はっしゅ", "player_presence": "hidden"}
    aoi = logic.find_resident(state, "aoi")

    system, _ = chat_reply_prompts(state, aoi, [], "やあ", "ja", nsfw=False)
    assert "a voice coming from nowhere" in system
    assert "doubt your ears" in system
    # 名前を知らないので、名前では呼ばせない
    assert "はっしゅ" not in system
    probing, _ = chat_reply_prompts(
        {**state, "dissonance": 60}, aoi, [], "やあ", "ja", nsfw=False
    )
    assert "ask who or what it is" in probing
    greeting, _ = greeting_prompts(
        {**state, "dissonance_enabled": False}, aoi, "ja", nsfw=False
    )
    assert "A voice coming from nowhere" in greeting
    assert "grown a little used" in greeting
    touch, _ = touch_prompts(state, aoi, "head", "ja", nsfw=False)
    assert "Something invisible" in touch
    reaction, _ = transform_reaction_prompts(
        state, aoi, "メイド服", [], "ja", nsfw=False
    )
    assert "inexplicable phenomenon" in reaction

    for known in (
        {**state, "player_presence": "known"},
        {**state, "dissonance_acknowledged": True},
    ):
        system, _ = chat_reply_prompts(known, aoi, [], "やあ", "ja", nsfw=False)
        assert "the one who watches over and rewrites this world" in system
        assert "voice coming from nowhere" not in system
        assert "はっしゅ" in system
        reaction, _ = transform_reaction_prompts(
            known, aoi, "メイド服", [], "ja", nsfw=False
        )
        assert "The residents know the player did it" in reaction


def test_transform_reaction_reads_the_transformed_resident_talk():
    from gateway.services.hakoniwa_prompts import transform_reaction_prompts

    state = {**_world(), "player_name": "はっしゅ"}
    aoi = logic.find_resident(state, "aoi")
    _, plain = transform_reaction_prompts(state, aoi, "巫女", [], "ja", nsfw=False)
    assert "Recent talks" not in plain
    assert "wish being granted" not in plain

    talked = play.append_chat(
        state,
        "aoi",
        [
            {"role": "player", "text": "巫女に変身できるけど、する？"},
            {"role": "resident", "text": "ちょっとだけ試してみたいです"},
        ],
    )
    # 居合わせた住民とプレイヤーの会話は渡さない(本人の会話だけ)
    talked = play.append_chat(talked, "ren", [{"role": "player", "text": "別の話"}])
    ren = logic.find_resident(talked, "ren")
    _, user = transform_reaction_prompts(talked, aoi, "巫女", [ren], "ja", nsfw=False)
    assert "ちょっとだけ試してみたいです" in user
    assert "別の話" not in user
    assert "wish being granted" in user
    assert "knows who did it" in user
    # 承知していた場合は、元男性の戸惑いの指示より優先させるので後ろに置く
    assert user.index("Recent talks") < user.index("wish being granted")

    _, hidden = transform_reaction_prompts(
        {**talked, "player_presence": "hidden"}, aoi, "巫女", [], "ja", nsfw=False
    )
    assert "the mysterious voice offered it" in hidden

    _, reality = transform_reaction_prompts(
        talked, aoi, "巫女", [], "ja", nsfw=False, reality=True
    )
    assert "Recent talks" not in reality
    assert "wish being granted" not in reality


def test_event_premise_and_talks_follow_player_presence():
    state = {**_world(), "player_name": "はっしゅ"}
    group = tuple(state["residents"])
    known = event_user_prompt(state, group, "ja", nsfw=False)
    assert "openly know the player" in known
    known_off = event_user_prompt(
        {**state, "dissonance_enabled": False}, group, "ja", nsfw=False
    )
    assert "not the player's doing" in known_off

    hidden = {**state, "player_presence": "hidden"}
    assert "Premise" not in event_user_prompt(hidden, group, "ja", nsfw=False)
    hidden = play.append_chat(hidden, "aoi", [{"role": "player", "text": "こんにちは"}])
    text = event_user_prompt(hidden, group, "ja", nsfw=False)
    assert "高瀬 葵 hearing a mysterious voice:" in text
    assert '{"speaker": "(the voice)", "text": "こんにちは"}' in text


def test_transform_impression_reads_wishes_from_the_talk():
    from gateway.services.hakoniwa_prompts import transform_impression_prompts

    state = _world()
    aoi = logic.find_resident(state, "aoi")
    history = [{"role": "resident", "text": "ニットを着てみたいな"}]
    system, user = transform_impression_prompts(
        state, aoi, history, "ニットに着替える", "ja"
    )
    assert "exactly what they wished for" in system
    assert '{"delta": an integer from -3 to 3}' in system
    assert "高瀬 葵: ニットを着てみたいな" in user
    assert "changed their look on the spot: ニットに着替える" in user


def test_gender_label_is_shown_in_prompts_and_body_stays():
    state = _world(("aoi", "ritsu"))
    state = logic.update_resident(state, "ritsu", {"gender_label": "オトコのコ"})
    ritsu = logic.find_resident(state, "ritsu")
    system, user = chat_reply_prompts(state, ritsu, [], "やあ", "ja", nsfw=False)
    assert 'man; called "オトコのコ" as a gender in this world' in user
    assert logic.resident_gender(ritsu) == "male"
    events = event_user_prompt(state, tuple(state["residents"]), "ja", nsfw=False)
    assert 'called "オトコのコ" as a gender in this world' in events


def test_intimacy_counts_both_sides_and_survives_normalization():
    state = {**_world(("aoi", "ren", "ritsu")), "day": 4}
    state = logic.add_intimacy(
        state, [("aoi", "ren"), ("ren", "aoi"), ("aoi", "player")], 4
    )
    aoi = logic.find_resident(state, "aoi")
    ren = logic.find_resident(state, "ren")
    # 同じ組は1つの出来事で1回だけ数える
    assert logic.intimacy_count(aoi, "ren") == 1
    assert logic.intimacy_count(ren, "aoi") == 1
    assert aoi["intimacy"]["player"] == {"count": 1, "first_day": 4}
    state = logic.add_intimacy({**state, "day": 6}, [("aoi", "ren")], 6)
    assert logic.find_resident(state, "aoi")["intimacy"]["ren"] == {
        "count": 2,
        "first_day": 4,
    }

    # 外した住民の記録は消え、壊れた値は読み込みで落とす
    state = logic.remove_resident(state, "ren")
    assert "ren" not in logic.find_resident(state, "aoi")["intimacy"]
    broken = logic.normalize_state(
        {
            **state,
            "residents": [
                {**r, "intimacy": {"player": {"count": "x"}, "ghost": {"count": 2}}}
                if r["id"] == "aoi"
                else r
                for r in state["residents"]
            ],
        }
    )
    assert logic.find_resident(broken, "aoi")["intimacy"] == {}


def test_intimacy_is_told_to_prompts_only_in_nsfw():
    state = {**_world(("aoi", "ren")), "player_name": "はっしゅ"}
    state = logic.set_resident_relations(
        state, "aoi", intimacy={"ren": 12, "player": 1}
    )
    aoi = logic.find_resident(state, "aoi")
    _, nsfw_user = chat_reply_prompts(state, aoi, [], "やあ", "ja", nsfw=True)
    assert (
        "Sexual history (a fact of this world): with 苑田 蓮 12 times, "
        "with the player 1 time." in nsfw_user
    )
    _, safe_user = chat_reply_prompts(state, aoi, [], "やあ", "ja", nsfw=False)
    assert "Sexual history" not in safe_user
    group = tuple(state["residents"])
    assert "with 高瀬 葵 12 times" in event_user_prompt(state, group, "ja", nsfw=True)
    assert "Sexual history" not in event_user_prompt(state, group, "ja", nsfw=False)


def test_event_intimate_pairs_are_counted_for_participants_only():
    state = {**_world(("aoi", "ren", "ritsu")), "day": 2}
    event = {
        "title": "t",
        "narration": "n",
        "lines": [{"speaker": "aoi", "text": "…"}],
        "participants": ["aoi", "ren"],
        "intimate_pairs": [["aoi", "ren"], ["aoi", "ritsu"], ["ren", "ren"]],
    }
    state = logic.apply_event(state, event, random.Random(0))
    assert logic.intimacy_count(logic.find_resident(state, "aoi"), "ren") == 1
    assert logic.intimacy_count(logic.find_resident(state, "ren"), "aoi") == 1
    assert logic.find_resident(state, "aoi")["intimacy"].get("ritsu") is None
    assert state["events"][-1]["intimate_pairs"] == [["aoi", "ren"]]


def test_invite_options_follow_affinity_nsfw_body_and_minor_markers():
    from gateway.services import hakoniwa_invite as invites

    state = {**_world(("aoi", "ritsu")), "day": 3}
    state = logic.set_resident_relations(state, "aoi", player_affinity=29)
    assert (
        invites.invite_options(state, logic.find_resident(state, "aoi"), nsfw=True)
        is None
    )

    state = logic.set_resident_relations(state, "aoi", player_affinity=30)
    aoi = logic.find_resident(state, "aoi")
    assert invites.invite_options(state, aoi, nsfw=False) == {
        "kinds": ["date"],
        "genders": ["female", "male"],
    }
    assert invites.invite_options(state, aoi, nsfw=True)["kinds"] == [
        "date",
        "intimate",
    ]

    state = logic.set_resident_relations(state, "ritsu", player_affinity=50)
    ritsu = logic.find_resident(state, "ritsu")
    assert invites.invite_options(state, ritsu, nsfw=True)["genders"] == ["female"]

    # 1日1回まで(受けるときの再確認では見ない)
    state = invites.mark_invited(state, "aoi")
    aoi = logic.find_resident(state, "aoi")
    assert invites.invite_options(state, aoi, nsfw=True) is None
    assert invites.invite_options(state, aoi, nsfw=True, today=False) is not None

    # 未成年を思わせる目印があればエッチの誘いは出さない
    young = logic.update_resident(
        state, "ritsu", {"appearance_text": "ランドセルを背負った姿"}
    )
    options = invites.invite_options(
        young, logic.find_resident(young, "ritsu"), nsfw=True
    )
    assert options["kinds"] == ["date"]

    hidden = {**state, "player_presence": "hidden"}
    assert (
        invites.invite_options(hidden, logic.find_resident(hidden, "ritsu"), nsfw=True)
        is None
    )


def test_clean_invite_keeps_only_allowed_kinds_and_a_line():
    from gateway.services.hakoniwa_generation import clean_invite

    assert clean_invite({"invite": None}, ["date"], "ja") is None
    assert (
        clean_invite({"invite": {"kind": "intimate", "line": "来て"}}, ["date"], "ja")
        is None
    )
    assert (
        clean_invite({"invite": {"kind": "date", "line": "  "}}, ["date"], "ja") is None
    )
    assert clean_invite(
        {"invite": {"kind": "date", "line": "「公園に行こう」", "location": "moon"}},
        ["date"],
        "ja",
    ) == {"kind": "date", "line": "公園に行こう", "location": None}


def test_pending_reactions_keep_only_the_latest_per_resident_and_are_normalized():
    state = _world()
    first, second = (resident["id"] for resident in state["residents"][:2])
    state = play.add_pending_reaction(
        state,
        "r1",
        resident_id=first,
        kind="transform",
        change_text="メイド服",
        bystander_ids=[second],
    )
    state = play.add_pending_reaction(
        state,
        "r2",
        resident_id=first,
        kind="reality",
        change_text="猫の耳がある",
        bystander_ids=[second, "gone"],
        from_chat=True,
    )

    # 同じ住民の前の反応は捨てる(いまの姿への反応だけを残す)
    assert [item["id"] for item in play.pending_reactions(state)] == ["r2"]

    # 保存と読み込みを通しても残り、いなくなった住民は外れる
    loaded = logic.normalize_state(state)
    assert play.pending_reactions(loaded) == [
        {
            "id": "r2",
            "resident_id": first,
            "kind": "reality",
            "change_text": "猫の耳がある",
            "bystander_ids": [second],
            "day": 1,
            "from_chat": True,
        }
    ]

    rest, entry = play.take_pending_reaction(loaded, "r2")
    assert entry["change_text"] == "猫の耳がある"
    assert play.pending_reactions(rest) == []
    with pytest.raises(HakoniwaError) as missing:
        play.take_pending_reaction(rest, "r2")
    assert missing.value.code == "reaction_not_found"

    assert play.pending_reactions(play.clear_pending_reactions(loaded)) == []
    # 住民を外すと、その住民の反応も読み込みで消える
    removed = logic.normalize_state(
        {**loaded, "residents": [r for r in loaded["residents"] if r["id"] != first]}
    )
    assert play.pending_reactions(removed) == []
