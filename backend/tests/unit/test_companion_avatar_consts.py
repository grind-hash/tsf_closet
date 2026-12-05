"""対面会話モードの 3D アバター語彙(表情・身振り)とトークヘッダ解析。"""

from __future__ import annotations

from gateway.consts.character_chat import (
    LIVE2D_EXPRESSIONS,
    LIVE2D_GESTURES,
    LIVE2D_TALK_HEADER_INSTRUCTION,
    TALK_HEADER_CHANGE_ADDENDUM,
    TALK_HEADER_CHANGE_ONLY_INSTRUCTION,
)
from gateway.consts.companion_avatar import (
    AVATAR_EXPRESSIONS,
    AVATAR_GESTURES,
    TALK_HEADER_COMMON_RULES,
    avatar_expression_keys,
    avatar_gesture_keys,
    avatar_resolution_instruction,
    avatar_talk_header_instruction,
    get_avatar_expression_guide,
    get_avatar_gesture_guide,
    may_start_talk_header,
    normalize_avatar_expression,
    normalize_avatar_gesture,
    parse_talk_header,
    parse_talk_header_change,
    strip_talk_header_line,
    strip_talk_header_lines,
)


def test_strip_talk_header_lines_removes_headers_repeated_mid_reply() -> None:
    """モデルが段落ごとにヘッダを繰り返しても、本文には残さない。"""
    text = (
        "はい、お伝えしますね。\n\n"
        "[expression=neutral gesture=idle]\n"
        "2026年は多極化しています。\n\n"
        "expression=happy gesture=nod\n"
        "[expression=sad gesture=bow] また、フィジカルAIも。"
    )
    expression, gesture, rest = strip_talk_header_lines(text)
    # 先頭にヘッダが無ければ、途中で最初に見つかったヘッダを使う
    assert (expression, gesture) == ("neutral", "idle")
    assert rest == (
        "はい、お伝えしますね。\n\n2026年は多極化しています。\n\nまた、フィジカルAIも。"
    )

    # 先頭のヘッダを優先する
    assert strip_talk_header_lines(
        "[expression=happy gesture=nod]\nやあ\n[expression=sad gesture=bow]\nまたね"
    ) == ("happy", "nod", "やあ\nまたね")

    # ラベルの無い角括弧や、セリフの中の語は剥がさない
    plain = "[小声で] ひみつです\n表情(expression)を変えてみますね"
    assert strip_talk_header_lines(plain) == (None, None, plain)


def test_strip_talk_header_line() -> None:
    assert strip_talk_header_line("[expression=happy gesture=idle]") is None
    assert strip_talk_header_line("  expression=happy gesture=idle ") is None
    assert strip_talk_header_line("[expression=happy gesture=idle] やあ") == "やあ"
    assert strip_talk_header_line("[小声で] ひみつ") == "[小声で] ひみつ"
    assert strip_talk_header_line("") == ""


def test_header_rules_ask_for_a_single_leading_header() -> None:
    assert "Write it only once, at the very start of the reply" in (
        TALK_HEADER_COMMON_RULES
    )


def test_guides_enumerate_every_key() -> None:
    expression_guide = get_avatar_expression_guide()
    gesture_guide = get_avatar_gesture_guide()
    for key in AVATAR_EXPRESSIONS:
        assert f"{key} (" in expression_guide
    for key in AVATAR_GESTURES:
        assert f"{key} (" in gesture_guide
    assert avatar_expression_keys() == tuple(AVATAR_EXPRESSIONS)
    assert avatar_gesture_keys() == tuple(AVATAR_GESTURES)
    assert "neutral" in AVATAR_EXPRESSIONS and "idle" in AVATAR_GESTURES


def test_normalizers_accept_case_and_separators_and_reject_unknown() -> None:
    assert normalize_avatar_expression(" HAPPY ") == "happy"
    assert normalize_avatar_expression("Relaxed") == "relaxed"
    assert normalize_avatar_expression("wave") is None
    assert normalize_avatar_expression(None) is None
    assert normalize_avatar_expression(42) is None
    assert normalize_avatar_gesture("Shake-Head") == "shake_head"
    assert normalize_avatar_gesture("lean forward") == "lean_forward"
    assert normalize_avatar_gesture("dance") is None
    assert normalize_avatar_gesture("") is None


def test_parse_talk_header_variants() -> None:
    assert parse_talk_header("[expression=happy gesture=nod]\nやっほー") == (
        "happy",
        "nod",
        "やっほー",
    )
    # 改行なし・カンマ区切り・大文字でも受ける
    assert parse_talk_header("[expression=HAPPY, gesture=Nod]やっほー") == (
        "happy",
        "nod",
        "やっほー",
    )
    # 語彙外のキーはヘッダとしては剥がすが値は None
    assert parse_talk_header("[expression=wave gesture=dance]\nhi") == (
        None,
        None,
        "hi",
    )
    # 略記・変形ヘッダも受ける([<表情>=<身振り>] や値だけの列挙)
    assert parse_talk_header("[surprised=tilt_head] えっと…") == (
        "surprised",
        "tilt_head",
        "えっと…",
    )
    assert parse_talk_header("[happy, wave_hand]\nやっほー") == (
        "happy",
        "wave_hand",
        "やっほー",
    )
    assert parse_talk_header("[gesture: nod]\nうん") == (None, "nod", "うん")
    # 語彙もラベルも含まない角括弧はセリフとして残す
    assert parse_talk_header("[こんにちは] やっほー") == (
        None,
        None,
        "[こんにちは] やっほー",
    )
    # ヘッダが無ければそのまま
    assert parse_talk_header("やっほー") == (None, None, "やっほー")
    assert parse_talk_header("") == (None, None, "")
    # 途中に現れる角括弧はヘッダ扱いしない
    assert parse_talk_header("うん [expression=happy gesture=nod]") == (
        None,
        None,
        "うん [expression=happy gesture=nod]",
    )


def test_parse_talk_header_accepts_bare_header_line() -> None:
    # 角括弧を落とした先頭行も、ラベル付きの値だけが並んで改行で終われば剥がす
    assert parse_talk_header("expression=sad gesture=idle\n(涙ぐんで) なんで…") == (
        "sad",
        "idle",
        "(涙ぐんで) なんで…",
    )
    assert parse_talk_header("Expression: happy, gesture: nod\n\nうん") == (
        "happy",
        "nod",
        "うん",
    )
    assert parse_talk_header("expression=angry") == ("angry", None, "")
    # 同じ行にセリフが続く形や、語彙に無い値だけの行はセリフとして残す
    assert parse_talk_header("expression=happy gesture=nod そうだね") == (
        None,
        None,
        "expression=happy gesture=nod そうだね",
    )
    assert parse_talk_header("Expression: nice\nhello") == (
        None,
        None,
        "Expression: nice\nhello",
    )


def test_may_start_talk_header() -> None:
    for text in ("", " ", "[", "exp", "Expression=ha", "  gest", "gesture: nod"):
        assert may_start_talk_header(text) is True
    for text in ("えっ", "Exa", "Hello", "(微笑んで)"):
        assert may_start_talk_header(text) is False


def test_prompt_instructions_mention_schema_and_keys() -> None:
    resolution = avatar_resolution_instruction()
    assert "partner_expression" in resolution and "partner_gesture" in resolution
    for key in (*AVATAR_EXPRESSIONS, *AVATAR_GESTURES):
        assert key in resolution
    # idle へ逃げず、説明に合う最も具体的な身振りを選ばせる
    assert "idle only when the partner stays still" in resolution
    talk = avatar_talk_header_instruction()
    assert "[expression=<key> gesture=<key>]" in talk
    for key in (*AVATAR_EXPRESSIONS, *AVATAR_GESTURES):
        assert key in talk
    # トークにも説明つきの語彙が載る(キー名だけでは意味が伝わらない)
    for description in AVATAR_GESTURES.values():
        assert description in talk
    assert "rather than defaulting to neutral and idle" in talk
    # 丸括弧の仕草でヘッダを代用させず、表情の依頼にもヘッダで応えさせる
    assert TALK_HEADER_COMMON_RULES in talk
    assert "the parentheses never replace it" in talk
    assert "asks you to make a certain face" in talk


def test_live2d_header_instruction_offers_only_model_expressions() -> None:
    assert "[expression=<key> gesture=idle]" in LIVE2D_TALK_HEADER_INSTRUCTION
    for key in LIVE2D_EXPRESSIONS:
        assert f"{key} ({AVATAR_EXPRESSIONS[key]})" in LIVE2D_TALK_HEADER_INSTRUCTION
    # モデルに無い表情・身振りは選ばせない
    for key in set(AVATAR_EXPRESSIONS) - set(LIVE2D_EXPRESSIONS):
        assert key not in LIVE2D_TALK_HEADER_INSTRUCTION
    for key in set(AVATAR_GESTURES) - set(LIVE2D_GESTURES):
        assert f"{key} (" not in LIVE2D_TALK_HEADER_INSTRUCTION
    assert TALK_HEADER_COMMON_RULES in LIVE2D_TALK_HEADER_INSTRUCTION


# --- 着替えの印(change=yes|no) -------------------------------------------------


def test_header_with_change_flag_is_parsed_and_stripped() -> None:
    text = "[expression=happy gesture=nod change=yes]\nいいよ、着替えるね。"
    assert parse_talk_header(text) == ("happy", "nod", "いいよ、着替えるね。")
    assert parse_talk_header_change(text) is True
    assert strip_talk_header_lines(text) == ("happy", "nod", "いいよ、着替えるね。")

    declined = "[expression=neutral gesture=idle change=no]\nこんにちは。"
    assert parse_talk_header_change(declined) is False


def test_change_only_header_is_a_header() -> None:
    # 表情ヘッダを使わない手番は、着替えの印だけのヘッダになる
    assert parse_talk_header("[change=yes]\nいいよ。") == (None, None, "いいよ。")
    assert parse_talk_header_change("[change=yes]\nいいよ。") is True
    assert parse_talk_header_change("[change=no]\nこんにちは。") is False
    # 角括弧を落とした形・区切りの揺れも読む
    assert parse_talk_header("change=yes\nいいよ。") == (None, None, "いいよ。")
    assert parse_talk_header_change("change: no\nこんにちは。") is False
    assert parse_talk_header_change("[expression: happy, change: yes]\nOK") is True
    assert strip_talk_header_line("[change=yes]") is None
    assert strip_talk_header_line("change=no") is None


def test_change_flag_is_none_when_missing_or_unreadable() -> None:
    assert parse_talk_header_change("[expression=happy gesture=nod]\nやあ。") is None
    assert parse_talk_header_change("こんにちは。") is None
    assert parse_talk_header_change("[change=maybe]\nうーん。") is None
    assert parse_talk_header_change("") is None
    # 読めない値でもヘッダとしては剥がす
    assert parse_talk_header("[change=maybe]\nうーん。")[2] == "うーん。"


def test_change_flag_is_read_from_a_header_left_mid_reply() -> None:
    text = "わかった。\n[expression=happy gesture=nod change=yes]\n着替えるね。"
    assert parse_talk_header_change(text) is True
    assert strip_talk_header_lines(text)[2] == "わかった。\n着替えるね。"


def test_words_that_only_look_like_a_change_flag_stay_in_the_reply() -> None:
    # セリフの角括弧や、Change で始まる英文はヘッダではない
    assert (
        parse_talk_header("[着替え中]\nこんにちは。")[2] == "[着替え中]\nこんにちは。"
    )
    assert parse_talk_header("Change is good.\nReally.")[2] == (
        "Change is good.\nReally."
    )
    assert parse_talk_header_change("Change is good.\nReally.") is None


def test_may_start_talk_header_waits_for_the_change_label() -> None:
    assert may_start_talk_header("chan")
    assert may_start_talk_header("change=y")
    assert not may_start_talk_header("こん")


def test_change_flag_instructions_describe_the_header_form() -> None:
    assert "change=<yes|no>" in TALK_HEADER_CHANGE_ADDENDUM
    assert "[expression=<key> gesture=<key> change=<yes|no>]" in (
        TALK_HEADER_CHANGE_ADDENDUM
    )
    assert "[change=<yes|no>]" in TALK_HEADER_CHANGE_ONLY_INSTRUCTION
    # どちらも、依頼を受け入れたときだけ yes と決めている
    for instruction in (
        TALK_HEADER_CHANGE_ADDENDUM,
        TALK_HEADER_CHANGE_ONLY_INSTRUCTION,
    ):
        assert "change=yes ONLY when" in instruction
        assert "change=no" in instruction
