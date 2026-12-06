"""AI箱庭の「関わり方」の状態遷移(純粋関数)。

世界のメモ・掟の相性・1日1回の介入・タッチの気分の変化・住民との会話の履歴と、
会話文が変身・元に戻す指示かどうかの判定(言い回しの規則)を扱う。

状態に足す項目:
    world_memo: str
    player_name: str(住民がプレイヤーを呼ぶときの名前。空なら名前で呼ばない)
    intervention: 次の「1日進める」で効かせる介入(watch は何もしない)
    chat_histories: {住民 id: [{role: player | resident | system, text, kind?}]}
        (kind が greeting / touch の項目は、会話の外での一言・タッチの反応)
    pending_reactions: [{id, resident_id, kind: transform | reality, change_text,
        bystander_ids, day, from_chat}]
        (変身・改変のあと、まだ生成していない周りの反応。「反応を見る」で 1 件ずつ作る)
    experiment_theme: {preset_id: プリセット id | None, text: 自由文} | None
    theme_stats: {swap_active_days, dress_active_days}(実験テーマの進み具合)
    observations: {rules_seen, dress_seen, swap_seen, dissonance_max}
        (観察記録の判定に使う、状態だけからは戻せない観測の事実。保存のたびに積む)
"""

from __future__ import annotations

import re
from copy import deepcopy
from typing import Any

from ..consts.hakoniwa import (
    HAKONIWA_AFFINITY_MAX,
    HAKONIWA_AFFINITY_MIN,
    HAKONIWA_RULE_MAP,
)
from ..consts.hakoniwa_play import (
    CHAT_ALTERATION_MARKERS,
    CHAT_CLEAR_PATTERNS,
    CHAT_CONTINUATION_CHARS,
    CHAT_TRANSFORM_PATTERNS,
    HAKONIWA_CHAT_ASIDE_KINDS,
    HAKONIWA_CHAT_HISTORY_MAX,
    HAKONIWA_CHAT_MESSAGE_MAX,
    HAKONIWA_EVENT_CHAT_CONTEXT,
    HAKONIWA_EVENT_CHAT_DAYS,
    HAKONIWA_INTERVENTIONS,
    HAKONIWA_PENDING_REACTIONS_MAX,
    HAKONIWA_PLAYER_NAME_MAX,
    HAKONIWA_RULE_SYNERGIES,
    HAKONIWA_THEME_DRESS_TARGET_DAYS,
    HAKONIWA_THEME_PRESETS,
    HAKONIWA_THEME_TEXT_MAX,
    HAKONIWA_WORLD_MEMO_MAX,
    INTERVENTION_ARC_BOOST_AFFINITY,
    PLAYER_AFFINITY_CLOSE_MIN,
    PLAYER_AFFINITY_HOSTILE_MAX,
    PLAYER_AFFINITY_NEUTRAL_MAX,
    PLAYER_AFFINITY_TALK_DELTA_LIMIT,
    PLAYER_AFFINITY_WARY_BELOW,
    TOUCH_PARTS,
    TOUCH_TOLERANT_MOOD,
)
from ..consts.hakoniwa_story import DISSONANCE_CONFRONTATION_THRESHOLD
from . import hakoniwa_story as story
from .hakoniwa_errors import HakoniwaError

CHAT_ROLES = ("player", "resident", "system")
REACTION_KINDS = ("transform", "reality", "fusion")
THEME_STAT_KEYS = ("swap_active_days", "dress_active_days")


def normalize_play(source: dict[str, Any], normalized: dict[str, Any]) -> None:
    """読み込んだ状態の関わり方の項目を、正規化中の状態 normalized へ写す。"""
    normalized["world_memo"] = str(source.get("world_memo") or "")[
        :HAKONIWA_WORLD_MEMO_MAX
    ]
    normalized["player_name"] = _one_line(source.get("player_name"))[
        :HAKONIWA_PLAYER_NAME_MAX
    ]
    choice = source.get("intervention")
    normalized["intervention"] = choice if choice in HAKONIWA_INTERVENTIONS else "watch"
    ids = {resident["id"] for resident in normalized["residents"]}
    histories = source.get("chat_histories")
    normalized["chat_histories"] = {
        str(key): [
            dict(item)
            for item in value
            if isinstance(item, dict) and item.get("role") in CHAT_ROLES
        ][-HAKONIWA_CHAT_HISTORY_MAX:]
        for key, value in (histories.items() if isinstance(histories, dict) else [])
        if str(key) in ids and isinstance(value, list)
    }
    theme = source.get("experiment_theme")
    try:
        normalized["experiment_theme"] = (
            validate_theme(theme.get("preset_id"), theme.get("text"))
            if isinstance(theme, dict)
            else None
        )
    except HakoniwaError:
        normalized["experiment_theme"] = None
    stats = source.get("theme_stats")
    stats = stats if isinstance(stats, dict) else {}
    normalized["theme_stats"] = {
        key: max(0, _int(stats.get(key))) for key in THEME_STAT_KEYS
    }
    normalized["observations"] = _normalize_observations(source.get("observations"))
    normalized["pending_reactions"] = _normalize_reactions(
        source.get("pending_reactions"), ids
    )


def _normalize_reactions(source: Any, resident_ids: set[str]) -> list[dict[str, Any]]:
    """まだ見ていない反応を整える。住民がいなくなったものと、形の違うものは捨てる。"""
    kept: list[dict[str, Any]] = []
    for item in source if isinstance(source, list) else []:
        if not isinstance(item, dict):
            continue
        resident_id = str(item.get("resident_id") or "")
        if (
            not item.get("id")
            or resident_id not in resident_ids
            or item.get("kind") not in REACTION_KINDS
        ):
            continue
        bystanders = item.get("bystander_ids")
        kept.append(
            {
                "id": str(item["id"]),
                "resident_id": resident_id,
                "kind": str(item["kind"]),
                "change_text": str(item.get("change_text") or ""),
                "bystander_ids": [
                    str(other)
                    for other in (bystanders if isinstance(bystanders, list) else [])
                    if str(other) in resident_ids and str(other) != resident_id
                ],
                "day": _int(item.get("day")),
                "from_chat": item.get("from_chat") is True,
            }
        )
    return kept[-HAKONIWA_PENDING_REACTIONS_MAX:]


def initial_play_state() -> dict[str, Any]:
    return {
        "world_memo": "",
        "player_name": "",
        "intervention": "watch",
        "chat_histories": {},
        "pending_reactions": [],
        "experiment_theme": None,
        "theme_stats": dict.fromkeys(THEME_STAT_KEYS, 0),
        "observations": _normalize_observations(None),
    }


def _int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


# --- 世界のメモ ---


def validate_world_memo(memo: Any) -> str:
    text = str(memo or "").strip()
    if len(text) > HAKONIWA_WORLD_MEMO_MAX:
        raise HakoniwaError(
            "invalid_world_memo", f"世界のメモは{HAKONIWA_WORLD_MEMO_MAX}文字までです"
        )
    return text


def world_memo(state: dict[str, Any]) -> str:
    return str(state.get("world_memo") or "").strip()


# --- プレイヤーの名前 ---


def _one_line(value: Any) -> str:
    """改行や連続した空白を1つの空白にまとめる(名前はプロンプトの1文の中に入れる)。"""
    return " ".join(str(value or "").split())


def validate_player_name(name: Any) -> str:
    text = _one_line(name)
    if len(text) > HAKONIWA_PLAYER_NAME_MAX:
        raise HakoniwaError(
            "invalid_player_name",
            f"あなたの名前は{HAKONIWA_PLAYER_NAME_MAX}文字までです",
        )
    return text


def player_name(state: dict[str, Any]) -> str:
    return _one_line(state.get("player_name"))


# --- 掟の相性 ---


def active_synergies(state: dict[str, Any]) -> list[dict[str, Any]]:
    active = set(state.get("active_rules", []))
    return [
        synergy
        for synergy in HAKONIWA_RULE_SYNERGIES
        if all(card_id in active for card_id in synergy["cards"])
    ]


def card_synergies(
    state: dict[str, Any], card_id: str, language: str
) -> list[dict[str, Any]]:
    """掟カードに出す相性の案内(相手の掟・名前・一言・発動中か)。"""
    lang = "ja" if language == "ja" else "en"
    active = set(state.get("active_rules", []))
    return [
        {
            "with_id": next(other for other in synergy["cards"] if other != card_id),
            "label": synergy["text"][lang]["label"],
            "hint": synergy["text"][lang]["hint"],
            "active": all(item in active for item in synergy["cards"]),
        }
        for synergy in HAKONIWA_RULE_SYNERGIES
        if card_id in synergy["cards"]
    ]


# --- 1日1回の介入 ---


def available_interventions(state: dict[str, Any]) -> list[str]:
    """選べる介入。見守る・後押しの枠・書き換えの枠の3つを、世界の状況で出し分ける。

    後押しの枠は、物語の弧があれば arc_boost、適応中の住民がいれば adaptation_care、
    どちらも無ければ nudge。書き換えの枠は、違和感が「ざわめき」以上で公認前なら
    dissonance_push、それ以外は rewrite。
    """
    if story.active_arcs(state):
        support = "arc_boost"
    elif any(
        story.resident_adaptation(state, resident) is not None
        for resident in state.get("residents", [])
    ):
        support = "adaptation_care"
    else:
        support = "nudge"
    stirring = (
        story.dissonance_enabled(state)
        and not story.player_known(state)
        and story.dissonance_stage(story.dissonance_value(state)) != "stillness"
    )
    return ["watch", support, "dissonance_push" if stirring else "rewrite"]


def set_intervention(state: dict[str, Any], choice: str) -> dict[str, Any]:
    """次の「1日進める」で効かせる介入を選ぶ(進めるまでは選び直せる)。"""
    if choice not in available_interventions(state):
        raise HakoniwaError("invalid_intervention", "いまは選べない介入です")
    return {**state, "intervention": choice}


def pending_intervention(state: dict[str, Any]) -> str | None:
    """1日進めるときに効かせる介入。見守るか、いまの状況で選べないものなら None。"""
    choice = state.get("intervention")
    if choice == "watch" or choice not in available_interventions(state):
        return None
    return str(choice)


def boost_arc_relationships(state: dict[str, Any]) -> dict[str, Any]:
    """物語の弧の後押し: 最初の弧の担い手どうしの好感度を少し上げる。"""
    arcs = story.active_arcs(state)
    if not arcs:
        return state
    members = list(arcs[0].get("resident_ids") or [])
    new_state = deepcopy(state)
    for resident in new_state["residents"]:
        if resident["id"] not in members:
            continue
        for other in members:
            if other != resident["id"] and other in resident["affinities"]:
                resident["affinities"][other] = max(
                    HAKONIWA_AFFINITY_MIN,
                    min(
                        HAKONIWA_AFFINITY_MAX,
                        int(resident["affinities"][other])
                        + INTERVENTION_ARC_BOOST_AFFINITY,
                    ),
                )
    return new_state


# --- タッチ ---


def validate_touch_part(part: Any) -> str:
    if part not in TOUCH_PARTS:
        raise HakoniwaError("invalid_touch_part", "触れた部位が正しくありません")
    return str(part)


def touch_mood_delta(resident: dict[str, Any], part: str) -> int:
    """頭は好意的(+2)。胸・腰は、機嫌が良いかプレイヤーと仲が良ければ照れつつ受け入れ、
    そうでなければ下がる。プレイヤーを嫌っている住民は頭でも気分が上がらない。"""
    tier = player_affinity_tier(resident)
    tolerant = int(resident.get("mood") or 50) >= TOUCH_TOLERANT_MOOD or tier in (
        "friendly",
        "close",
    )
    if part == "head":
        return 0 if tier in ("hostile", "wary") else 2
    if part == "chest":
        return 1 if tolerant else -2
    return 0 if tolerant else -3


def adjust_mood(state: dict[str, Any], resident_id: str, delta: int) -> dict[str, Any]:
    new_state = deepcopy(state)
    for resident in new_state["residents"]:
        if resident["id"] == resident_id:
            resident["mood"] = max(0, min(100, int(resident["mood"]) + int(delta)))
    return new_state


# --- プレイヤーへの好感度 ---


def player_affinity(resident: dict[str, Any]) -> int:
    try:
        value = int(resident.get("player_affinity") or 0)
    except (TypeError, ValueError):
        return 0
    return max(HAKONIWA_AFFINITY_MIN, min(HAKONIWA_AFFINITY_MAX, value))


def player_affinity_tier(resident: dict[str, Any]) -> str:
    """プレイヤーへの好感度の段階(hostile / wary / neutral / friendly / close)。"""
    value = player_affinity(resident)
    if value <= PLAYER_AFFINITY_HOSTILE_MAX:
        return "hostile"
    if value < PLAYER_AFFINITY_WARY_BELOW:
        return "wary"
    if value <= PLAYER_AFFINITY_NEUTRAL_MAX:
        return "neutral"
    if value < PLAYER_AFFINITY_CLOSE_MIN:
        return "friendly"
    return "close"


def clamp_talk_affinity_delta(value: Any) -> int:
    """会話1回の好感度の変化を ±PLAYER_AFFINITY_TALK_DELTA_LIMIT に収める。読めなければ 0。"""
    try:
        delta = int(value)
    except (TypeError, ValueError):
        return 0
    limit = PLAYER_AFFINITY_TALK_DELTA_LIMIT
    return max(-limit, min(limit, delta))


def adjust_player_affinity(
    state: dict[str, Any], resident_id: str, delta: int
) -> dict[str, Any]:
    new_state = deepcopy(state)
    for resident in new_state["residents"]:
        if resident["id"] == resident_id:
            resident["player_affinity"] = max(
                HAKONIWA_AFFINITY_MIN,
                min(HAKONIWA_AFFINITY_MAX, player_affinity(resident) + int(delta)),
            )
    return new_state


# --- 会話 ---


def validate_chat_message(message: Any) -> str:
    text = str(message or "").strip()
    if not text:
        raise HakoniwaError("empty_message", "メッセージを入力してください")
    if len(text) > HAKONIWA_CHAT_MESSAGE_MAX:
        raise HakoniwaError(
            "invalid_message",
            f"メッセージは{HAKONIWA_CHAT_MESSAGE_MAX}文字までです",
        )
    return text


def _instruction_match(pattern: str, text: str) -> bool:
    """言い回しに一致し、直後が「〜してる」「〜てた」のような様子の言い方でないか。"""
    for match in re.finditer(pattern, text, flags=re.IGNORECASE):
        following = text[match.end() : match.end() + 1]
        if not following or following not in CHAT_CONTINUATION_CHARS:
            return True
    return False


def detect_chat_alteration(message: str) -> dict[str, str]:
    """会話文が、変身(transform)か元に戻す(clear)指示かを言い回しで判定する。

    戻り値 {action: transform | clear | none, instruction}。疑問文や感想は none。
    """
    text = str(message or "").strip()
    if not text:
        return {"action": "none", "instruction": ""}
    if any(_instruction_match(pattern, text) for pattern in CHAT_CLEAR_PATTERNS):
        return {"action": "clear", "instruction": text}
    if "?" in text or "？" in text:
        return {"action": "none", "instruction": ""}
    if any(_instruction_match(pattern, text) for pattern in CHAT_TRANSFORM_PATTERNS):
        return {"action": "transform", "instruction": text}
    return {"action": "none", "instruction": ""}


def alteration_candidate(message: str) -> bool:
    """言い回しで決まらなかった文のうち、LLM の分類に回す価値があるもの。"""
    text = str(message or "").strip().lower()
    if not text or "?" in text or "？" in text:
        return False
    return any(marker in text for marker in CHAT_ALTERATION_MARKERS)


def chat_history(state: dict[str, Any], resident_id: str) -> list[dict[str, Any]]:
    items = (state.get("chat_histories") or {}).get(resident_id)
    return [dict(item) for item in items] if isinstance(items, list) else []


def append_chat(
    state: dict[str, Any], resident_id: str, entries: list[dict[str, Any]]
) -> dict[str, Any]:
    """会話の履歴に足す(住民ごとに直近 HAKONIWA_CHAT_HISTORY_MAX 件)。

    話した日を day に残す(出来事へ渡す直近の会話を日で絞るため)。
    """
    histories = {
        key: [dict(item) for item in value]
        for key, value in (state.get("chat_histories") or {}).items()
    }
    day = int(state.get("day") or 1)
    added = [{**item, "day": item.get("day", day)} for item in entries]
    items = [*histories.get(resident_id, []), *added]
    histories[resident_id] = items[-HAKONIWA_CHAT_HISTORY_MAX:]
    return {**state, "chat_histories": histories}


def append_chat_aside(
    state: dict[str, Any], resident_id: str, entry: dict[str, Any]
) -> dict[str, Any]:
    """一言・タッチの反応(kind が HAKONIWA_CHAT_ASIDE_KINDS)を会話の履歴に足す。

    末尾がすでに一言・タッチなら置き換える(続けて押しても会話が押し出されないように)。
    """
    items = chat_history(state, resident_id)
    if items and items[-1].get("kind") in HAKONIWA_CHAT_ASIDE_KINDS:
        histories = dict(state.get("chat_histories") or {})
        histories[resident_id] = items[:-1]
        state = {**state, "chat_histories": histories}
    return append_chat(state, resident_id, [entry])


def recent_chat_for_events(
    state: dict[str, Any], resident_id: str
) -> list[dict[str, Any]]:
    """出来事に渡す、住民とプレイヤーの直近の会話(今日と前日、最大 HAKONIWA_EVENT_CHAT_CONTEXT 件)。

    日の無い古い履歴は、いつ話したか分からないので直近として扱う。一言・タッチの反応は除く。
    """
    oldest = int(state.get("day") or 1) - HAKONIWA_EVENT_CHAT_DAYS + 1
    items = [
        entry
        for entry in chat_history(state, resident_id)
        if (not isinstance(entry.get("day"), int) or entry["day"] >= oldest)
        and entry.get("kind") not in HAKONIWA_CHAT_ASIDE_KINDS
    ]
    return items[-HAKONIWA_EVENT_CHAT_CONTEXT:]


def forget_chat(state: dict[str, Any], resident_id: str) -> dict[str, Any]:
    histories = {
        key: value
        for key, value in (state.get("chat_histories") or {}).items()
        if key != resident_id
    }
    return {**state, "chat_histories": histories}


# --- 変身・改変のあとの反応(あとから見る) ---


def pending_reactions(state: dict[str, Any]) -> list[dict[str, Any]]:
    """まだ生成していない、変身・改変のあとの周りの反応。"""
    return [dict(item) for item in state.get("pending_reactions") or []]


def add_pending_reaction(
    state: dict[str, Any],
    reaction_id: str,
    *,
    resident_id: str,
    kind: str,
    change_text: str,
    bystander_ids: list[str],
    from_chat: bool = False,
) -> dict[str, Any]:
    """変身・改変のあとの反応を、あとから見るものとして残した状態を返す。

    同じ住民の前の反応は捨てる(いまの姿への反応だけを残す)。
    """
    kept = [
        item
        for item in pending_reactions(state)
        if item.get("resident_id") != resident_id
    ]
    kept.append(
        {
            "id": reaction_id,
            "resident_id": resident_id,
            "kind": kind,
            "change_text": change_text,
            "bystander_ids": list(bystander_ids),
            "day": _int(state.get("day")),
            "from_chat": from_chat,
        }
    )
    return {**state, "pending_reactions": kept[-HAKONIWA_PENDING_REACTIONS_MAX:]}


def take_pending_reaction(
    state: dict[str, Any], reaction_id: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    """あとから見る反応を 1 件取り出し、(取り除いた状態, その反応) を返す。"""
    items = pending_reactions(state)
    entry = next((item for item in items if item.get("id") == reaction_id), None)
    if entry is None:
        raise HakoniwaError(
            "reaction_not_found",
            "この反応はもう見られません(日が進んだか、見終えています)",
        )
    rest = [item for item in items if item.get("id") != reaction_id]
    return {**state, "pending_reactions": rest}, entry


def clear_pending_reactions(state: dict[str, Any]) -> dict[str, Any]:
    """日が進んだら、見ていない反応は捨てる(その場の反応なので、翌日には作らない)。"""
    if not state.get("pending_reactions"):
        return state
    return {**state, "pending_reactions": []}


# --- 実験テーマ ---


def validate_theme(preset_id: Any, text: Any) -> dict[str, Any] | None:
    """実験テーマ。自由文があれば自由文、無ければプリセット。どちらも無ければ None(テーマ無し)。"""
    clean = " ".join(str(text or "").split())
    if len(clean) > HAKONIWA_THEME_TEXT_MAX:
        raise HakoniwaError(
            "invalid_theme", f"実験テーマは{HAKONIWA_THEME_TEXT_MAX}文字までです"
        )
    if clean:
        return {"preset_id": None, "text": clean}
    if preset_id in (None, ""):
        return None
    if preset_id not in HAKONIWA_THEME_PRESETS:
        raise HakoniwaError("invalid_theme", "実験テーマの指定が正しくありません")
    return {"preset_id": str(preset_id), "text": ""}


def experiment_theme(state: dict[str, Any]) -> dict[str, Any] | None:
    theme = state.get("experiment_theme")
    return dict(theme) if isinstance(theme, dict) else None


def theme_text(state: dict[str, Any]) -> str:
    """生成に渡す自由文のテーマ(プリセットや無しなら空)。"""
    theme = experiment_theme(state)
    return str(theme.get("text") or "") if theme else ""


def record_theme_day(state: dict[str, Any]) -> dict[str, Any]:
    """日の終わりに、その日に入れ替わりの朝とドレスの掟が有効だったかを数える。"""
    active = set(state.get("active_rules", []))
    stats = {
        key: _int((state.get("theme_stats") or {}).get(key)) for key in THEME_STAT_KEYS
    }
    if "swap" in active and state.get("swap_pair"):
        stats["swap_active_days"] += 1
    if "dress" in active:
        stats["dress_active_days"] += 1
    return {**state, "theme_stats": stats}


def theme_progress(state: dict[str, Any]) -> dict[str, Any] | None:
    """実験テーマの進み具合(数値だけ。文はフロントで言語に合わせて組み立てる)。"""
    theme = experiment_theme(state)
    if theme is None:
        return None
    stats = state.get("theme_stats") or {}
    preset_id = theme.get("preset_id")
    progress: dict[str, Any] = {
        "preset_id": preset_id,
        "text": str(theme.get("text") or ""),
        "day": _int(state.get("day")) or 1,
        "events": len(state.get("events") or []),
    }
    if preset_id == "swap":
        progress["swap_days"] = _int(stats.get("swap_active_days"))
        progress["swapping"] = bool(
            "swap" in state.get("active_rules", []) and state.get("swap_pair")
        )
    elif preset_id == "dress":
        progress["dress_days"] = _int(stats.get("dress_active_days"))
        progress["dress_target"] = HAKONIWA_THEME_DRESS_TARGET_DAYS
    elif preset_id == "dissonance":
        value = story.dissonance_value(state)
        progress["dissonance"] = value
        progress["dissonance_stage"] = story.dissonance_stage(value)
        progress["acknowledged"] = bool(state.get("dissonance_acknowledged"))
        # 顔なじみの世界は最初から知られているので、対面は起きない
        progress["player_presence"] = story.player_presence(state)
        progress["remaining"] = max(0, DISSONANCE_CONFRONTATION_THRESHOLD - value)
        progress["dissonance_enabled"] = story.dissonance_enabled(state)
    elif preset_id == "transform":
        progress["transform_count"] = sum(
            1
            for event in state.get("events") or []
            if event.get("kind") == "transform" and event.get("change_text")
        )
        progress["transformed_now"] = sum(
            1
            for resident in state.get("residents", [])
            if resident.get("transformation")
        )
    return progress


# --- 観察記録のための観測 ---


def _normalize_observations(source: Any) -> dict[str, Any]:
    data = source if isinstance(source, dict) else {}
    return {
        "rules_seen": sorted(
            {
                str(item)
                for item in data.get("rules_seen") or []
                if item in HAKONIWA_RULE_MAP
            }
        ),
        "dress_seen": sorted({str(item) for item in data.get("dress_seen") or []}),
        "swap_seen": bool(data.get("swap_seen")),
        "dissonance_max": max(0, _int(data.get("dissonance_max"))),
    }


def observe(state: dict[str, Any]) -> dict[str, Any]:
    """いまの状態から観測の事実を積んだ状態を返す(保存のたびに呼ぶ)。

    有効にしたことのある既定の掟、ドレスの掟の間に見た住民、入れ替わりの体験、
    違和感の到達点は、あとで状態が変わっても残す。
    """
    observed = _normalize_observations(state.get("observations"))
    active = set(state.get("active_rules", []))
    rules_seen = set(observed["rules_seen"]) | (active & set(HAKONIWA_RULE_MAP))
    dress_seen = set(observed["dress_seen"])
    if "dress" in active:
        dress_seen |= {resident["id"] for resident in state.get("residents", [])}
    return {
        **state,
        "observations": {
            "rules_seen": sorted(rules_seen),
            "dress_seen": sorted(dress_seen),
            "swap_seen": observed["swap_seen"]
            or bool("swap" in active and state.get("swap_pair")),
            "dissonance_max": max(
                observed["dissonance_max"], story.dissonance_value(state)
            ),
        },
    }
