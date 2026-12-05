"""Salon management mode (サロン経営モード).

A salon run is a salon from opening to closing, played in seasons (4 or 12
weeks): each week customers book, the player serves them, and closing the week
pays the fixed costs. After a season's settlement the owner may go on to the next
season with the same cash and reputation. Serving a customer is an ordinary
game session with a request (the shared request foundation, with a 3-turn
limit and 2 counselling questions); this module adds only the visit (booking,
checkout, review) and the management (cash, reputation, weekly settlement).
"""

from __future__ import annotations

import json
import logging
import random
import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import select

from ..consts.salon import (
    SALON_BASE_PRICE,
    SALON_CLUE_LEVELS,
    SALON_CUSTOMER_GENDERS,
    SALON_DEFAULT_CUSTOMER_GENDER,
    SALON_DEFAULT_DESIRED_BODY,
    SALON_DEFAULT_DIFFICULTY,
    SALON_DEFAULT_SEASON_LENGTH,
    SALON_DESIRED_BODIES,
    SALON_DIFFICULTY_INITIAL_CASH,
    SALON_EXTRA_TURN_PRICE,
    SALON_EXTRA_TURNS_MAX,
    SALON_HINT_EMPHASIS_DIFFICULTIES,
    SALON_NAME_MAX,
    SALON_QUESTION_LIMIT,
    SALON_REVIEW_MAX,
    SALON_SEASON_LENGTHS,
    SALON_TURN_LIMIT,
    SALON_WEEKLY_FIXED_COST,
    SALON_WEEKLY_SALARY,
)
from ..databases.base import async_session_factory
from ..databases.models import SalonRun, SalonVisit
from ..models import PENDING_TEXT_REQUEST
from .achievement_service import achievement_service
from .achievements import (
    ACHIEVEMENTS,
    check_achievement,
    get_global_stats,
    get_user_achievements,
)
from .characters import character_manager
from .clothing_layers import split_worn_under_layers
from .cost_tracker import begin_cost_tracking
from .custom_sessions import imported_preset_id, normalize_gender
from .game_service import GameServiceError, game_service
from .preset_sessions import list_salon_preset_customers
from .salon_prompts import (
    build_salon_review_prompt,
    fallback_salon_review,
    returning_visit_summary,
)
from .salon_rules import (
    Customer,
    bookings_count,
    clamp_reputation,
    declined_reputation_delta,
    filter_customers,
    keeps_look,
    normalize_season_length,
    pick_customers,
    season_initial_cash,
    season_initial_reputation,
    season_result,
    season_weeks,
    visit_bill,
    visit_reputation_delta,
    week_summary,
)
from .session import DEFAULT_USER_ID, session_store
from .session_branch_service import (
    BRANCH_INSTRUCTION_TYPE,
    SessionBranchError,
    branch_session_from_history,
)
from .session_request_service import (
    SessionRequestError,
    experience_bonus,
    generate_customer_text,
    session_profile,
    session_request_service,
    with_experience,
)

logger = logging.getLogger(__name__)


class SalonError(Exception):
    """サロンの操作を受け付けられないときの例外。

    next_stage は、依頼づくりに失敗したときに次の操作で試す段階(REQUEST_STAGES)。
    """

    def __init__(
        self, code: str, message: str, *, next_stage: str | None = None
    ) -> None:
        super().__init__(message)
        self.code = code
        self.next_stage = next_stage


async def _customer_pool(db: Any) -> list[Customer]:
    """予約に入りうるお客様: 同梱のテンプレートキャラと、来店する設定で立ち絵のある
    キャラクター(キャラクター画面で作ったキャラ)。

    v0.11.0 以前は保存済みのカスタムキャラ(customer_source="custom")も入っていた。
    その予約は接客開始時に取り込み先のキャラクターへ読み替える。
    """
    pool = [
        Customer(
            "template",
            character.id,
            character.name,
            normalize_gender(character.gender),
        )
        for character in character_manager.get_all()
    ]
    pool.extend(
        Customer("preset", item["id"], item["name"], item.get("gender") or "other")
        for item in await list_salon_preset_customers(db)
    )
    return pool


def _customer_gender(state: dict[str, Any]) -> str:
    value = state.get("customer_gender")
    return value if value in SALON_CUSTOMER_GENDERS else SALON_DEFAULT_CUSTOMER_GENDER


def _desired_body(state: dict[str, Any]) -> str:
    value = state.get("desired_body")
    return value if value in SALON_DESIRED_BODIES else SALON_DEFAULT_DESIRED_BODY


def _validate_customer_type(
    customer_gender: str | None, desired_body: str | None
) -> None:
    if customer_gender is not None and customer_gender not in SALON_CUSTOMER_GENDERS:
        raise SalonError("invalid_customer_gender", "お客様の性別が正しくありません")
    if desired_body is not None and desired_body not in SALON_DESIRED_BODIES:
        raise SalonError("invalid_desired_body", "お客様の願う体が正しくありません")


def _load_state(run: SalonRun) -> dict[str, Any]:
    try:
        state = json.loads(run.state_json or "{}")
    except (TypeError, ValueError):
        state = {}
    return state if isinstance(state, dict) else {}


def _initial_cash(state: dict[str, Any]) -> int:
    """開店時の開業資金。1 期目の決算の成功の線になる。"""
    default = SALON_DIFFICULTY_INITIAL_CASH[SALON_DEFAULT_DIFFICULTY]
    return int(state.get("initial_cash", default))


def _season_length(state: dict[str, Any]) -> str:
    """期の長さ(short / standard)。以前のサロンは標準(12 週)。"""
    return normalize_season_length(state.get("season_length"))


def _season(state: dict[str, Any]) -> int:
    """今の期(1 から)。"""
    return max(1, int(state.get("season") or 1))


def _season_start_week(state: dict[str, Any]) -> int:
    return max(1, int(state.get("season_start_week") or 1))


def _season_start_cash(state: dict[str, Any]) -> int:
    """期首の現金。その期の決算の成功の線になる(1 期目は開業資金)。"""
    return int(state.get("season_start_cash", _initial_cash(state)))


def _seasons(state: dict[str, Any]) -> list[dict[str, Any]]:
    """決算を終えた期の結果。以前のサロンは result だけを持つので、それを 1 期目とみなす。"""
    seasons = state.get("seasons")
    if isinstance(seasons, list):
        return [item for item in seasons if isinstance(item, dict)]
    result = state.get("result")
    if isinstance(result, dict):
        return [{"season": 1, **result}]
    return []


def _booked_customer_keys(visits: Sequence[SalonVisit]) -> set[tuple[str, str]]:
    """抽選から外すお客様。旧カスタムキャラのお客様は取り込み先のキャラクターも外す。"""
    keys = {(item.customer_source, item.customer_id) for item in visits}
    for item in visits:
        if item.customer_source == "custom":
            preset_id = imported_preset_id(item.customer_id)
            if preset_id:
                keys.add(("preset", preset_id))
    return keys


def _regular_visits(visit: SalonVisit, visits: list[SalonVisit]) -> int:
    """前回の姿のまま続けて来店した回数(初来店や、姿を持ち越していない来店は 0)。

    1 週前に同じお客様が姿を持ち帰っていれば 1 回、その来店も持ち越しなら更に遡る。
    """
    if not visit.start_history_id:
        return 0
    key = (visit.customer_source, visit.customer_id)
    count = 0
    week = visit.week - 1
    while week >= 1:
        previous = next(
            (
                item
                for item in visits
                if item.week == week
                and (item.customer_source, item.customer_id) == key
                and item.status == "done"
                and item.kept_history_id
            ),
            None,
        )
        if previous is None:
            break
        count += 1
        if not previous.start_history_id:
            break
        week -= 1
    return count


def _serialize_visit(visit: SalonVisit, visits: list[SalonVisit]) -> dict[str, Any]:
    """来店1件。常連は同じお客様の何回目の来店かと、前回の口コミを添える。"""
    same_customer = [
        item
        for item in visits
        if item.customer_source == visit.customer_source
        and item.customer_id == visit.customer_id
        and (item.week, item.slot) < (visit.week, visit.slot)
    ]
    previous_reviews = [
        item.review for item in same_customer if item.status == "done" and item.review
    ]
    return {
        "id": visit.id,
        "week": visit.week,
        "slot": visit.slot,
        "customer": {
            "source": visit.customer_source,
            "id": visit.customer_id,
            "name": visit.customer_name,
        },
        "session_id": visit.session_id,
        "status": visit.status,
        "satisfaction": visit.satisfaction,
        "fulfilled": bool(visit.fulfilled),
        "payment": int(visit.payment or 0),
        "reputation_delta": int(visit.reputation_delta or 0),
        "review": visit.review,
        "visit_number": len(same_customer) + 1,
        "previous_review": previous_reviews[-1] if previous_reviews else None,
        "kept_look": visit.kept_history_id is not None,
        "returning_look": visit.start_history_id is not None,
        "experience_bonus": int(visit.experience_bonus or 0),
        "extra_cost": int(visit.extra_cost or 0),
        "tip": int(visit.tip or 0),
        "regular_fee": int(visit.regular_fee or 0),
    }


def _serialize_run(run: SalonRun, visits: list[SalonVisit]) -> dict[str, Any]:
    state = _load_state(run)
    ordered = sorted(visits, key=lambda item: (item.week, item.slot))
    return {
        "id": run.id,
        "name": run.name,
        "status": run.status,
        "week": run.week,
        "total_weeks": run.total_weeks,
        "cash": run.cash,
        "reputation": run.reputation,
        "difficulty": state.get("difficulty", SALON_DEFAULT_DIFFICULTY),
        "initial_cash": _initial_cash(state),
        "season_length": _season_length(state),
        "season_weeks": season_weeks(_season_length(state)),
        "season": _season(state),
        "season_start_week": _season_start_week(state),
        "season_start_cash": _season_start_cash(state),
        "seasons": _seasons(state),
        "sensitive": bool(state.get("sensitive", False)),
        "customer_gender": _customer_gender(state),
        "desired_body": _desired_body(state),
        "weekly_fixed_cost": SALON_WEEKLY_FIXED_COST,
        "weekly_salary": SALON_WEEKLY_SALARY,
        "base_price": SALON_BASE_PRICE,
        "turn_limit": SALON_TURN_LIMIT,
        "question_limit": SALON_QUESTION_LIMIT,
        "extra_turn_price": SALON_EXTRA_TURN_PRICE,
        "extra_turns_max": SALON_EXTRA_TURNS_MAX,
        "visits": [_serialize_visit(item, ordered) for item in ordered],
        "weeks": list(state.get("weeks", [])),
        "result": state.get("result"),
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "updated_at": run.updated_at.isoformat() if run.updated_at else None,
    }


def _unlock_salon_achievements() -> list[dict[str, Any]]:
    """決算で条件を満たしたサロン経営の実績を保存し、通知用に返す。

    判定に失敗しても週の締めは止めない(次の決算で改めて判定される)。
    """
    try:
        already = {
            status.achievement_id
            for status in get_user_achievements()
            if status.unlocked
        }
        stats = get_global_stats()
        unlocked = []
        for achievement in ACHIEVEMENTS.values():
            if achievement.category != "salon" or achievement.id in already:
                continue
            if not check_achievement(achievement, stats):
                continue
            achievement_service.save_user_achievement(achievement.id)
            unlocked.append(
                {
                    "achievement_id": achievement.id,
                    "name": achievement.name,
                    "description": achievement.description,
                    "icon": achievement.icon,
                    "category": achievement.category,
                }
            )
        return unlocked
    except Exception as error:
        logger.warning(
            "Salon achievement check failed: %s: %s", type(error).__name__, error
        )
        return []


class SalonService:
    async def _load(self, db: Any, run_id: str) -> tuple[SalonRun, list[SalonVisit]]:
        run = await db.get(SalonRun, run_id)
        if run is None or run.user_id != DEFAULT_USER_ID:
            raise SalonError("salon_not_found", "サロンが見つかりません")
        visits = list(
            (
                await db.execute(
                    select(SalonVisit).where(SalonVisit.salon_id == run_id)
                )
            ).scalars()
        )
        return run, visits

    @staticmethod
    def _find_visit(visits: list[SalonVisit], visit_id: str) -> SalonVisit:
        visit = next((item for item in visits if item.id == visit_id), None)
        if visit is None:
            raise SalonError("visit_not_found", "予約が見つかりません")
        return visit

    @staticmethod
    def _require_active(run: SalonRun) -> None:
        if run.status != "active":
            raise SalonError("salon_closed", "このサロンの期は終わっています")

    @staticmethod
    async def _book_week(
        db: Any, run: SalonRun, kept: Sequence[SalonVisit] = ()
    ) -> None:
        """run.week の予約を評判に応じて入れる。

        kept は前の週に施術した姿のまま帰ったお客様の来店で、必ず予約に入れ、
        残りの枠を抽選で埋める。抽選は来客の種類(お客様の性別)で絞った中から選ぶ。
        """
        fresh = pick_customers(
            filter_customers(
                await _customer_pool(db), _customer_gender(_load_state(run))
            ),
            seed=run.seed,
            week=run.week,
            count=bookings_count(run.reputation) - len(kept),
            exclude=_booked_customer_keys(kept),
        )
        bookings = [
            (
                Customer(item.customer_source, item.customer_id, item.customer_name),
                item.kept_history_id,
            )
            for item in kept
        ] + [(customer, None) for customer in fresh]
        for slot, (customer, start_history_id) in enumerate(bookings):
            db.add(
                SalonVisit(
                    id=str(uuid.uuid4()),
                    salon_id=run.id,
                    week=run.week,
                    slot=slot,
                    customer_source=customer.source,
                    customer_id=customer.id,
                    customer_name=customer.name,
                    status="booked",
                    start_history_id=start_history_id,
                )
            )

    async def list_runs(self) -> list[dict[str, Any]]:
        async with async_session_factory() as db:
            runs = list(
                (
                    await db.execute(
                        select(SalonRun)
                        .where(SalonRun.user_id == DEFAULT_USER_ID)
                        .order_by(SalonRun.updated_at.desc())
                    )
                ).scalars()
            )
            result = []
            for run in runs:
                _, visits = await self._load(db, run.id)
                result.append(_serialize_run(run, visits))
            return result

    async def get_run(self, run_id: str) -> dict[str, Any]:
        async with async_session_factory() as db:
            run, visits = await self._load(db, run_id)
            return _serialize_run(run, visits)

    async def create_run(
        self,
        name: str,
        difficulty: str = SALON_DEFAULT_DIFFICULTY,
        *,
        sensitive: bool = False,
        season_length: str = SALON_DEFAULT_SEASON_LENGTH,
        customer_gender: str = SALON_DEFAULT_CUSTOMER_GENDER,
        desired_body: str = SALON_DEFAULT_DESIRED_BODY,
    ) -> dict[str, Any]:
        """開店する。開業資金は期の長さと経営の難易度で決まる。1週目の予約も入れる。

        sensitive は過激施術の初期値(開店画面が直近のサロンの設定を引き継いで渡す)。
        season_length は 1 期の長さ(short=4 週 / standard=12 週)。
        customer_gender / desired_body は来客の種類(お客様の性別と願う体)。
        """
        _validate_customer_type(customer_gender, desired_body)
        clean_name = " ".join(str(name or "").split())[:SALON_NAME_MAX]
        if not clean_name:
            raise SalonError("empty_name", "サロンの名前を入力してください")
        if difficulty not in SALON_DIFFICULTY_INITIAL_CASH:
            raise SalonError("invalid_difficulty", "経営の難易度が正しくありません")
        if season_length not in SALON_SEASON_LENGTHS:
            raise SalonError("invalid_season_length", "営業期間が正しくありません")
        initial_cash = season_initial_cash(season_length, difficulty)
        weeks = season_weeks(season_length)
        now = datetime.now()
        run = SalonRun(
            id=str(uuid.uuid4()),
            user_id=DEFAULT_USER_ID,
            name=clean_name,
            status="active",
            week=1,
            total_weeks=weeks,
            cash=initial_cash,
            reputation=season_initial_reputation(season_length),
            seed=random.randint(1, 2**31 - 1),
            state_json=json.dumps(
                {
                    "difficulty": difficulty,
                    "initial_cash": initial_cash,
                    "sensitive": bool(sensitive),
                    "customer_gender": customer_gender,
                    "desired_body": desired_body,
                    "season_length": season_length,
                    "season": 1,
                    "season_start_week": 1,
                    "season_start_cash": initial_cash,
                    "seasons": [],
                    "weeks": [],
                }
            ),
            created_at=now,
            updated_at=now,
        )
        async with async_session_factory() as db:
            db.add(run)
            await db.flush()
            await self._book_week(db, run)
            await db.commit()
        return await self.get_run(run.id)

    async def update_settings(
        self,
        run_id: str,
        *,
        sensitive: bool | None = None,
        customer_gender: str | None = None,
        desired_body: str | None = None,
    ) -> dict[str, Any]:
        """オーナー室の設定を変える(None の項目は変えない)。

        過激施術と願う体は依頼を作る接客の開始時に読むので、次の接客から効く。
        お客様の性別は予約を入れるときに読むので、次の週の予約から効く。
        """
        _validate_customer_type(customer_gender, desired_body)
        async with async_session_factory() as db:
            run, visits = await self._load(db, run_id)
            self._require_active(run)
            state = _load_state(run)
            if sensitive is not None:
                state["sensitive"] = bool(sensitive)
            if customer_gender is not None:
                state["customer_gender"] = customer_gender
            if desired_body is not None:
                state["desired_body"] = desired_body
            run.state_json = json.dumps(state)
            run.updated_at = datetime.now()
            await db.commit()
            return _serialize_run(run, visits)

    async def customer_counts(self) -> dict[str, int]:
        """来客の種類で選べるお客様の人数(性別ごと)。0 人の性別を選ぶと予約が入らない。"""
        async with async_session_factory() as db:
            pool = await _customer_pool(db)
        return {
            gender: len(filter_customers(pool, gender))
            for gender in SALON_CUSTOMER_GENDERS
        }

    async def delete_run(self, run_id: str) -> None:
        async with async_session_factory() as db:
            run, _ = await self._load(db, run_id)
            await db.delete(run)
            await db.commit()

    async def start_visit(
        self, run_id: str, visit_id: str, *, language: str
    ) -> dict[str, Any]:
        """接客を始める。お客様のセッションを作り、来店に紐づける。

        依頼はここでは作らない(request_visit)。文章の生成を呼ばないので、画面を開いた
        だけで始めてよい。接客中の来店なら、作り直さずにそのセッションを返す
        (画面から離れて戻ったとき)。依頼をまだ聞いていなければ request は None。
        """
        async with async_session_factory() as db:
            run, visits = await self._load(db, run_id)
            self._require_active(run)
            visit = self._find_visit(visits, visit_id)
            if visit.week != run.week:
                raise SalonError("not_this_week", "今週の予約ではありません")
            if visit.status == "serving" and visit.session_id:
                # 通常画面で別のセッションを始めていても、接客中のお客様に戻す
                await session_store.activate_session(visit.session_id)
                request = await session_request_service.get_request_view(
                    visit.session_id
                )
                return {
                    "session_id": visit.session_id,
                    "request": request,
                    "run": _serialize_run(run, visits),
                    "cost_usd": None,
                }
            if visit.status != "booked":
                raise SalonError("visit_closed", "この予約は接客を終えています")
            if any(item.status == "serving" for item in visits if item.id != visit.id):
                raise SalonError(
                    "serving_other", "先に、接客中のお客様の会計を済ませてください"
                )
            customer = visit.customer_source, visit.customer_id
            sensitive_setting = bool(_load_state(run).get("sensitive", False))
            start_history_id = visit.start_history_id

        # 過激施術は NSFW モード(成人向けの元スイッチ)が ON のときだけ効く
        user_settings = await session_store.get_user_settings()
        adult = sensitive_setting and bool(user_settings.get("nsfw_mode"))
        try:
            session = None
            if start_history_id:
                session = await self._branch_kept_look(start_history_id, language)
            if session is not None:
                pass
            elif customer[0] == "template":
                session, _, _ = await game_service.start_session(
                    character_id=customer[1],
                    difficulty="normal",
                    nsfw_mode=adult,
                    self_mode=False,
                )
            else:
                # 旧カスタムキャラ(customer_source="custom")は取り込み先のキャラクターで迎える
                preset_id = (
                    customer[1]
                    if customer[0] == "preset"
                    else imported_preset_id(customer[1])
                )
                if preset_id is None:
                    raise SalonError(
                        "customer_unavailable",
                        "このお客様のキャラクターが見つからないため、接客を始められません",
                    )
                session, _, _ = await game_service.start_preset_session(
                    preset_id=preset_id,
                    difficulty="normal",
                    nsfw_mode=adult,
                    self_mode=False,
                )
        except GameServiceError as error:
            raise SalonError("start_failed", str(error)) from error

        async with async_session_factory() as db:
            run, visits = await self._load(db, run_id)
            visit = self._find_visit(visits, visit_id)
            if visit.status != "booked":
                # 二重送信などで、先に別の呼び出しが接客を始めていた
                raise SalonError("visit_closed", "この予約は接客を始めています")
            visit.session_id = session.id
            visit.status = "serving"
            visit.updated_at = datetime.now()
            run.updated_at = datetime.now()
            await db.commit()
            return {
                "session_id": session.id,
                "request": None,
                "run": _serialize_run(run, visits),
                "cost_usd": None,
            }

    async def request_visit(
        self,
        run_id: str,
        visit_id: str,
        *,
        language: str,
        stage: str | None = None,
    ) -> dict[str, Any]:
        """接客中のお客様の依頼を聞く(施術3手・質問2回の依頼を作る)。

        依頼の生成は 1 回の操作として呼ぶ。すでに依頼があれば作り直さずに返す。
        生成に失敗すると SalonError(request_failed)を送出し、次に試す段階があれば
        next_stage に入れる(呼び出し側は次の操作で stage に渡す)。失敗しても来店は
        接客中のまま残り、同じセッションで聞き直せる。
        """
        async with async_session_factory() as db:
            run, visits = await self._load(db, run_id)
            self._require_active(run)
            visit = self._find_visit(visits, visit_id)
            if visit.status != "serving" or not visit.session_id:
                raise SalonError("not_serving", "接客中のお客様ではありません")
            session_id = visit.session_id
            state = _load_state(run)
            difficulty = state.get("difficulty", SALON_DEFAULT_DIFFICULTY)
            sensitive_setting = bool(state.get("sensitive", False))
            desired_body = _desired_body(state)
            start_history_id = visit.start_history_id
            previous = next(
                (
                    item
                    for item in visits
                    if start_history_id and item.kept_history_id == start_history_id
                ),
                None,
            )
            previous_visit_info = (
                (previous.session_id, previous.review) if previous else (None, None)
            )
            serialized = _serialize_run(run, visits)

        existing = await session_request_service.get_request_view(session_id)
        if existing is not None:
            return {"request": existing, "run": serialized, "cost_usd": None}

        # 過激施術は NSFW モード(成人向けの元スイッチ)が ON のときだけ効く
        user_settings = await session_store.get_user_settings()
        adult = sensitive_setting and bool(user_settings.get("nsfw_mode"))
        # 前回の姿のまま来たお客様には、前回の願いと口コミを渡す。前回の姿から
        # 始められなかった来店(元の姿のセッション)は、初めての依頼として聞く
        previous_visit = (
            await self._previous_visit_context(*previous_visit_info)
            if start_history_id and await self._started_from_kept_look(session_id)
            else None
        )
        try:
            request, cost_usd = await session_request_service.create_request(
                session_id,
                language=language,
                turn_limit=SALON_TURN_LIMIT,
                question_limit=SALON_QUESTION_LIMIT,
                emphasize_hints=difficulty in SALON_HINT_EMPHASIS_DIFFICULTIES,
                clue_level=SALON_CLUE_LEVELS.get(difficulty),
                previous_visit=previous_visit,
                sensitive=adult,
                target_body=None if desired_body == "any" else desired_body,
                stage=stage,
            )
        except SessionRequestError as error:
            raise SalonError(
                "request_failed", str(error), next_stage=error.next_stage
            ) from error
        return {"request": request, "run": serialized, "cost_usd": cost_usd or None}

    @staticmethod
    async def _branch_kept_look(history_id: str, language: str) -> Any | None:
        """前回持ち帰った姿から、接客用のセッションを分岐して作る。

        前回のセッションや画像が消えていて分岐できなければ None(元の姿から始める)。
        """
        try:
            branched = await branch_session_from_history(
                history_id,
                inherit_stats=True,
                self_mode=False,
                language=language,
                summary=returning_visit_summary(language),
            )
        except SessionBranchError as error:
            logger.info("Salon kept look is unavailable: %s", error.code)
            return None
        return await session_store.get_session_by_id(branched.session_id)

    @staticmethod
    async def _started_from_kept_look(session_id: str) -> bool:
        """接客のセッションが、前回持ち帰った姿から分岐して作られたか。"""
        history = await session_store.get_history(session_id)
        return bool(history) and history[0].instruction_type == BRANCH_INSTRUCTION_TYPE

    @staticmethod
    async def _previous_visit_context(
        session_id: str | None, review: str | None
    ) -> dict[str, Any]:
        """前回の来店の願いと口コミ。依頼の生成で、追加の要望の手掛かりにする。"""
        request = (
            await session_store.get_session_request(session_id) if session_id else None
        )
        return {"wish": (request or {}).get("wish") or "", "review": review or ""}

    async def checkout_visit(
        self,
        run_id: str,
        visit_id: str,
        *,
        language: str,
        allow_unshown: bool = False,
    ) -> dict[str, Any]:
        """会計する。土台の満足度から支払と評判を決め、口コミを書いてもらう。

        施術した姿をまだお客様に見せていない(採点と反応を待っている)間は、会計を
        受け付けない。allow_unshown は週の締めの片付け用で、いまの満足度のまま会計する。
        """
        async with async_session_factory() as db:
            run, visits = await self._load(db, run_id)
            self._require_active(run)
            visit = self._find_visit(visits, visit_id)
            if visit.status != "serving" or not visit.session_id:
                raise SalonError("not_serving", "接客中のお客様ではありません")
            session_id = visit.session_id
            week, total_weeks = run.week, run.total_weeks

        request = await session_request_service.get_request_view(session_id)
        if request is None:
            raise SalonError("request_missing", "依頼が見つかりません")
        if int(request.get("turns_used") or 0) == 0:
            raise SalonError("not_served", "まだ施術をしていません")
        # お披露目の体験の場面は施術ではない(依頼の評価が付かない最後の手番)
        styled = await session_store.get_latest_evaluated_history(session_id)
        latest = await session_store.get_latest_history(session_id)
        if (
            not allow_unshown
            and latest is not None
            and latest.text_pending_kind == PENDING_TEXT_REQUEST
        ):
            raise SalonError("not_shown", "先に、施術した姿をお客様に見せてください")
        sensitive = bool(request.get("sensitive"))
        experienced = (
            sensitive
            and latest is not None
            and styled is not None
            and latest.id != styled.id
        )
        experience_feeling = (latest.feeling_text or "") if experienced else ""
        # 体験してみたら思ったより良かった、を満足度に入れる。施術の満足度は土台が決め、
        # 体験の加点で依頼達成の線を越えたら、達成として扱う
        bonus = experience_bonus(experienced)
        satisfaction = with_experience(
            int(request.get("satisfaction") or 0), experienced
        )
        fulfilled = request.get("status") == "fulfilled"
        if not fulfilled and satisfaction >= int(request.get("threshold") or 0) > 0:
            fulfilled = True
            if styled is not None:
                await session_store.mark_session_request_fulfilled(
                    session_id, styled.id
                )
        delta = visit_reputation_delta(satisfaction, fulfilled)
        # 願いを叶えたお客様は、最後の施術の姿のまま帰り、翌週もその姿で来る。
        # 体験の場面は持ち帰る姿にしない
        kept_history_id = (
            styled.id
            if styled is not None and keeps_look(fulfilled, week, total_weeks)
            else None
        )

        tracker = begin_cost_tracking()
        review = await self._write_review(
            session_id,
            wish=str(request.get("wish") or ""),
            satisfaction=satisfaction,
            fulfilled=fulfilled,
            language=language,
            keeps_look=kept_history_id is not None,
            final_history=styled or latest,
            sensitive=sensitive,
            experience_feeling=experience_feeling,
        )

        async with async_session_factory() as db:
            run, visits = await self._load(db, run_id)
            visit = self._find_visit(visits, visit_id)
            if visit.status != "serving":
                raise SalonError("not_serving", "接客中のお客様ではありません")
            # チップは会計前の評判で決める(この来店で上がる分は含めない)
            bill = visit_bill(
                satisfaction,
                fulfilled,
                reputation=run.reputation,
                regular_visits=_regular_visits(visit, visits),
            )
            visit.status = "done"
            visit.satisfaction = satisfaction
            visit.fulfilled = fulfilled
            visit.payment = bill.total
            visit.tip = bill.tip
            visit.regular_fee = bill.regular_fee
            visit.reputation_delta = delta
            visit.review = review
            visit.kept_history_id = kept_history_id
            visit.experience_bonus = bonus
            visit.updated_at = datetime.now()
            run.cash += bill.total
            run.reputation = clamp_reputation(run.reputation + delta)
            run.updated_at = datetime.now()
            await db.commit()
            result = {
                "run": _serialize_run(run, visits),
                "visit": _serialize_visit(visit, visits),
                "cost_usd": tracker.total_usd or None,
            }
        # 接客を終えたお客様を、通常のプレイ画面で開いたままにしない
        active = await session_store.get_active_session()
        if active is not None and active.id == session_id:
            await session_store.reset_session()
        return result

    async def _write_review(
        self,
        session_id: str,
        *,
        wish: str,
        satisfaction: int,
        fulfilled: bool,
        language: str,
        keeps_look: bool = False,
        final_history: Any | None = None,
        sensitive: bool = False,
        experience_feeling: str = "",
    ) -> str:
        """お客様本人の口調で口コミを書かせる。失敗したら定型文にする。

        final_history は仕上がった姿の履歴(最後の施術の手番)。
        """
        try:
            profile = await session_profile(session_id) or {}
            final_look = split_worn_under_layers(
                (final_history.after_description or "") if final_history else ""
            )[0]
            user_settings = await session_store.get_user_settings()
            system_prompt, user_prompt = build_salon_review_prompt(
                profile=profile,
                wish=wish,
                satisfaction=satisfaction,
                fulfilled=fulfilled,
                final_look=final_look,
                language=language,
                keeps_look=keeps_look,
                sensitive=sensitive,
                experience_feeling=experience_feeling,
            )
            raw = await generate_customer_text(
                system_prompt,
                user_prompt,
                novelai_model=user_settings.get("novelai_text_model"),
            )
            review = " ".join(raw.strip().strip('「」"').split())[:SALON_REVIEW_MAX]
            if review:
                return review
        except Exception as error:
            logger.warning(
                "Salon review generation failed: %s: %s", type(error).__name__, error
            )
        return fallback_salon_review(satisfaction, fulfilled, language)

    async def buy_extra_turn(self, run_id: str, visit_id: str) -> dict[str, Any]:
        """資金を払って施術を1手足す。手数を使い切った接客中の来店だけ、来店1回につき上限まで。

        代金はその場で現金から引く(足りなければ買えない)。{run, request} を返す。
        """
        async with async_session_factory() as db:
            run, visits = await self._load(db, run_id)
            self._require_active(run)
            visit = self._find_visit(visits, visit_id)
            if visit.status != "serving" or not visit.session_id:
                raise SalonError("not_serving", "接客中のお客様ではありません")
            if (
                int(visit.extra_cost or 0)
                >= SALON_EXTRA_TURN_PRICE * SALON_EXTRA_TURNS_MAX
            ):
                raise SalonError("extra_turn_limit", "追加の施術はこれ以上できません")
            if run.cash < SALON_EXTRA_TURN_PRICE:
                raise SalonError("insufficient_cash", "追加の施術の代金が足りません")
            session_id = visit.session_id

        request = await session_request_service.get_request_view(session_id)
        if request is None:
            raise SalonError("request_missing", "依頼が見つかりません")
        if request.get("turns_remaining") != 0:
            raise SalonError("turns_left", "施術の手数を使い切ってから追加してください")

        async with async_session_factory() as db:
            run, visits = await self._load(db, run_id)
            visit = self._find_visit(visits, visit_id)
            if (
                visit.status != "serving"
                or int(visit.extra_cost or 0)
                >= SALON_EXTRA_TURN_PRICE * SALON_EXTRA_TURNS_MAX
                or run.cash < SALON_EXTRA_TURN_PRICE
            ):
                raise SalonError("extra_turn_limit", "追加の施術はこれ以上できません")
            visit.extra_cost = int(visit.extra_cost or 0) + SALON_EXTRA_TURN_PRICE
            visit.updated_at = datetime.now()
            run.cash -= SALON_EXTRA_TURN_PRICE
            run.updated_at = datetime.now()
            await db.commit()
            serialized = _serialize_run(run, visits)
        await session_store.extend_session_request_turn_limit(session_id)
        return {
            "run": serialized,
            "request": await session_request_service.get_request_view(session_id),
        }

    async def decline_visit(self, run_id: str, visit_id: str) -> dict[str, Any]:
        """予約を断る。評判が少し下がる。

        接客を始めていても、まだ施術していなければ(カウンセリングだけなら)お帰りいただける。
        評判は予約を断るときと同じだけ下がる。
        """
        async with async_session_factory() as db:
            run, visits = await self._load(db, run_id)
            self._require_active(run)
            visit = self._find_visit(visits, visit_id)
            session_id = visit.session_id if visit.status == "serving" else None
            if visit.status == "serving":
                if not await self._is_unstyled(session_id):
                    raise SalonError(
                        "already_styled",
                        "施術を始めたお客様は、会計してお見送りしてください",
                    )
            elif visit.status != "booked":
                raise SalonError("visit_closed", "この予約は断れません")
            delta = declined_reputation_delta()
            visit.status = "declined"
            visit.reputation_delta = delta
            visit.updated_at = datetime.now()
            run.reputation = clamp_reputation(run.reputation + delta)
            run.updated_at = datetime.now()
            await db.commit()
            serialized = _serialize_run(run, visits)
        if session_id:
            # お帰りいただいたお客様を、通常のプレイ画面で開いたままにしない
            active = await session_store.get_active_session()
            if active is not None and active.id == session_id:
                await session_store.reset_session()
        return serialized

    @staticmethod
    async def _is_unstyled(session_id: str | None) -> bool:
        """接客中のお客様に、まだ施術していないか(依頼が無いときも施術前とみなす)。"""
        if not session_id:
            return True
        request = await session_request_service.get_request_view(session_id)
        return request is None or int(request.get("turns_used") or 0) == 0

    async def _settle_serving(self, run_id: str, *, language: str) -> None:
        """週を締める前に、接客中のお客様を片付ける。

        施術前ならお帰りいただき(断った扱い)、施術していれば今の満足度で会計する。
        """
        async with async_session_factory() as db:
            run, visits = await self._load(db, run_id)
            serving = [
                (item.id, item.session_id)
                for item in visits
                if item.week == run.week and item.status == "serving"
            ]
        for visit_id, session_id in serving:
            if await self._is_unstyled(session_id):
                await self.decline_visit(run_id, visit_id)
            else:
                await self.checkout_visit(
                    run_id, visit_id, language=language, allow_unshown=True
                )

    async def close_week(self, run_id: str, *, language: str = "ja") -> dict[str, Any]:
        """週を締め、{run, achievements} を返す。

        接客中のお客様は、施術前ならお帰りいただき、施術していれば今の満足度で会計する
        (口コミは language で書く)。接客していない予約は断ったものとして扱い、
        固定費と本業の収入を反映する。現金がマイナスなら倒産、期の最終週なら決算し、
        それ以外は翌週の予約を入れる。決算したときは、サロン経営の実績を判定する。
        """
        async with async_session_factory() as db:
            run, _ = await self._load(db, run_id)
            self._require_active(run)
        await self._settle_serving(run_id, language=language)
        async with async_session_factory() as db:
            run, visits = await self._load(db, run_id)
            self._require_active(run)
            this_week = [item for item in visits if item.week == run.week]
            if any(item.status == "serving" for item in this_week):
                raise SalonError(
                    "serving_open",
                    "接客中のお客様の会計を済ませてから週を締めてください",
                )
            now = datetime.now()
            for visit in this_week:
                if visit.status == "booked":
                    visit.status = "declined"
                    visit.reputation_delta = declined_reputation_delta()
                    visit.updated_at = now
                    run.reputation = clamp_reputation(
                        run.reputation + visit.reputation_delta
                    )
            summary = week_summary(
                week=run.week,
                cash_before_close=run.cash,
                reputation=run.reputation,
                payments=[
                    int(item.payment or 0)
                    for item in this_week
                    if item.status == "done"
                ],
                served=sum(1 for item in this_week if item.status == "done"),
                declined=sum(1 for item in this_week if item.status == "declined"),
                extra_costs=[int(item.extra_cost or 0) for item in this_week],
            )
            run.cash = summary["cash_end"]
            state = _load_state(run)
            state["weeks"] = [*state.get("weeks", []), summary]
            season = _season(state)
            start_cash = _season_start_cash(state)
            settled = _seasons(state)
            if run.cash < 0:
                run.status = "bankrupt"
                state["result"] = {
                    "outcome": "bankrupt",
                    "cash": run.cash,
                    "season": season,
                }
                state["seasons"] = [*settled, state["result"]]
            elif run.week >= run.total_weeks:
                # 期の決算。成功の線は期首の現金(1 期目は開業資金)
                run.status = "completed"
                state["result"] = {
                    "outcome": season_result(run.cash, start_cash),
                    "cash": run.cash,
                    "profit": run.cash - start_cash,
                    "season": season,
                    "start_cash": start_cash,
                }
                state["seasons"] = [*settled, state["result"]]
            else:
                run.week += 1
                kept = [
                    item
                    for item in this_week
                    if item.status == "done" and item.kept_history_id
                ]
                await self._book_week(db, run, kept)
            run.state_json = json.dumps(state, ensure_ascii=False)
            run.updated_at = now
            await db.commit()
            run, visits = await self._load(db, run_id)
            serialized = _serialize_run(run, visits)
        achievements = (
            _unlock_salon_achievements() if serialized["status"] == "completed" else []
        )
        return {"run": serialized, "achievements": achievements}

    async def next_season(self, run_id: str) -> dict[str, Any]:
        """決算を終えたサロンで、同じ長さの次の期を始める。現金と評判は持ち越す。

        倒産したサロンは続けられない。期をまたいで姿は持ち越さない(最終週は持ち帰らない)。
        """
        async with async_session_factory() as db:
            run, _ = await self._load(db, run_id)
            if run.status != "completed":
                raise SalonError(
                    "season_not_settled", "決算を終えたサロンだけが次の期へ進めます"
                )
            state = _load_state(run)
            state["seasons"] = _seasons(state)
            state["season"] = _season(state) + 1
            state["season_start_week"] = run.week + 1
            state["season_start_cash"] = run.cash
            state["result"] = None
            run.status = "active"
            run.week += 1
            run.total_weeks += season_weeks(_season_length(state))
            run.state_json = json.dumps(state, ensure_ascii=False)
            run.updated_at = datetime.now()
            await self._book_week(db, run)
            await db.commit()
        return await self.get_run(run_id)


salon_service = SalonService()
