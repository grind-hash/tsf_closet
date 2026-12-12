"""Prompts for request mode (依頼モード): generating a request, judging a turn,
and the request block added to the character's feeling prompt."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from ..consts.sensitive_desires import SensitiveDesire
from ..consts.session_request import REQUEST_HINT_MARK_CLOSE, REQUEST_HINT_MARK_OPEN


def _response_language(language: str) -> str:
    return "Japanese" if language == "ja" else "English"


# 成人向けの依頼(サロンの過激施術)で、どの文章にも添える守り
ADULT_CONTENT_RULE = "Everyone involved is an adult (18 or older) and takes part willingly. Never describe minors, child-like bodies, or anyone who does not consent."

# 意中の相手の呼び方。願いと体験で、同じ人をテーマの相手の性別が分かる言葉で呼ばせる
# (男性の話し手の「あの子」は女の子に読めるため)
CRUSH_PARTNER_WORDS: dict[str, dict[str, str]] = {
    "ja": {"man": "彼", "woman": "彼女"},
    "en": {"man": "him", "woman": "her"},
}


def crush_partner_words(
    desires: Sequence[SensitiveDesire], motive: str, language: str
) -> dict[str, str]:
    """意中の相手のための願いで、候補ごとの相手の呼び方 {desire_id: 呼び方}。他の動機では空。"""
    if motive != "crush":
        return {}
    words = CRUSH_PARTNER_WORDS["ja" if language == "ja" else "en"]
    return {
        desire.id: words[desire.partner]
        for desire in desires
        if desire.partner in words
    }


def build_request_generation_prompt(
    profile: dict[str, Any],
    appearance: str,
    language: str,
    previous_visit: dict[str, Any] | None = None,
    *,
    sensitive: bool = False,
    desires: Sequence[SensitiveDesire] | None = None,
    motive: str = "self",
    target_body: str | None = None,
) -> tuple[str, str]:
    """依頼生成の (system, user) を返す。

    previous_visit({wish, review})は、前回の施術の姿のまま来たお客様の前回の来店。
    今の姿を土台にした追加の要望を願いにさせる。
    sensitive なら成人向けの願いにし、その姿でしたいこと(experience)も書かせる。
    願う行為は desires(Python が選んだテーマの候補)から、キャラクターの TSF への態度と
    性格に合う1つを選ばせ、言葉にさせる。motive が crush なら意中の相手の好みを理由にさせる。
    """
    if sensitive and not desires:
        raise ValueError("成人向けの依頼には desires が要ります")
    pronoun = str(profile.get("pronoun") or "").strip()
    pronoun_rule = (
        f" Use the first-person pronoun {pronoun} for the character." if pronoun else ""
    )
    # 分類は画面にそのまま出るので、依頼の言語で書かせる(英語の例だけだと日本語でも英語になる)
    category_examples = (
        "for example, 色合い, 丈, 小物"
        if language == "ja"
        else "for example, color, length, accessory"
    )
    if sensitive:
        schema = '{"desire_id":"...","wish":"...","preferences":[{"text":"...","hint":"..."}],"experience":"..."}'
        wish_rule = "It has the shape \"make me into <the look they want, with a body of the chosen desire's target_body>, I want to <the chosen desire's act>\": it asks for the look and then names that sexual act plainly, in the character's own words (everyday or slang words for the act are fine). A shy character may hesitate or blush, but must still name the act; a hug, a kiss, or being held is never enough on its own, and never soften the act into something vaguer. Do not list every detail of the look."
        preference_examples = "such as a body trait (breast size, figure), lingerie or a revealing outfit, a color family, an accessory, or a hairstyle. At least one of them is about lingerie, exposure, or a body trait that suits the chosen act (its look_hint is a good candidate)"
        content_rule = f"Write the sexual content of wish and experience explicitly. Never pair a male body with a male partner. {ADULT_CONTENT_RULE}"
        experience_rule = """
experience: one sentence of at most 80 Japanese characters or 40 English words, written as a stage direction of a dream: right after the styling, the salon lets the character dream, in the finished look, of the scene where they do the chosen act. Begin with the private place in the dream where it happens (for example, 夢の中の寝室で or in a dream bedroom), never the salon or anywhere with onlookers. Call the character by their name, never by a pronoun such as 彼, 彼女, he, or she, so they are never mistaken for the partner. Name the act and the position or pose explicitly. When the chosen desire's partner is man or woman, the partner's face is never seen: describe that partner as a faceless adult of that sex (a faceless adult man or a faceless adult woman; in Japanese, 顔の見えない男性 or 顔の見えない女性, never 無表情) and keep the character the focus. When its partner is none, no one else appears. The character and the partner are both adults, and the character takes part eagerly, by their own wish: never write it as forced, pressured, or something they cannot refuse (in Japanese, never use causative-passive forms such as させられ, and never 無理やり)."""
        choice_rule = """
desire_id: the id of the one candidate in desire_candidates that best fits the character. target_body is the body they ask for (gender man matches male, woman matches female): different from gender means becoming the other sex, the same as gender means staying their own sex in an ideal body. Choose by tsf_attitude and personality: a character who longs to become the other sex takes that body, and one who has never wished to change sex stays their own sex. partner is who they do it with (none means alone)."""
        if motive == "crush":
            choice_rule += """
motive is crush: the character wants this look to become the ideal of someone they love, and the wish gives that person's taste as the reason (for example, that the person likes huge breasts). That person is the chosen desire's partner, so their sex is the partner's. In the wish, refer to that person with the chosen candidate's partner_word, which shows that sex (in Japanese it may be part of a phrase such as 好きな彼 or 先輩の彼); never use a word that hides or flips their sex, such as あの子 or 好きな子 for a man."""
            experience_rule += """ When motive is crush, the partner is that loved person as seen in the dream: always write them as faceless with the same partner_word (in Japanese, exactly 顔の見えない彼 or 顔の見えない彼女; in English, the faceless man or woman they love), never as a stranger such as 顔の見えない男性."""
        else:
            choice_rule += """
motive is self: the wish grows out of the character's own longing or curiosity."""
        experience_rule = choice_rule + experience_rule
    else:
        schema = '{"wish":"...","preferences":[{"text":"...","hint":"..."}]}'
        wish_rule = "It names the overall look or mood they want (for example, a princess at a ball, a cool office worker, a shrine maiden) without listing every detail."
        preference_examples = "such as a color family, a skirt or dress length, a fabric or decoration, an accessory, or a hairstyle"
        content_rule = "Never write sexual content."
        experience_rule = ""
    system = f"""You write a request for a dress-up game. The character described by the user comes to a stylist (the player) and tells them the look they long to have.
Return one JSON object only, in {_response_language(language)}, matching this schema:
{schema}
wish: what the character says to the stylist, in their own voice, at most 120 Japanese characters or 40 English words.{pronoun_rule} {wish_rule}
preferences: 2 or 3 concrete conditions the character secretly cares about but does not say, {preference_examples}. Each must be checkable from a written description of the finished look, and they must not contradict the wish or each other. text states the condition plainly in at most 40 Japanese characters or 12 English words. hint names only its category, written in {_response_language(language)}, in at most 8 Japanese characters or 3 English words ({category_examples}), so the player has something to guess from.{experience_rule}
Keep everything consistent with the character's personality and background. {content_rule} When tsf_attitude is given, let the wish grow out of that attitude toward transformation (for example, a hidden longing to look like a princess, or curiosity about living as the other sex), without stating the attitude itself."""
    payload: dict[str, Any] = {
        "character": {
            "name": profile.get("name") or "",
            "gender": profile.get("gender") or "",
            "personality": profile.get("personality") or "",
            "description": profile.get("description") or "",
            "tsf_attitude": profile.get("tsf_attitude") or "",
        },
        "current_look": appearance,
    }
    if sensitive and desires:
        partner_words = crush_partner_words(desires, motive, language)
        payload["desire_candidates"] = [
            {
                "id": desire.id,
                "act": desire.act,
                "target_body": desire.body,
                "partner": desire.partner,
                "look_hint": desire.look_hint,
                **(
                    {"partner_word": partner_words[desire.id]}
                    if desire.id in partner_words
                    else {}
                ),
            }
            for desire in desires
        ]
        payload["motive"] = motive
    if target_body in ("female", "male"):
        # 願う体は Python が決める(サロンの来客の種類)。TSF への態度は願いの言い方にだけ効かせる
        payload["target_body"] = target_body
        system += f"""
target_body is given: the look the wish asks for has a {target_body} body. When it differs from the character's gender (man matches male, woman matches female), the wish clearly asks to be turned into the other sex, in the character's own words; when it is the same, the character stays their own sex in an ideal look. Let tsf_attitude shape only how they say it."""
    if previous_visit:
        system += """
previous_visit is given: on that visit the character was styled into current_look, loved it, and came back still in it (current_look may differ from the character's original sex; gender is the original one). Make the wish an additional request that builds on current_look, such as taking it further or adding something new, and never a request to undo it. The wish may refer to the last visit."""
        if sensitive:
            system += (
                " In this look, the character now longs for the chosen desire's act."
            )
        payload["previous_visit"] = {
            "wish": previous_visit.get("wish") or "",
            "review": previous_visit.get("review") or "",
        }
    user = json.dumps(payload, ensure_ascii=False)
    return system, user


def _counselling_entries(
    questions: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    return [
        {
            "index": index,
            "question": item.get("question"),
            "answer": item.get("answer"),
        }
        for index, item in enumerate(questions or [], start=1)
    ]


def _evaluation_schema_and_rules(
    *,
    language: str,
    has_counselling: bool,
    has_previous_look: bool,
    sensitive: bool,
) -> tuple[str, str]:
    """手番評価の (JSON のスキーマ, 判定の規則)。

    手番評価だけの生成と、採点と反応を 1 回で作る生成の両方で使う。
    """
    counselling_schema = (
        ',"reflected_answers":[{"index":1,"evidence":"..."}]' if has_counselling else ""
    )
    counselling_rule = (
        "\nreflected_answers lists the counselling answers whose wishes the look "
        "follows, even partly or in spirit (for example, an answer longing for a soft, "
        "spring-sky color is reflected by pale blue dress or pastel colors). For each, "
        "index is the answer's index and evidence copies, word for word, the tag or "
        "phrase of the look that reflects it, under the same evidence rules as "
        "met_preferences. Leave out an answer that only talks about feelings with "
        "nothing in the look to show for it."
        if has_counselling
        else ""
    )
    previous_rule = (
        " previous_look describes the look before this turn, read from the image, and "
        "current_look states only this turn's change: judge the look as previous_look "
        "updated by that change."
        if has_previous_look
        else ""
    )
    sensitive_rule = (
        " The wish also names a sexual act that happens afterwards in a separate scene (a dream the salon shows), not in this look: judge fit only on the look the wish asks for (body, outfit, mood), and never lower fit because the act itself is not shown."
        if sensitive
        else ""
    )
    schema = f'{{"fit":"none|partial|good|perfect","met_preferences":[{{"id":"p1","evidence":"..."}}]{counselling_schema},"hints":[{{"id":"p2","text":"..."}}]}}'
    rules = f"""current_look describes the look after this turn.{previous_rule}
fit rates how well the look as a whole matches wish: none when it is unrelated, partial when it captures only some of the mood, good when it is clearly the requested look, perfect when it is exactly the requested look with nothing out of place.{sensitive_rule}
met_preferences lists the preferences that the look actually satisfies. For each one, evidence must copy, word for word and in its original language, the tag or phrase of the look that describes that same attribute of the clothing or accessory, such as its color tone, length, material, or decoration; a close synonym counts (for example, pale blue dress or pastel colors for a soft, pale color). Tags about hair, eyes, skin, or face never count for clothing: a short hairstyle says nothing about the length of a dress. If no words in the look show the attribute, the preference is not met: never assume a default length, color, or accessory. player_instruction is what the player asked for, not proof that it happened, so never quote it as evidence. Judge each preference by its own text only: never drop a preference the look satisfies because the wish or your own taste seems to call for something else (for example, a mid-calf skirt meets a mid-calf preference even if a shorter skirt seems to suit the wish).{counselling_rule}
hints has one entry for every preference in preferences that is not met, and none for a met one (an empty list when every preference is met). id is that preference's id, and text is one short sentence in {_response_language(language)}, at most 50 Japanese characters or 20 English words, phrased as something the stylist could notice about the character's reaction (a glance, a gesture, a murmur), without quoting the preference or reusing its key words. It must be about that preference's category and say which way to change the current look toward the preference's own text (for example, longer for a mid-calf preference, paler for a pastel one, more see-through for a sheer one), never against it; never base it on counselling answers or on anything outside that preference."""
    return schema, rules


def _evaluation_payload(
    *,
    wish: str,
    preferences: list[dict[str, Any]],
    current_look: str,
    instruction: str,
    previous_look: str | None,
    counselling: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "wish": wish,
        "preferences": [
            {
                "id": item.get("id"),
                "category": item.get("hint"),
                "text": item.get("text"),
            }
            for item in preferences
        ],
        **({"previous_look": previous_look} if previous_look else {}),
        "current_look": current_look,
        "player_instruction": instruction,
        **({"counselling": counselling} if counselling else {}),
    }


def build_request_evaluation_prompt(
    *,
    wish: str,
    preferences: list[dict[str, Any]],
    current_look: str,
    instruction: str,
    language: str,
    previous_look: str | None = None,
    questions: list[dict[str, Any]] | None = None,
    sensitive: bool = False,
) -> tuple[str, str]:
    """手番評価の (system, user) を返す。

    previous_look は、current_look がこの手番の変更しか書いていない経路(画像を読む
    プロバイダー)で、手番前の姿を補うために渡す。questions はカウンセリングのやり取りで、
    答えを汲んだ姿をヒアリングの反映として加点するために渡す。
    sensitive(成人向けの依頼)では、願いの行為は別の場面(お披露目の体験)で叶うので、
    願いへの近さは姿の部分だけで判定させる。
    """
    counselling = _counselling_entries(questions)
    schema, rules = _evaluation_schema_and_rules(
        language=language,
        has_counselling=bool(counselling),
        has_previous_look=bool(previous_look),
        sensitive=sensitive,
    )
    system = f"""You judge how well a finished look fulfils a character's request in a dress-up game.
Return one JSON object only, matching this schema:
{schema}
{rules}"""
    user = json.dumps(
        _evaluation_payload(
            wish=wish,
            preferences=preferences,
            current_look=current_look,
            instruction=instruction,
            previous_look=previous_look,
            counselling=counselling,
        ),
        ensure_ascii=False,
    )
    return system, user


def build_request_reaction_prompt(
    *,
    feeling_system: str,
    feeling_user: str,
    marker: str,
    wish: str,
    preferences: list[dict[str, Any]],
    current_look: str,
    instruction: str,
    language: str,
    previous_look: str | None = None,
    questions: list[dict[str, Any]] | None = None,
    sensitive: bool = False,
    emphasize_hints: bool = False,
    previous_fit: str | None = None,
    previous_met_count: int | None = None,
) -> tuple[str, str]:
    """採点と反応を 1 回の生成で作る (system, user) を返す。

    出力は「採点の JSON → marker だけの行 → 反応の本文」。feeling_system / feeling_user は
    依頼モードの心境のプロンプト(依頼のブロックを足す前)で、判定の規則は手番評価と同じ。
    採点は生成の中で決まるので、ほのめかす好みは「満たしたと判定しなかった最初の好み」と
    して本人に選ばせる(画面のヒントは、根拠の検証を通した後の同じ並びの先頭)。
    previous_fit / previous_met_count(前の手番の評価)があれば、反応の明暗を上下に合わせる。

    心境のプロンプトは「いまの姿は本人が頼んだもの」という前提で書かれている。2 回生成では
    採点の結果(いまの姿の近さ・満たされた好み)を言葉で渡すので食い違わないが、ここでは
    採点が生成の中で決まるため、願いと違う仕上がりまで「頼んだとおり」と喜ぶことがある。
    姿を選んだのはスタイリストであることと、反応の明暗を自分の fit に合わせることを足す。
    """
    counselling = _counselling_entries(questions)
    schema, rules = _evaluation_schema_and_rules(
        language=language,
        has_counselling=bool(counselling),
        has_previous_look=bool(previous_look),
        sensitive=sensitive,
    )
    system = f"""{feeling_system}

[Judging before the reaction]
In this reply you do two things: first judge how well the finished look fulfils the character's request, then write the reaction described above.
Output exactly these three parts, in this order, with nothing before or after them:
1. One JSON object matching this schema (no code fence, no comments):
{schema}
2. A line that contains only {marker}
3. The reaction text described above. Never mention the JSON, the ids, or the judgement itself in it.
The data to judge is the JSON under request_judging in the user message. Judging rules (they apply to the JSON only):
{rules}
The reaction must agree with your own judgement in the JSON: a preference you listed in met_preferences is satisfied, and every other preference is not.
Who chose the look: the character told the stylist only the wish. The dress-up instruction (player_instruction) and the finished look were chosen by the stylist, not by the character. Where the text above calls the new look "the look the character asked for", it means that the character asked to be dressed up, not that the character asked for these particular clothes.
- Whatever in the finished look differs from the wish is the stylist's choice. The character never calls it what they asked for, ordered or hoped for, and never says the stylist made it exactly as requested.
- Let the brightness of the reaction follow your "fit": perfect = delighted that the wish came true; good = glad, with one small thing still wished for; partial = mixed, pleased by what fits the wish but aware that this is not yet the look they wished for; none = surprised or wistful that it differs from the wish, still without rejecting the look or asking to undo it."""

    labels = _FIT_LABELS["ja" if language == "ja" else "en"]
    total = len(preferences)
    if language == "ja":
        lines = [
            "",
            "【依頼】",
            f"このキャラクターは着せ替えの前に、次の願いを伝えています:「{wish}」",
            "・本人がスタイリストに伝えたのは、この願いだけです。着せ替えの指示と仕上がった姿は"
            "スタイリストが選んだもので、本人の注文ではありません。願いと違う部分を"
            "「頼んだとおり」「お願いした服」のように、本人が頼んだものとして語らせないでください"
            "（願いに合っている部分は、願いが叶ったと喜んでかまいません）",
            "・request_judging の preferences のうち、あなたが met_preferences に"
            "入れなかった最初の1つだけを、反応の中でそれとなくほのめかしてください"
            "（口に出して名指ししない。ほかの好みはほのめかさない）。"
            "すべて満たしたと判定したなら、ほのめかさずに満足を表してください",
        ]
        if emphasize_hints:
            lines.append(
                "・ほのめかしている一文だけを"
                f"{REQUEST_HINT_MARK_OPEN}と{REQUEST_HINT_MARK_CLOSE}で囲んでください"
                "（1か所だけ。囲んだ中でも好みを名指ししない。ほかの文には使わない。"
                "ほのめかす好みが無ければ使わない）"
            )
        if previous_fit in labels:
            met_note = (
                f"、満たした好みは{previous_met_count}/{total}"
                if previous_met_count is not None and total
                else ""
            )
            lines.append(
                f"・前の姿の判定は「{labels[previous_fit]}」{met_note}でした。"
                "今回の判定がそれより願いに近づいたなら良くなったことを素直に喜び、"
                "遠のいたなら拒まずに前のほうが良かったという残念さをやわらかくにじませ、"
                "変わらないならもうひと工夫ほしいもどかしさをにじませてください"
            )
        if questions:
            lines.append("・カウンセリングで本人が答えたこと:")
            lines.extend(
                f"  - 「{item.get('question')}」→「{item.get('answer')}」"
                for item in questions
            )
        lines.append(
            "願いにどれだけ近づいたかを、あなたの判定に合わせて、"
            "本人の反応として自然に表してください。"
            "fit が none か partial なら、手放しの満足（完璧・最高など）は見せず、"
            "願いとの違いへの戸惑いや物足りなさを、拒まずににじませてください。"
        )
    else:
        lines = [
            "",
            "[Request]",
            f'Before the dress-up, this character told the stylist their wish: "{wish}"',
            "- That wish is all the character told the stylist. The dress-up "
            "instruction and the finished look were chosen by the stylist; they are "
            "not the character's order. Never let the character speak of the parts "
            'that differ from the wish as something they asked for ("just as I '
            'asked", "the outfit I ordered"); over the parts that fit the wish, '
            "they may be glad the wish came true",
            "- Among the preferences in request_judging, hint through the reaction "
            "only at the first one you did not list in met_preferences (never name "
            "it outright; do not hint at the others). If you judged every preference "
            "satisfied, hint at nothing and show satisfaction",
        ]
        if emphasize_hints:
            lines.append(
                "- Wrap only the one sentence that hints at it in "
                f"{REQUEST_HINT_MARK_OPEN} and {REQUEST_HINT_MARK_CLOSE} (exactly one "
                "place; still never name the preference; use these marks nowhere "
                "else, and not at all when there is nothing to hint at)"
            )
        if previous_fit in labels:
            met_note = (
                f", with {previous_met_count} of {total} preferences satisfied"
                if previous_met_count is not None and total
                else ""
            )
            lines.append(
                f"- The previous look was judged as {labels[previous_fit]}{met_note}. "
                "If this judgement is closer to the wish, show plainly that it got "
                "better; if it moved away, let a soft regret that the previous one "
                "was better show without rejecting the look; if it is the same, let "
                "a wish for one more touch show"
            )
        if questions:
            lines.append("- What the character said in counselling:")
            lines.extend(
                f'  - "{item.get("question")}" -> "{item.get("answer")}"'
                for item in questions
            )
        lines.append(
            "Let the reaction show naturally, in line with your judgement, how "
            "close the look has come to the wish. When your fit is none or partial, "
            'show no unreserved satisfaction ("perfect", "the best"); let '
            "puzzlement or a wish for more over the difference from the wish show, "
            "without rejecting the look."
        )
    payload = json.dumps(
        _evaluation_payload(
            wish=wish,
            preferences=preferences,
            current_look=current_look,
            instruction=instruction,
            previous_look=previous_look,
            counselling=counselling,
        ),
        ensure_ascii=False,
    )
    user = feeling_user + "\n".join(lines) + f"\n\nrequest_judging:\n{payload}"
    return system, user


# カウンセリングの答えに滲ませる手掛かりの強さ(REQUEST_CLUE_LEVELS)
_CLUE_RULES: dict[str, str] = {
    "plain": "Make the clue easy to catch: you may name the category (such as the color or the length) and which way you lean, in plain words, but still never repeat target_preference word for word.",
    "normal": "Let the clue come out indirectly, through feelings, associations, or memories, in your own words rather than the key words of target_preference, but make the category and which way you lean unmistakable to an attentive stylist.",
    "subtle": "Keep the clue subtle and tucked into feelings, associations, or memories (for example, a favorite color appearing in a memory); a careful stylist should still be able to tell which way you lean.",
}


def build_request_question_prompt(
    *,
    profile: dict[str, Any],
    wish: str,
    target: dict[str, Any] | None,
    previous: list[dict[str, Any]],
    question: str,
    language: str,
    clue_level: str = "normal",
    sensitive: bool = False,
) -> tuple[str, str]:
    """カウンセリングの質問に、依頼主本人として答える (system, user) を返す。

    target は答えに手掛かりを滲ませる好み(Python が選ぶ)。質問がその好みに触れていなくても、
    答えのどこかで1つ手掛かりを出させる。clue_level は手掛かりの強さ。
    """
    pronoun = str(profile.get("pronoun") or "").strip()
    pronoun_rule = (
        f" Use the first-person pronoun {pronoun} if you refer to yourself."
        if pronoun
        else ""
    )
    content_rule = (
        f"Sexual content is allowed when the wish calls for it. {ADULT_CONTENT_RULE}"
        if sensitive
        else "Never write sexual content."
    )
    clue_rule = _CLUE_RULES.get(clue_level, _CLUE_RULES["normal"])
    target_rule = (
        "Answer the stylist's question honestly and in character, and in the same reply let exactly one clue about target_preference slip: which way the stylist should go for its category (for example, paler or deeper colors, longer or shorter, plainer or more decorated). "
        f"Do this even when the question is about something else, by tying it back naturally. {clue_rule} "
        "Never hint at any other hidden wish."
        if target
        else "Answer the stylist's question honestly and in character."
    )
    system = f"""You play the customer described by the user, talking with the stylist (the player) during a counselling before a dress-up.
Reply in {_response_language(language)}, in the character's own voice and personality, with one to three short sentences (at most 120 Japanese characters or 40 English words).{pronoun_rule}
{target_rule}
Stay consistent with previous_counselling. Never mention ids, lists, scores, or game mechanics, and never invent new preferences. {content_rule} Output only the reply, without quotation marks."""
    user = json.dumps(
        {
            "character": {
                "name": profile.get("name") or "",
                "personality": profile.get("personality") or "",
                "description": profile.get("description") or "",
                "tsf_attitude": profile.get("tsf_attitude") or "",
            },
            "wish": wish,
            **(
                {
                    "target_preference": {
                        "text": target.get("text"),
                        "category": target.get("hint"),
                    }
                }
                if target
                else {}
            ),
            "previous_counselling": [
                {"question": item.get("question"), "answer": item.get("answer")}
                for item in previous
            ],
            "stylist_question": question,
        },
        ensure_ascii=False,
    )
    return system, user


_FIT_LABELS: dict[str, dict[str, str]] = {
    "ja": {
        "none": "まだ願いとは違う姿",
        "partial": "願いに少し近づいた姿",
        "good": "願いにかなり近い姿",
        "perfect": "願いそのものの姿",
    },
    "en": {
        "none": "not yet the look they wished for",
        "partial": "a little closer to their wish",
        "good": "close to their wish",
        "perfect": "exactly the look they wished for",
    },
}


# 前の手番からの満足度の上下。画面のメーターと、本人の反応の明暗を食い違わせない
_TREND_RULES: dict[str, dict[str, str]] = {
    "ja": {
        "up": "前の姿より、願いに近づいて気持ちが上向いています。良くなったことを素直に喜んでください",
        "down": "前の姿のほうが好みに合っていて、気持ちが少し沈んでいます。拒まずに、前のほうが良かったという残念さをやわらかくにじませてください",
        "same": "前の姿から、気持ちはほとんど変わっていません。もうひと工夫ほしいもどかしさをにじませてください",
    },
    "en": {
        "up": "Compared with the previous look, this one is closer to the wish and the mood has lifted: show plainly that it got better",
        "down": "The previous look suited them better and the mood has dipped a little: without rejecting the look, let a soft regret that the previous one was better show",
        "same": "The mood has barely changed from the previous look: let a wish for one more touch show",
    },
}


def build_request_feeling_context(
    *,
    wish: str,
    met_texts: list[str],
    unmet_texts: list[str],
    fit: str | None,
    language: str,
    questions: list[dict[str, Any]] | None = None,
    emphasize_hints: bool = False,
    focus_text: str | None = None,
    trend: str | None = None,
) -> str:
    """心境プロンプトの user prompt に添える依頼ブロック。

    まだ満たされていない好みは本人の反応でほのめかすだけにし、名指しさせない。
    focus_text(注目する好み)があれば、ほのめかすのはその1つだけにする(画面のヒントと同じ好み)。
    emphasize_hints なら、ほのめかす一文を目印の記号で囲ませる(画面が強調表示する)。
    trend(前の手番からの満足度の上下)があれば、反応の明暗をそれに合わせる。
    """
    labels = _FIT_LABELS["ja" if language == "ja" else "en"]
    if language == "ja":
        lines = [
            "",
            "【依頼】",
            f"このキャラクターは着せ替えの前に、次の願いを伝えています:「{wish}」",
        ]
        if fit in labels:
            lines.append(f"・いまの姿: {labels[fit]}")
        if met_texts:
            lines.append(f"・満たされた好み: {'、'.join(met_texts)}")
        if unmet_texts and focus_text:
            lines.append(f"・まだ満たされていない好み: {'、'.join(unmet_texts)}")
            lines.append(
                "・反応の中でそれとなくほのめかす好み（口に出して名指ししない。"
                f"ほかの好みはほのめかさない）: {focus_text}"
            )
        elif unmet_texts:
            lines.append(
                "・まだ満たされていない好み（口に出して名指しせず、反応の中でそれとなく"
                f"ほのめかす）: {'、'.join(unmet_texts)}"
            )
        if unmet_texts and emphasize_hints:
            lines.append(
                "・ほのめかしている一文だけを"
                f"{REQUEST_HINT_MARK_OPEN}と{REQUEST_HINT_MARK_CLOSE}で囲んでください"
                "（1か所だけ。囲んだ中でも好みを名指ししない。ほかの文には使わない）"
            )
        if trend in _TREND_RULES["ja"]:
            lines.append(f"・{_TREND_RULES['ja'][trend]}")
        if questions:
            # 本人がカウンセリングで言ったことと、反応が食い違わないようにする
            lines.append("・カウンセリングで本人が答えたこと:")
            lines.extend(
                f"  - 「{item.get('question')}」→「{item.get('answer')}」"
                for item in questions
            )
        lines.append(
            "願いにどれだけ近づいたかを、本人の反応として自然に表してください。"
        )
        return "\n".join(lines)
    lines = [
        "",
        "[Request]",
        f'Before the dress-up, this character told the stylist their wish: "{wish}"',
    ]
    if fit in labels:
        lines.append(f"- Current look: {labels[fit]}")
    if met_texts:
        lines.append(f"- Preferences now satisfied: {'; '.join(met_texts)}")
    if unmet_texts and focus_text:
        lines.append(f"- Preferences not yet satisfied: {'; '.join(unmet_texts)}")
        lines.append(
            "- Preference to hint at through the reaction (never name it outright; "
            f"do not hint at the others): {focus_text}"
        )
    elif unmet_texts:
        lines.append(
            "- Preferences not yet satisfied (never name them outright; only hint "
            f"at them through the reaction): {'; '.join(unmet_texts)}"
        )
    if unmet_texts and emphasize_hints:
        lines.append(
            "- Wrap only the one sentence that hints at it in "
            f"{REQUEST_HINT_MARK_OPEN} and {REQUEST_HINT_MARK_CLOSE} (exactly one "
            "place; still never name the preference; use these marks nowhere else)"
        )
    if trend in _TREND_RULES["en"]:
        lines.append(f"- {_TREND_RULES['en'][trend]}")
    if questions:
        # Keep the reaction consistent with what the character said in counselling
        lines.append("- What the character said in counselling:")
        lines.extend(
            f'  - "{item.get("question")}" -> "{item.get("answer")}"'
            for item in questions
        )
    lines.append(
        "Let the reaction show naturally how close the look has come to the wish."
    )
    return "\n".join(lines)


# 体験の場面の画像指示に添える一文。行為に合わせて裸にせず、仕上げた服を残させる
EXPERIENCE_IMAGE_OUTFIT_RULE = " (The protagonist keeps the outfit of their current look, only partly undressed for the act: pulled aside, lifted, or opened. Never strip it completely.)"


def build_experience_feeling_context(*, wish: str, language: str) -> str:
    """体験の場面(行動の手番)の心境プロンプトに添えるブロック。

    体験は、施術の直後にサロンが仕上げの姿のまま見せる夢として書かせる。
    行動の手番の汎用の指示(周囲の視線)より、二人きりの場面を優先させる。
    """
    if language == "ja":
        return "\n".join(
            [
                "",
                "【サロンが見せる夢】",
                "この場面は、着せ替えサロンが施術の直後に、仕上がった姿のまま見せている、"
                f"願いが叶うひとときの夢です。お客様の願い:「{wish}」",
                "・相手は本人が思い描いた人の夢の姿で、顔ははっきり見えません。"
                "願いに意中の人がいれば、その人として感じています。",
                "・二人きり（相手がいなければ一人きり）の場面で、周囲の視線や人目はありません。"
                "周囲の視線についての指示より、こちらを優先してください。",
                "・夢だと分かっていても、身体の感覚は本物のように鮮明です。"
                "夢から覚める場面は書かないでください。",
                "・本人も相手も成人で、本人が自分から望んで加わっています。"
                "無理にされている、断れない、「させられる」といった書き方はしないでください。",
            ]
        )
    return "\n".join(
        [
            "",
            "[A dream the salon shows]",
            "This scene is a brief dream that the dress-up salon shows the character "
            "right after the styling, in the finished look, where their wish comes "
            f'true. The customer\'s wish: "{wish}"',
            "- The partner is the dream figure of the person the character imagines, "
            "and their face is never clearly seen. If the wish names someone they "
            "love, the character feels it is that person.",
            "- They are alone together (or alone, if there is no partner), with no "
            "onlookers. This takes priority over any instruction about being watched.",
            "- Even knowing it is a dream, every sensation feels vivid and real. Never "
            "write the character waking up.",
            "- The character and the partner are both adults, and the character takes "
            "part eagerly, by their own wish. Never write it as forced, pressured, or "
            "something they cannot refuse.",
        ]
    )
