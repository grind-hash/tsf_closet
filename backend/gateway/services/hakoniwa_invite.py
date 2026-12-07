"""箱庭: 好感度が高い住民からの誘い(デート・エッチ)の条件と、誘いの状態(純粋関数)。

誘いは会話の返事の履歴の項目に invite として付ける:
    {id, kind: date | intimate, line, location, genders, status: open | accepted | declined,
     event_id?}
住民には、その日に誘ったかを last_invite_day として残す(1人につき1日1回まで)。
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from ..consts.hakoniwa_play import (
    HAKONIWA_INVITE_KINDS,
    HAKONIWA_PLAYER_GENDERS,
    PLAYER_AFFINITY_CLOSE_MIN,
)
from . import hakoniwa_logic as logic
from . import hakoniwa_play as play
from . import hakoniwa_story as story
from .adult_content_guard import find_minor_markers
from .hakoniwa_errors import HakoniwaError
from .hakoniwa_scene import look_tags


def minor_markers(state: dict[str, Any], resident: dict[str, Any]) -> list[str]:
    """成人向けの誘いを止める、未成年を思わせる目印(姿・年齢・設定)。

    融合した住民は、控えている住民(重ねた融合の内側も)の目印も数える
    (だれか1人でも該当すれば止める)。
    """
    markers = [
        *find_minor_markers(
            str(resident.get("age") or ""),
            str(resident.get("appearance_text") or ""),
            look_tags(state, resident),
        ),
        *find_minor_markers(
            str(resident.get("personality") or ""), character_setting=True
        ),
    ]
    for source in logic.stashed_sources(resident):
        original = source.get("resident") or {}
        text = logic.resident_text(original, "ja")
        markers.extend(
            find_minor_markers(
                str(text.get("age") or ""),
                str(original.get("appearance_text") or ""),
                str((source.get("look") or {}).get("tags") or ""),
            )
        )
        markers.extend(
            find_minor_markers(
                str(text.get("personality") or ""), character_setting=True
            )
        )
    return markers


def invite_options(
    state: dict[str, Any], resident: dict[str, Any], *, nsfw: bool, today: bool = True
) -> dict[str, list[str]] | None:
    """いま誘いを出せるなら {kinds, genders}、出せなければ None。

    住民がプレイヤーを知っていて(見えない存在の公認前は出さない)、好感度が「親密」以上のとき。
    today が真なら、その日にもう誘った住民には出さない(受けるときの再確認では見ない)。
    エッチは NSFW モードで、未成年を思わせる目印が無いときだけ。男性として受けられるのは、
    住民のいまの体が女性のときだけ(男性どうしの組み合わせを作らない)。
    """
    if not story.player_known(state):
        return None
    if play.player_affinity(resident) < PLAYER_AFFINITY_CLOSE_MIN:
        return None
    if today and resident.get("last_invite_day") == int(state.get("day") or 1):
        return None
    kinds = ["date"]
    if nsfw and not minor_markers(state, resident):
        kinds.append("intimate")
    genders = ["female"]
    if logic.body_gender(state, resident) == "female":
        genders.append("male")
    return {"kinds": kinds, "genders": genders}


def mark_invited(state: dict[str, Any], resident_id: str) -> dict[str, Any]:
    """その日に誘ったことを住民に残す。"""
    new_state = deepcopy(state)
    logic.find_resident(new_state, resident_id)["last_invite_day"] = int(
        new_state.get("day") or 1
    )
    return new_state


def open_invite(
    state: dict[str, Any], resident_id: str, invite_id: str
) -> dict[str, Any]:
    """まだ答えていない誘い。見つからない・答え済みならエラー。"""
    for entry in play.chat_history(state, resident_id):
        invite = entry.get("invite")
        if isinstance(invite, dict) and invite.get("id") == invite_id:
            if invite.get("status") != "open":
                raise HakoniwaError("invite_closed", "この誘いにはもう答えています")
            return dict(invite)
    raise HakoniwaError("invite_not_found", "誘いが見つかりません")


def validate_accept(
    state: dict[str, Any],
    resident: dict[str, Any],
    invite: dict[str, Any],
    player_gender: Any,
    *,
    nsfw: bool,
) -> str:
    """誘いを受けられるかを確かめ、プレイヤーの性別を返す。

    誘ったあとに設定や姿が変わることがあるので、受けるときにも条件を見直す。
    """
    if player_gender not in HAKONIWA_PLAYER_GENDERS:
        raise HakoniwaError("invalid_gender", "性別の指定が正しくありません")
    options = invite_options(state, resident, nsfw=nsfw, today=False)
    kind = invite.get("kind")
    if (
        options is None
        or kind not in HAKONIWA_INVITE_KINDS
        or kind not in options["kinds"]
    ):
        raise HakoniwaError("invite_unavailable", "いまはこの誘いを受けられません")
    if player_gender not in options["genders"]:
        raise HakoniwaError("invite_unavailable", "この性別では誘いを受けられません")
    return str(player_gender)


def close_invite(
    state: dict[str, Any],
    resident_id: str,
    invite_id: str,
    status: str,
    *,
    event_id: str | None = None,
) -> dict[str, Any]:
    """誘いに答えた(受けた・断った)ことを会話の履歴に残す。"""
    histories = dict(state.get("chat_histories") or {})
    items = []
    for entry in play.chat_history(state, resident_id):
        invite = entry.get("invite")
        if isinstance(invite, dict) and invite.get("id") == invite_id:
            closed = {**invite, "status": status}
            if event_id:
                closed["event_id"] = event_id
            entry = {**entry, "invite": closed}
        items.append(entry)
    histories[resident_id] = items
    return {**state, "chat_histories": histories}
