"""AI箱庭の「融合」の状態遷移(純粋関数)。

複数の住民を1人の住民にまとめ、あとで元の住民へ戻す。融合した住民は新しい id の
ふつうの住民で、元の住民のエントリと、住民 id に紐づく記憶・会話の履歴・ほかの住民からの
好感度を fusion.sources に控える(元の住民は residents から外す)。
各関数は引数を書き換えずに新しい状態を返す。状態の形は hakoniwa_logic を参照。
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from ..consts.hakoniwa import (
    HAKONIWA_AFFINITY_MAX,
    HAKONIWA_AFFINITY_MIN,
    HAKONIWA_INTIMACY_COUNT_MAX,
    HAKONIWA_MOOD_MAX,
    HAKONIWA_MOOD_MIN,
    HAKONIWA_PLAYER_PARTNER,
)
from ..consts.hakoniwa_fusion import (
    HAKONIWA_FORMER_RESIDENTS_MAX,
    HAKONIWA_FUSION_INSTRUCTION_MAX,
    HAKONIWA_FUSION_LOST_MAX,
    HAKONIWA_FUSION_PARTNERS_MAX,
    HAKONIWA_FUSION_SOURCES_MAX,
    HAKONIWA_FUSION_WEIGHT_MAX,
    HAKONIWA_FUSION_WEIGHT_MIN,
    HAKONIWA_MEMO_FUSION_MARKERS,
)
from . import hakoniwa_logic as logic
from . import hakoniwa_play as play
from . import hakoniwa_story as story
from .hakoniwa_errors import HakoniwaError
from .hakoniwa_scene import look_tags


def _int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _clamp(value: float, low: int, high: int) -> int:
    return max(low, min(high, round(value)))


def _day(state: dict[str, Any]) -> int:
    return max(1, _int(state.get("day")))


# --- 融合する住民と割合 ---


def validate_instruction(text: Any) -> str:
    """融合の指示(任意)を整える。空でもよい。"""
    cleaned = str(text or "").strip()
    if len(cleaned) > HAKONIWA_FUSION_INSTRUCTION_MAX:
        raise HakoniwaError(
            "invalid_fusion_instruction",
            f"融合の指示は{HAKONIWA_FUSION_INSTRUCTION_MAX}文字以内にしてください",
        )
    return cleaned


def validate_members(
    state: dict[str, Any], resident_id: str, partner_ids: list[str]
) -> list[str]:
    """融合する住民の id を、中心の住民を先頭にして返す。"""
    logic.find_resident(state, resident_id)
    partners: list[str] = []
    for partner_id in partner_ids:
        partner_id = str(partner_id)
        if partner_id == resident_id or partner_id in partners:
            continue
        logic.find_resident(state, partner_id)
        partners.append(partner_id)
    if not partners:
        raise HakoniwaError(
            "fusion_partners_required", "一緒に融合する住民を1人以上選んでください"
        )
    if len(partners) > HAKONIWA_FUSION_PARTNERS_MAX:
        raise HakoniwaError(
            "fusion_too_many_partners",
            f"一緒に融合できる住民は{HAKONIWA_FUSION_PARTNERS_MAX}人までです",
        )
    members = [resident_id, *partners]
    if any(logic.swap_partner_id(state, member) for member in members):
        raise HakoniwaError(
            "fusion_in_swap",
            "入れ替わり中の住民は融合できません。先に入れ替わりの掟を外してください",
        )
    return members


def _split_percent(raw: list[float]) -> list[int]:
    """比を、合計 100 の整数(どれも 1 以上)に直す。"""
    total = sum(raw)
    if total <= 0:
        raw = [1.0] * len(raw)
        total = float(len(raw))
    exact = [value * 100 / total for value in raw]
    shares = [max(1, int(value)) for value in exact]
    order = sorted(
        range(len(raw)),
        key=lambda index: exact[index] - int(exact[index]),
        reverse=True,
    )
    step = 0
    while sum(shares) < 100:
        shares[order[step % len(order)]] += 1
        step += 1
    while sum(shares) > 100:
        largest = max(range(len(shares)), key=lambda index: shares[index])
        shares[largest] -= 1
    return shares


def normalize_weights(member_ids: list[str], weights: Any) -> dict[str, int]:
    """割合を合計 100 にそろえる。指定が無ければ均等。指定するなら全員ぶんが要る。"""
    if not weights:
        shares = _split_percent([1.0] * len(member_ids))
        return dict(zip(member_ids, shares, strict=True))
    if not isinstance(weights, dict):
        raise HakoniwaError("invalid_fusion_weights", "融合の割合が正しくありません")
    given = {str(key): _int(value) for key, value in weights.items()}
    raw: list[float] = []
    for member_id in member_ids:
        value = given.get(member_id, 0)
        if not HAKONIWA_FUSION_WEIGHT_MIN <= value <= HAKONIWA_FUSION_WEIGHT_MAX:
            raise HakoniwaError(
                "invalid_fusion_weights",
                "融合の割合は、融合する住民の全員ぶんを指定してください",
            )
        raw.append(float(value))
    return dict(zip(member_ids, _split_percent(raw), strict=True))


def main_member_id(member_ids: list[str], weights: dict[str, int]) -> str:
    """名前を引き継ぐ住民(割合が最大。同率なら並びの先 = 中心の住民)。"""
    return max(member_ids, key=lambda member_id: weights.get(member_id, 0))


# --- 元の住民の控え ---


def _look_record(state: dict[str, Any], resident: dict[str, Any]) -> dict[str, Any]:
    """その時点で見えている姿(画像とタグ)。"""
    look = logic.display_look(state, resident)
    return {
        "kind": str(look.get("kind") or "base"),
        "file": look.get("file") or None,
        "bundled": bool(look.get("bundled")),
        "tags": look_tags(state, resident),
    }


def _snapshot(
    state: dict[str, Any], resident: dict[str, Any], weight: float
) -> dict[str, Any]:
    resident_id = resident["id"]
    return {
        "resident": deepcopy(resident),
        "weight": weight,
        "fused_day": _day(state),
        "look": _look_record(state, resident),
        "memories": deepcopy((state.get("memories") or {}).get(resident_id) or []),
        "chat_history": deepcopy(
            (state.get("chat_histories") or {}).get(resident_id) or []
        ),
        # ほかの住民からの好感度・記録は、一覧から外すときに入れる
        "relations_from": {},
    }


def flatten_sources(
    state: dict[str, Any], member_ids: list[str], weights: dict[str, int]
) -> list[dict[str, Any]]:
    """融合する住民を、元の住民の控えの並びにする。

    すでに融合している住民は、控えている元の住民へ開く(割合は掛け合わせる)。
    割合は整える前の値(合計は 100 と限らない)。
    """
    flat: list[dict[str, Any]] = []
    for member_id in member_ids:
        member = logic.find_resident(state, member_id)
        share = float(weights.get(member_id, 0))
        inner = logic.fusion_sources(member)
        if not inner:
            flat.append(_snapshot(state, member, share))
            continue
        for source in inner:
            entry = deepcopy(source)
            entry["weight"] = share * _int(source.get("weight")) / 100
            flat.append(entry)
    return flat


def trim_sources(
    sources: list[dict[str, Any]], day: int, language: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """元の姿を上限まで残し、(残る控え, 失われる住民 [{id, name, day}]) を返す。

    超えた分は、融合した日が古い順(同じ日なら割合が小さい順)に失われる。
    残る控えの割合は合計 100 にそろえ直す。
    """
    overflow = len(sources) - HAKONIWA_FUSION_SOURCES_MAX
    dropped: set[int] = set()
    if overflow > 0:
        order = sorted(
            range(len(sources)),
            key=lambda index: (
                _int(sources[index].get("fused_day")),
                float(sources[index].get("weight") or 0),
                index,
            ),
        )
        dropped = set(order[:overflow])
    kept = [
        deepcopy(item) for index, item in enumerate(sources) if index not in dropped
    ]
    shares = _split_percent([float(item.get("weight") or 0) for item in kept])
    for item, share in zip(kept, shares, strict=True):
        item["weight"] = share
    lost = [
        {
            "id": str(sources[index]["resident"].get("id") or ""),
            "name": logic.resident_name(sources[index]["resident"], language),
            "day": day,
        }
        for index in sorted(dropped)
    ]
    return kept, lost


def fusion_outcome(
    state: dict[str, Any],
    member_ids: list[str],
    weights: dict[str, int],
    language: str,
) -> dict[str, Any]:
    """融合の結果の見通し {main_id, name, sources, lost}。

    name は割合が最大の住民の名前。sources は残る控え、lost は失われる元の住民。
    """
    main_id = main_member_id(member_ids, weights)
    sources, lost = trim_sources(
        flatten_sources(state, member_ids, weights), _day(state), language
    )
    return {
        "main_id": main_id,
        "name": logic.resident_name(logic.find_resident(state, main_id), language),
        "sources": sources,
        "lost": lost,
    }


def blend_numbers(
    state: dict[str, Any], member_ids: list[str], weights: dict[str, int]
) -> dict[str, Any]:
    """融合した住民の気分・好感度・記録を、元の住民の値から決める。

    気分と好感度は割合での平均、エッチの記録は合計(初めての日はいちばん早い日)。
    """
    members = [logic.find_resident(state, member_id) for member_id in member_ids]

    def average(values: list[int]) -> float:
        return sum(
            value * weights.get(member["id"], 0)
            for value, member in zip(values, members, strict=True)
        ) / max(1, sum(weights.get(member["id"], 0) for member in members))

    others = [item for item in state["residents"] if item["id"] not in member_ids]
    intimacy: dict[str, dict[str, Any]] = {}
    for partner in [HAKONIWA_PLAYER_PARTNER, *(item["id"] for item in others)]:
        count = sum(logic.intimacy_count(member, partner) for member in members)
        if count <= 0:
            continue
        first_days = [
            record["first_day"]
            for member in members
            if isinstance(record := (member.get("intimacy") or {}).get(partner), dict)
            and isinstance(record.get("first_day"), int)
        ]
        intimacy[partner] = {
            "count": min(count, HAKONIWA_INTIMACY_COUNT_MAX),
            "first_day": min(first_days) if first_days else None,
        }
    return {
        "mood": _clamp(
            average([_int(member.get("mood")) for member in members]),
            HAKONIWA_MOOD_MIN,
            HAKONIWA_MOOD_MAX,
        ),
        "player_affinity": _clamp(
            average([play.player_affinity(member) for member in members]),
            HAKONIWA_AFFINITY_MIN,
            HAKONIWA_AFFINITY_MAX,
        ),
        "affinities": {
            other["id"]: _clamp(
                average(
                    [
                        _int((member.get("affinities") or {}).get(other["id"]))
                        for member in members
                    ]
                ),
                HAKONIWA_AFFINITY_MIN,
                HAKONIWA_AFFINITY_MAX,
            )
            for other in others
        },
        "intimacy": intimacy,
    }


# --- 融合する・元に戻す ---


def _former_record(state: dict[str, Any], resident: dict[str, Any]) -> dict[str, Any]:
    look = _look_record(state, resident)
    return {
        "name": str(resident.get("name") or ""),
        "preset_id": resident.get("preset_id") or None,
        "look": look,
        "day": _day(state),
    }


def _drop_reactions(state: dict[str, Any], resident_id: str) -> dict[str, Any]:
    """居なくなる住民の、まだ見ていない反応を捨てる(居合わせる側からも外す)。"""
    kept = []
    for item in play.pending_reactions(state):
        if item.get("resident_id") == resident_id:
            continue
        item["bystander_ids"] = [
            other for other in item.get("bystander_ids") or [] if other != resident_id
        ]
        kept.append(item)
    return {**state, "pending_reactions": kept}


def _leave(state: dict[str, Any], resident_id: str) -> dict[str, Any]:
    """一覧から外した住民に紐づく記憶・弧・会話の履歴・反応待ちを片付ける。"""
    return _drop_reactions(
        play.forget_chat(story.forget_resident(state, resident_id), resident_id),
        resident_id,
    )


def _trim_former(former: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return dict(list(former.items())[-HAKONIWA_FORMER_RESIDENTS_MAX:])


def fuse_residents(
    state: dict[str, Any],
    member_ids: list[str],
    weights: dict[str, int],
    profile: dict[str, Any],
    *,
    origin: str,
    instruction: str,
    new_id: str,
    language: str,
) -> dict[str, Any]:
    """住民を1人に融合した状態を返す。

    member_ids は validate_members、weights は normalize_weights を通したもの。
    profile は融合した住民の人物像 {gender, gender_label, age, job, personality, pronoun,
    voice, story, appearance_text, base_tags}(hakoniwa_generation.plan_fusion)。
    名前は割合が最大の住民から引き継ぐ。
    """
    day = _day(state)
    outcome = fusion_outcome(state, member_ids, weights, language)
    blended = blend_numbers(state, member_ids, weights)
    members = [logic.find_resident(state, member_id) for member_id in member_ids]
    main = logic.find_resident(state, outcome["main_id"])
    center = members[0]
    position = next(
        index
        for index, item in enumerate(state["residents"])
        if item["id"] == center["id"]
    )
    sources = {item["resident"]["id"]: item for item in outcome["sources"]}

    new_state = deepcopy(state)
    former = dict(new_state.get("former_residents") or {})
    carried_lost: list[dict[str, Any]] = []
    for member in members:
        member_id = member["id"]
        former[member_id] = _former_record(state, member)
        carried_lost.extend((member.get("fusion") or {}).get("lost") or [])
        relations = logic.detach_resident(new_state, member_id)
        if member_id in sources:
            # 一緒に融合する住民どうしの値は、それぞれの控えのエントリに残っている
            sources[member_id]["relations_from"] = {
                key: value for key, value in relations.items() if key not in member_ids
            }
        new_state = _leave(new_state, member_id)

    entry = logic.custom_resident(
        name=outcome["name"],
        personality=str(
            profile.get("personality")
            or logic.resident_text(main, language)["personality"]
            or outcome["name"]
        ),
        gender=str(profile.get("gender") or logic.resident_gender(main)),
        appearance_text=str(profile.get("appearance_text") or ""),
        base_tags=str(profile.get("base_tags") or ""),
        age=str(profile.get("age") or ""),
        job=str(profile.get("job") or ""),
        pronoun=str(profile.get("pronoun") or ""),
        address_style=logic.resident_address_style(main),
        gender_label=str(profile.get("gender_label") or ""),
    )
    entry.update(
        id=new_id,
        mood=blended["mood"],
        player_affinity=blended["player_affinity"],
        current_area=center.get("current_area") or entry["current_area"],
        fusion={
            "day": day,
            "origin": origin,
            "instruction": instruction,
            "story": str(profile.get("story") or ""),
            "voice": str(profile.get("voice") or ""),
            "sources": outcome["sources"],
            "lost": [*carried_lost, *outcome["lost"]][-HAKONIWA_FUSION_LOST_MAX:],
        },
    )
    for other in new_state["residents"]:
        value = blended["affinities"].get(other["id"], 0)
        entry["affinities"][other["id"]] = value
        other["affinities"][new_id] = value
        record = blended["intimacy"].get(other["id"])
        if record:
            entry["intimacy"][other["id"]] = dict(record)
            other.setdefault("intimacy", {})[new_id] = dict(record)
    player_record = blended["intimacy"].get(HAKONIWA_PLAYER_PARTNER)
    if player_record:
        entry["intimacy"][HAKONIWA_PLAYER_PARTNER] = dict(player_record)
    new_state["residents"].insert(min(position, len(new_state["residents"])), entry)
    new_state["former_residents"] = _trim_former(former)
    return new_state


def release_fusion(
    state: dict[str, Any], resident_id: str
) -> tuple[dict[str, Any], list[str]]:
    """融合を解き、控えていた元の住民を全員戻した状態と、戻った住民の id を返す。

    元の住民は控えた時点の状態へ戻る(融合している間の会話・好感度・変身は残らない)。
    持ち帰るのは、いまいる場所だけ。
    """
    fused = logic.find_resident(state, resident_id)
    sources = logic.fusion_sources(fused)
    if not sources:
        raise HakoniwaError("fusion_not_fused", "この住民は融合していません")
    if logic.swap_partner_id(state, resident_id):
        raise HakoniwaError(
            "fusion_in_swap",
            "入れ替わり中の住民は元に戻せません。先に入れ替わりの掟を外してください",
        )
    position = next(
        index
        for index, item in enumerate(state["residents"])
        if item["id"] == resident_id
    )
    new_state = deepcopy(state)
    former = dict(new_state.get("former_residents") or {})
    former[resident_id] = _former_record(state, fused)
    logic.detach_resident(new_state, resident_id)
    new_state = _leave(new_state, resident_id)

    present_ids = {item["id"] for item in new_state["residents"]}
    restored: list[dict[str, Any]] = []
    memories = dict(new_state.get("memories") or {})
    histories = dict(new_state.get("chat_histories") or {})
    for source in sources:
        entry = deepcopy(source["resident"])
        if entry["id"] in present_ids:
            raise HakoniwaError("duplicate_resident", "同じ住民がすでにいます")
        entry["current_area"] = fused.get("current_area") or entry.get("current_area")
        restored.append(entry)
        memories[entry["id"]] = deepcopy(source.get("memories") or [])
        histories[entry["id"]] = deepcopy(source.get("chat_history") or [])
        former.pop(entry["id"], None)
    new_state["residents"][position:position] = restored
    present = {item["id"]: item for item in new_state["residents"]}

    for source, entry in zip(sources, restored, strict=True):
        own_id = entry["id"]
        # 控えている間に居なくなった相手への値は捨てる
        entry["affinities"] = {
            key: _int(value)
            for key, value in (entry.get("affinities") or {}).items()
            if key in present and key != own_id
        }
        entry["intimacy"] = {
            key: value
            for key, value in (entry.get("intimacy") or {}).items()
            if key == HAKONIWA_PLAYER_PARTNER or (key in present and key != own_id)
        }
        for other_id, relation in (source.get("relations_from") or {}).items():
            other = present.get(other_id)
            if other is None or other_id == own_id:
                continue
            if relation.get("affinity") is not None:
                other["affinities"][own_id] = _int(relation["affinity"])
            if relation.get("intimacy"):
                other.setdefault("intimacy", {})[own_id] = dict(relation["intimacy"])
    # 控えた後に加わった住民などとの欠けた好感度は、相手の値(無ければ 0)でそろえる
    for entry in restored:
        for other in new_state["residents"]:
            if other["id"] == entry["id"]:
                continue
            value = entry["affinities"].get(
                other["id"], _int(other["affinities"].get(entry["id"]))
            )
            entry["affinities"].setdefault(other["id"], value)
            other["affinities"].setdefault(entry["id"], value)

    new_state["memories"] = memories
    new_state["chat_histories"] = histories
    new_state["former_residents"] = _trim_former(former)
    # 控えは読み込み時の正規化(プリセットの版の更新など)を受けていないので、ここで通す
    return logic.normalize_state(new_state), [entry["id"] for entry in restored]


# --- 世界のメモからの融合 ---


def memo_fusion_marked(memo: Any) -> bool:
    """世界のメモに、融合を思わせる目印の語があるか(読み取りの文章生成を行うかの判断)。"""
    text = str(memo or "").casefold()
    return any(marker in text for marker in HAKONIWA_MEMO_FUSION_MARKERS)


def memo_fusion_planned(state: dict[str, Any]) -> bool:
    """いまの世界のメモについて、融合の読み取りを済ませているか。"""
    record = state.get("memo_fusion")
    return isinstance(record, dict) and record.get("memo") == play.world_memo(state)


def set_memo_fusion(
    state: dict[str, Any], groups: list[dict[str, Any]]
) -> dict[str, Any]:
    """いまの世界のメモから読み取った融合の組を保存した状態を返す。"""
    return {
        **state,
        "memo_fusion": {"memo": play.world_memo(state), "groups": deepcopy(groups)},
    }


def memo_fusion_groups(state: dict[str, Any]) -> list[dict[str, Any]]:
    """いまの世界のメモから読み取った融合の組(読み取っていなければ空)。"""
    if not memo_fusion_planned(state):
        return []
    return list(state["memo_fusion"].get("groups") or [])


def holder_of(state: dict[str, Any], member_id: str) -> dict[str, Any] | None:
    """その住民、またはその住民を控えている融合した住民の、いまのエントリ。"""
    for resident in state["residents"]:
        if resident["id"] == member_id:
            return resident
        if any(
            source["resident"].get("id") == member_id
            for source in logic.fusion_sources(resident)
        ):
            return resident
    return None


def member_name(state: dict[str, Any], member_id: str, language: str) -> str:
    """住民の名前。控えに回った住民・いまは居ない住民も引く(分からなければ "?")。"""
    for resident in state["residents"]:
        if resident["id"] == member_id:
            return logic.resident_name(resident, language)
        for source in logic.fusion_sources(resident):
            if source["resident"].get("id") == member_id:
                return logic.resident_name(source["resident"], language)
    return logic.former_resident_name(state, member_id, language) or "?"


def resolve_memo_group(state: dict[str, Any], group: dict[str, Any]) -> dict[str, Any]:
    """メモから読み取った融合の組を、いまの住民に当てはめる。

    戻り値 {resident_ids, weights, status, reason}。status は applied(全員がすでに
    同じ住民に融合している)/ pending(これから融合できる)/ invalid(融合できない)。
    weights は、メモに割合があったときだけ {いまの住民 id: 割合}(合計 100)。
    """
    holders: list[str] = []
    weights: dict[str, int] = {}
    member_weights = list(group.get("weights") or [])
    for index, member_id in enumerate(group.get("member_ids") or []):
        holder = holder_of(state, str(member_id))
        if holder is None:
            return {
                "resident_ids": [],
                "weights": {},
                "status": "invalid",
                "reason": "member_missing",
            }
        if holder["id"] not in holders:
            holders.append(holder["id"])
        if member_weights:
            weights[holder["id"]] = weights.get(holder["id"], 0) + _int(
                member_weights[index]
            )
    status, reason = "pending", None
    if len(holders) <= 1:
        status = "applied"
    elif len(holders) > HAKONIWA_FUSION_PARTNERS_MAX + 1:
        status, reason = "invalid", "too_many_members"
    elif any(logic.swap_partner_id(state, holder) for holder in holders):
        status, reason = "invalid", "in_swap"
    if weights:
        # 同じ住民に入っている元の住民の割合は足し合わせ、合計 100 にそろえ直す
        shares = _split_percent([float(weights.get(holder, 0)) for holder in holders])
        weights = dict(zip(holders, shares, strict=True))
    return {
        "resident_ids": holders,
        "weights": weights,
        "status": status,
        "reason": reason,
    }


def memo_fusion_missing(state: dict[str, Any], resident: dict[str, Any]) -> bool:
    """世界のメモで起こした融合の記述が、いまのメモから無くなっているか。

    メモを読み取り直していない間は分からないので False(自動では元に戻さない)。
    """
    fusion = resident.get("fusion")
    if not isinstance(fusion, dict) or fusion.get("origin") != "memo":
        return False
    if not memo_fusion_planned(state):
        return False
    for group in memo_fusion_groups(state):
        resolved = resolve_memo_group(state, group)
        if resolved["status"] == "applied" and resolved["resident_ids"] == [
            resident["id"]
        ]:
            return False
    return True
