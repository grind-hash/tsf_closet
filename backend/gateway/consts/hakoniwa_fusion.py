"""AI箱庭の「融合」(複数の住民が1人の住民になる)の定数と文面。

プロンプトに載せる文は英語、表示や定型の出来事は ja / en。
"""

from __future__ import annotations

# 融合した住民が保てる元の姿の数。超えた分は古いものから失われ、元に戻しても戻らない
HAKONIWA_FUSION_SOURCES_MAX = 3
# 1回の融合で、中心の住民と一緒に融合する相手の上限
HAKONIWA_FUSION_PARTNERS_MAX = 2
# 融合の指示(混ぜ方・姿の希望)の長さ
HAKONIWA_FUSION_INSTRUCTION_MAX = 500
# 混ざった身の上(1つの人生として語る要約)と、話し方の要約の長さ
HAKONIWA_FUSION_STORY_MAX = 300
HAKONIWA_FUSION_VOICE_MAX = 80
HAKONIWA_FUSION_AGE_MAX = 20
HAKONIWA_FUSION_JOB_MAX = 40
HAKONIWA_FUSION_PRONOUN_MAX = 8
# 融合の計画に渡す、元の住民の姿のタグの数(1人あたり)
HAKONIWA_FUSION_SOURCE_TAGS_MAX = 40
# 失われた元の姿の記録(名前だけ)を残す件数
HAKONIWA_FUSION_LOST_MAX = 10
# 割合の入力の範囲(合計は 100 にそろえ直す)
HAKONIWA_FUSION_WEIGHT_MIN = 1
HAKONIWA_FUSION_WEIGHT_MAX = 100
# 融合の起こし方。event は住民パネルからの指示、memo は世界のメモ
HAKONIWA_FUSION_ORIGINS = ("event", "memo")

# 年代記・ADV・記憶で名前と顔を出すために残す、いまは居ない住民の数
HAKONIWA_FORMER_RESIDENTS_MAX = 30

# 世界のメモに融合の記述があるかを見る目印の語(当たったときだけ読み取りの文章生成を行う)
HAKONIWA_MEMO_FUSION_MARKERS = (
    "融合",
    "合体",
    "一体化",
    "ひとつにな",
    "一つにな",
    "1つにな",
    "ひとりにな",
    "一人にな",
    "1人にな",
    "混ざ",
    "混じ",
    "同一人物",
    "fuse",
    "fusion",
    "merge",
    "become one",
)
# 1つのメモから読み取る融合の組の上限
HAKONIWA_MEMO_FUSION_GROUPS_MAX = 3
HAKONIWA_MEMO_FUSION_NOTE_MAX = 200

# 融合・解除を年代記に残す定型の出来事(文章生成を使わない)
FUSION_EVENT_TEXT = {
    "ja": {
        "join": "、",
        "fuse_title": "{name}に融合",
        "fuse_narration": "{members}が溶け合い、{name}という1人の住民になった。",
        "fuse_narration_with": (
            "{members}が溶け合い、{name}という1人の住民になった。({instruction})"
        ),
        "memo_narration": "{members}は、{name}という1人の住民として暮らしている。",
        "release_title": "{name}の融合が解けた",
        "release_narration": "{name}はほどけ、{members}がそれぞれの姿に戻った。",
    },
    "en": {
        "join": ", ",
        "fuse_title": "Fused into {name}",
        "fuse_narration": "{members} melted together into a single resident, {name}.",
        "fuse_narration_with": (
            "{members} melted together into a single resident, {name}. ({instruction})"
        ),
        "memo_narration": "{members} live on as a single resident, {name}.",
        "release_title": "{name} came apart",
        "release_narration": (
            "{name} came apart, and {members} returned to their own forms."
        ),
    },
}

# 融合の直後の場面を文章生成で作れなかったときの定型(HAKONIWA_TEMPLATES と同じ形)
FUSION_REACTION_TEMPLATES = {
    "ja": {
        "fusion": {
            "title": "ひとつになって",
            "narration": (
                "ひとつになった{target}の姿を、{other}はしばらく言葉もなく見つめていた。"
            ),
            "lines": [
                ("other", "えっ……ほ、本当にひとつになっちゃったの？"),
                (
                    "target",
                    "うん。変な感じだけど、どの思い出も、ちゃんと自分のものだよ",
                ),
            ],
            "mood_delta": {"target": 3, "other": 2},
        },
        "fusion_solo": {
            "title": "ひとつになって",
            "narration": (
                "{target}は、ひとつになったばかりの体を確かめるように、"
                "ゆっくりと手を握っては開いていた。"
            ),
            "lines": [
                ("target", "……不思議。いくつもの思い出が、ぜんぶ自分のものみたい"),
            ],
            "mood_delta": {"target": 3},
        },
    },
    "en": {
        "fusion": {
            "title": "Becoming One",
            "narration": (
                "{other} stared at {target}, now a single person, without a word "
                "for a while."
            ),
            "lines": [
                ("other", "Wait... y-you really became one person?"),
                (
                    "target",
                    "Yeah. It feels strange, but every memory feels like my own.",
                ),
            ],
            "mood_delta": {"target": 3, "other": 2},
        },
        "fusion_solo": {
            "title": "Becoming One",
            "narration": (
                "{target} slowly opened and closed a hand, as if checking the body "
                "that had only just become one."
            ),
            "lines": [
                ("target", "...How strange. All these memories feel like my own."),
            ],
            "mood_delta": {"target": 3},
        },
    },
}
