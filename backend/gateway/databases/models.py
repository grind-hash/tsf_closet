"""SQLAlchemy ORM models.

All database models using SQLAlchemy 2.0 declarative style.
Maintains the same schema structure as the original raw SQL.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    nsfw_mode: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    difficulty: Mapped[str] = mapped_column(String, default="normal", nullable=False)
    bloom_calc_method: Mapped[str] = mapped_column(
        String, default="legacy", nullable=False, server_default="legacy"
    )
    gender_congruence_llm_enabled: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, server_default="0"
    )
    # legacy | gender_aware
    feeling_mode: Mapped[str] = mapped_column(
        String, default="legacy", nullable=False, server_default="legacy"
    )
    language: Mapped[str] = mapped_column(String, default="ja", nullable=False)
    novelai_text_model: Mapped[str] = mapped_column(
        String, default="glm-4-6", nullable=False, server_default="glm-4-6"
    )
    # NovelAI 画像生成モデル（NSFW ON 時 / OFF 時）
    novelai_image_model: Mapped[str] = mapped_column(
        String,
        default="nai-diffusion-4-5-full",
        nullable=False,
        server_default="nai-diffusion-4-5-full",
    )
    novelai_curated_image_model: Mapped[str] = mapped_column(
        String,
        default="nai-diffusion-4-5-curated",
        nullable=False,
        server_default="nai-diffusion-4-5-curated",
    )
    tts_enabled: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tts_use_gpu: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tts_engine_dir: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 音声合成エンジンの待ち受けポート。NULL のときは AIVIS_ENGINE_BASE_URL の
    # ポートを使う。既定の 10101 が他用途で使用済みの場合などに変更する。
    tts_engine_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tts_model_dir: Mapped[str | None] = mapped_column(Text, nullable=True)
    tts_speaker_id: Mapped[str | None] = mapped_column(String, nullable=True)
    tts_style_id: Mapped[str | None] = mapped_column(String, nullable=True)
    tts_output_format: Mapped[str] = mapped_column(
        String, default="wav", nullable=False, server_default="wav"
    )
    # プロンプト生成時に参照する履歴件数（5..40）
    history_lookback_count: Mapped[int] = mapped_column(
        Integer, default=15, nullable=False, server_default="15"
    )
    # NovelAI でも以前の動き(自動の生成・まとめての生成)を使うか。既定の 0 は
    # 1 回の操作で 1 枚(services/novelai_generation_guard を参照)
    novelai_auto_generation: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, server_default="0"
    )
    # 補助の文章生成(計画・判定・タグ変換・要約など)を NovelAI の代わりに送る先。
    # "openrouter" / "lmstudio" / "selfhost"。NULL は変えない
    # (services/aux_text_routing を参照)
    aux_text_provider: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # LM Studio のつなぎ先(services/lmstudio_config を参照)。mode は "local"(この PC。
    # NULL も同じ)か "remote"(LAN 内の別の PC)。base_url は remote のときの URL、
    # model は準備で決めたモデル、api_key は設定画面で入れたトークン(暗号化した形で
    # 保存する。services/secret_box を参照)
    lmstudio_mode: Mapped[str | None] = mapped_column(String(10), nullable=True)
    lmstudio_base_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    lmstudio_model: Mapped[str | None] = mapped_column(String(255), nullable=True)
    lmstudio_api_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # NanoGPT で使う文章モデルと画像モデル(consts/nanogpt の一覧か、
    # nanogpt_custom_models に控えたモデルの ID)。NULL は既定
    nanogpt_text_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    nanogpt_image_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # NanoGPT の一覧から選んだ、consts/nanogpt の一覧に無いモデルの控え(JSON)。
    # 形は services/nanogpt_config.dump_custom_models を参照
    nanogpt_custom_models: Mapped[str | None] = mapped_column(Text, nullable=True)
    self_profile_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    memory_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Prompt Expander 専用設定（JSON）。スキーマは services/prompt_expander_service.PromptExpanderSettings
    prompt_expander_settings_json: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    sessions: Mapped[list[Session]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    achieved_endings: Mapped[list[AchievedEnding]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    adventure_runs: Mapped[list[AdventureRun]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    prompt_expander_sessions: Mapped[list[PromptExpanderSession]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    character_chat_threads: Mapped[list[CharacterChatThread]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    character_id: Mapped[str | None] = mapped_column(String, nullable=True)
    current_image_path: Mapped[str] = mapped_column(Text, nullable=False)
    transformation_count: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    self_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    play_memory_system_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    play_memory_user_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    play_memory_system_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="1", nullable=False
    )
    play_memory_user_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="1", nullable=False
    )
    play_memory_system_updated_at: Mapped[datetime | None] = mapped_column(
        nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )

    user: Mapped[User] = relationship(back_populates="sessions")
    history: Mapped[list[History]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    stats: Mapped[SessionStats | None] = relationship(
        back_populates="session", cascade="all, delete-orphan", uselist=False
    )
    conversations: Mapped[list[Conversation]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    attributes: Mapped[list[SessionAttribute]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    session_characters: Mapped[list[SessionCharacter]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_sessions_user_id", "user_id"),
        Index("idx_sessions_active", "user_id", "is_active"),
    )


class History(Base):
    __tablename__ = "history"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False
    )
    instruction: Mapped[str] = mapped_column(Text, nullable=False)
    image_path: Mapped[str] = mapped_column(Text, nullable=False)
    feeling_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    before_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    after_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    instruction_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    surroundings_image_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 複数人表示: この手番で描いた各人物の姿 [{character_id, tags, spec_rev}]。
    # 人物ごとのタグが無い手番（非 Opus・生成失敗など）は NULL
    character_states_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 依頼モード: この手番の評価 {satisfaction, fit, met_preference_ids, hint}。
    # 依頼の無いセッション・評価しない手番は NULL
    request_evaluation_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 絵と本文を別の操作で作る手番: 本文をまだ書いていない間だけ、1 回目の操作で
    # 組み立てた本文のプロンプトを持つ(PendingTurnText)。書き終えたら NULL に戻す
    pending_text_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )

    session: Mapped[Session] = relationship(back_populates="history")
    tag: Mapped[TransformationTag | None] = relationship(
        back_populates="history", cascade="all, delete-orphan", uselist=False
    )

    __table_args__ = (
        Index("idx_history_session_id", "session_id"),
        Index("idx_history_created_at", "session_id", "created_at"),
    )


class SessionStats(Base):
    __tablename__ = "session_stats"

    session_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("sessions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    bloom: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    shame: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    adaptation: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    passed_critical_points: Mapped[str] = mapped_column(
        Text, default="[]", nullable=False
    )
    difficulty: Mapped[str] = mapped_column(String, default="normal", nullable=False)
    nsfw_mode: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    session: Mapped[Session] = relationship(back_populates="stats")

    @property
    def passed_critical_points_list(self) -> list[int]:
        return json.loads(self.passed_critical_points)

    @passed_critical_points_list.setter
    def passed_critical_points_list(self, value: list[int]) -> None:
        self.passed_critical_points = json.dumps(value)


class TransformationTag(Base):
    __tablename__ = "transformation_tags"

    history_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("history.id", ondelete="CASCADE"),
        primary_key=True,
    )
    costume_category: Mapped[str] = mapped_column(
        String, default="other", nullable=False
    )
    exposure_level: Mapped[str] = mapped_column(
        String, default="medium", nullable=False
    )
    age_impression: Mapped[str] = mapped_column(
        String, default="unknown", nullable=False
    )

    history: Mapped[History] = relationship(back_populates="tag")


class AchievedEnding(Base):
    __tablename__ = "achieved_endings"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    ending_id: Mapped[str] = mapped_column(String, nullable=False)
    session_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    achieved_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )

    user: Mapped[User] = relationship(back_populates="achieved_endings")

    __table_args__ = (
        Index("idx_achieved_endings_unique", "user_id", "ending_id", unique=True),
        Index("idx_achieved_endings_user", "user_id"),
    )


class Conversation(Base):
    __tablename__ = "conversation"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    instruction_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    attached_image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    related_history_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )

    session: Mapped[Session] = relationship(back_populates="conversations")

    __table_args__ = (
        Index("idx_conversation_session_id", "session_id"),
        Index("idx_conversation_created_at", "session_id", "created_at"),
    )


class SessionAttribute(Base):
    __tablename__ = "session_attributes"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False
    )
    attribute_text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )

    session: Mapped[Session] = relationship(back_populates="attributes")

    __table_args__ = (Index("idx_session_attributes_session_id", "session_id"),)


class AdventureRun(Base):
    __tablename__ = "adventure_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    source_session_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("sessions.id", ondelete="SET NULL"), nullable=True
    )
    source_history_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("history.id", ondelete="SET NULL"), nullable=True
    )
    # Prompt Expander のエントリを開始素材にした場合の ID。
    # run は開始画像をコピーして保持するため FK は張らない（SQLite の table rebuild 回避）
    source_prompt_expander_entry_id: Mapped[str | None] = mapped_column(
        String, nullable=True
    )
    preset: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    constraints_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)
    state_json: Mapped[str] = mapped_column(Text, nullable=False)
    # 開幕(手番0)時点の復元素材。手番0への巻き戻しに使う。
    # {"state": {...}, "current_image_path": ..., "portrait_image_path": ...,
    #  "background_image_path": ...} を保存する。旧runでは NULL
    opening_state_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    current_image_path: Mapped[str] = mapped_column(Text, nullable=False)
    initial_image_path: Mapped[str] = mapped_column(Text, nullable=False)
    background_image_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    portrait_image_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String, default="active", nullable=False)
    turn_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_turns: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    ending_title: Mapped[str | None] = mapped_column(Text, nullable=True)
    ending_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    language: Mapped[str] = mapped_column(String, default="ja", nullable=False)
    nsfw_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    text_model: Mapped[str] = mapped_column(String, nullable=False)
    image_provider: Mapped[str] = mapped_column(String, nullable=False)
    image_model: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )

    user: Mapped[User] = relationship(back_populates="adventure_runs")
    turns: Mapped[list[AdventureTurn]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_adventure_runs_user_updated", "user_id", "updated_at"),
        Index("idx_adventure_runs_source_session", "source_session_id"),
    )


class AdventureTurn(Base):
    __tablename__ = "adventure_turns"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String, ForeignKey("adventure_runs.id", ondelete="CASCADE"), nullable=False
    )
    client_turn_id: Mapped[str] = mapped_column(String, nullable=False)
    turn_number: Mapped[int] = mapped_column(Integer, nullable=False)
    user_input: Mapped[str] = mapped_column(Text, nullable=False)
    input_kind: Mapped[str] = mapped_column(String, nullable=False)
    narrative: Mapped[str] = mapped_column(Text, nullable=False)
    choices_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    state_delta_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    image_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_status: Mapped[str] = mapped_column(
        String, default="not_requested", nullable=False
    )
    portrait_image_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    portrait_status: Mapped[str] = mapped_column(
        String, default="not_requested", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )

    run: Mapped[AdventureRun] = relationship(back_populates="turns")

    __table_args__ = (
        Index("idx_adventure_turns_run_number", "run_id", "turn_number", unique=True),
        Index("idx_adventure_turns_client", "run_id", "client_turn_id", unique=True),
    )


class AchievementCount(Base):
    __tablename__ = "achievement_counts"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    crossdress_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    gender_change_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reality_alter_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, nullable=False)


class UserAchievement(Base):
    __tablename__ = "user_achievements"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    achievement_id: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    session_id: Mapped[str | None] = mapped_column(String, nullable=True)
    achieved_at: Mapped[str | None] = mapped_column(String, nullable=True)
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, nullable=False)

    __table_args__ = (
        Index("idx_user_achievements_achievement_id", "achievement_id"),
        Index("idx_user_achievements_achieved_at", "achieved_at"),
    )


class SessionCharacter(Base):
    """Per-session character record (spec 005).

    Belongs to one Session. Cascade-deleted when session is removed.
    Multiple characters per session (max count enforced at service layer).
    """

    __tablename__ = "session_character"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False
    )
    slot_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    appearance_natural: Mapped[str] = mapped_column(Text, default="", nullable=False)
    appearance_tags: Mapped[str] = mapped_column(Text, default="", nullable=False)
    position: Mapped[str] = mapped_column(String(16), default="center", nullable=False)
    is_protagonist: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, server_default="0"
    )
    appearance_lock: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, server_default="0"
    )
    exclude_from_effects: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, server_default="0"
    )
    source_preset_id: Mapped[str | None] = mapped_column(String, nullable=True)
    # 人物ごとのネガティブタグ（NovelAI の character prompt の uc に入る）
    negative_tags: Mapped[str] = mapped_column(
        Text, default="", nullable=False, server_default=""
    )
    # 性格プロフィール（CharacterProfile の JSON）。未設定は None
    profile_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    # False の人物は登録を残したまま画像・テキストのプロンプトから外す
    on_stage: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False, server_default="1"
    )
    # 姿を選んだソースのサムネイル（API 相対パス）
    thumbnail_url: Mapped[str | None] = mapped_column(String, nullable=True)
    # 画像に使う設定（タグ、タグが空なら自然文）を変えるたびに上がる連番。
    # 履歴に残した姿の spec_rev と一致する間だけ、その姿を引き継ぐ
    appearance_spec_rev: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )

    session: Mapped[Session] = relationship(back_populates="session_characters")

    __table_args__ = (
        Index("idx_session_character_session_slot", "session_id", "slot_index"),
    )


class CharacterPreset(Base):
    """Global character preset reusable across sessions (spec 005).

    No FK relationship to SessionCharacter; deletion is independent.
    キャラクターメイクで作ったキャラクターも兼ねる。avatar_model_id は FK を
    張らず(SQLite の table rebuild 回避)、削除済みのモデルは読み時に無視する。
    立ち絵は data/character_images/{id}/ に置き portrait_path に data 相対パスを持つ。
    """

    __tablename__ = "character_preset"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    appearance_natural: Mapped[str] = mapped_column(Text, default="", nullable=False)
    appearance_tags: Mapped[str] = mapped_column(Text, default="", nullable=False)
    default_position: Mapped[str] = mapped_column(
        String(16), default="center", nullable=False
    )
    tags_meta: Mapped[str | None] = mapped_column(Text, nullable=True)
    negative_tags: Mapped[str] = mapped_column(
        Text, default="", nullable=False, server_default=""
    )
    profile_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    thumbnail_url: Mapped[str | None] = mapped_column(String, nullable=True)
    avatar_model_id: Mapped[str | None] = mapped_column(String, nullable=True)
    # {"speaker_id": ..., "style_id": ...}。未設定ならユーザー設定の声
    voice_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    portrait_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    # サロン経営でお客様として来店するか(立ち絵があるときだけ来店候補に入る)
    salon_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="1"
    )
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )

    __table_args__ = (Index("idx_character_preset_name", "name"),)


class CharacterGroupPreset(Base):
    """Named snapshot of a session's non-protagonist cast.

    Members are stored as a JSON list so the group stays usable even when the
    one-person presets it was built from are edited or deleted.
    """

    __tablename__ = "character_group_preset"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    members_json: Mapped[str] = mapped_column(
        Text, default="[]", nullable=False, server_default="[]"
    )
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )

    __table_args__ = (Index("idx_character_group_preset_name", "name"),)


class PlaySummary(Base):
    """LLM-generated play summary and title for a session."""

    __tablename__ = "play_summaries"

    session_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("sessions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False, default="")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    timeline_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )

    session: Mapped[Session] = relationship(backref="play_summary")


class SessionRequest(Base):
    """依頼モード: キャラクターが「なりたい姿」を依頼する、セッション 1 件の依頼内容。

    願い(表示)と伏せた好みは LLM が生成する。手番ごとの評価は
    history.request_evaluation_json に置き、ここは依頼そのものと達成状態だけを持つ。
    """

    __tablename__ = "session_requests"

    session_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("sessions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    wish_text: Mapped[str] = mapped_column(Text, nullable=False)
    # [{id, text, hint}]。text はフロントへ送らない(満たされた分だけ開示する)
    preferences_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    language: Mapped[str] = mapped_column(String, nullable=False, default="ja")
    # 施術の手数の上限。None は上限なし。使った手数は履歴の評価済み手番から数える
    turn_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # カウンセリングで質問できる回数と、そのやり取り [{question, answer}]
    question_limit: Mapped[int] = mapped_column(
        Integer, nullable=False, default=2, server_default="2"
    )
    questions_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="[]", server_default="[]"
    )
    # 心境の中のヒント(まだ満たされていない好みをほのめかす一文)に目印を付けさせるか
    emphasize_hints: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    # カウンセリングの答えに滲ませる手掛かりの強さ(plain / normal / subtle)
    clue_level: Mapped[str] = mapped_column(
        String, nullable=False, default="normal", server_default="normal"
    )
    # 成人向けの依頼か(サロンの過激施術)。生成が通らず全年齢に切り戻したときは False
    sensitive: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    # 成人向けの依頼で、願いの姿でしたいこと(お披露目の体験の場面の指示)。それ以外は None
    experience_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # active / fulfilled。一度満たしたら fulfilled のまま(後の手番で下がっても戻さない)
    status: Mapped[str] = mapped_column(String, nullable=False, default="active")
    fulfilled_history_id: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )


class SalonRun(Base):
    """サロン経営モードの1軒(開店から閉店まで)。決算のあと次の期へ続けられる。

    数値(現金・評判・週)は Python が決める。週ごとの収支の記録と期ごとの決算は state_json に置く。
    total_weeks は今の期の最終週(期を重ねると増える)。
    """

    __tablename__ = "salon_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    # active / completed / bankrupt
    status: Mapped[str] = mapped_column(String, nullable=False, default="active")
    week: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    total_weeks: Mapped[int] = mapped_column(Integer, nullable=False)
    cash: Mapped[int] = mapped_column(Integer, nullable=False)
    reputation: Mapped[int] = mapped_column(Integer, nullable=False)
    # 予約の抽選に使う。run ごとに固定し、同じ週の予約は作り直しても同じになる
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    state_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )

    __table_args__ = (Index("idx_salon_runs_user_updated", "user_id", "updated_at"),)


class SalonVisit(Base):
    """サロンへの来店1件(予約から会計まで)。接客は依頼付きの通常セッションで行う。"""

    __tablename__ = "salon_visits"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    salon_id: Mapped[str] = mapped_column(
        String, ForeignKey("salon_runs.id", ondelete="CASCADE"), nullable=False
    )
    week: Mapped[int] = mapped_column(Integer, nullable=False)
    slot: Mapped[int] = mapped_column(Integer, nullable=False)
    # template / custom(保存済みカスタムキャラ) / preset(キャラクター画面で作ったキャラ)
    customer_source: Mapped[str] = mapped_column(String, nullable=False)
    customer_id: Mapped[str] = mapped_column(String, nullable=False)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    session_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("sessions.id", ondelete="SET NULL"), nullable=True
    )
    # booked / serving / done / declined
    status: Mapped[str] = mapped_column(String, nullable=False, default="booked")
    satisfaction: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fulfilled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    payment: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    reputation_delta: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    review: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 願いを叶えて、施術した姿のまま帰ったときの最後の手番。翌週もこの姿で来店する
    kept_history_id: Mapped[str | None] = mapped_column(String, nullable=True)
    # 前回持ち帰った姿で来店する予約なら、その手番。接客はここから分岐して始める
    start_history_id: Mapped[str | None] = mapped_column(String, nullable=True)
    # 過激施術のお披露目で体験の場面まで描けたときの、満足度への加点(satisfaction に含む)
    experience_bonus: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    # 資金で足した施術の代金(購入時に現金から引いている)。足した手数は代金 ÷ 単価
    extra_cost: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    # 会計の上乗せ(payment に含む)。評判に応じたチップと、姿を持ち越して続けて来た常連の指名料
    tip: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    regular_fee: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )

    __table_args__ = (
        Index("idx_salon_visits_salon_week", "salon_id", "week", "slot"),
        Index("idx_salon_visits_session", "session_id"),
    )


class ParameterChangeLog(Base):
    """Per-stat parameter change record per history entry.

    Used for traceability and revert-on-history-delete (spec 004).
    """

    __tablename__ = "parameter_change_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    history_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("history.id", ondelete="CASCADE"),
        nullable=False,
    )
    stat_name: Mapped[str] = mapped_column(String, nullable=False)
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    prev_value: Mapped[int] = mapped_column(Integer, nullable=False)
    new_value: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )

    __table_args__ = (
        Index("idx_pcl_history_id", "history_id"),
        Index("idx_pcl_session_id", "session_id"),
    )


class FavoriteOutfit(Base):
    """履歴画像へのお気に入りブックマーク（衣装スナップショット）."""

    __tablename__ = "favorite_outfits"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    history_id: Mapped[str] = mapped_column(
        String, ForeignKey("history.id", ondelete="CASCADE"), nullable=False
    )
    session_id: Mapped[str] = mapped_column(
        String, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False
    )
    label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )

    __table_args__ = (
        Index(
            "idx_favorite_outfits_user_history",
            "user_id",
            "history_id",
            unique=True,
        ),
        Index("idx_favorite_outfits_user_created", "user_id", "created_at"),
        Index("idx_favorite_outfits_history_id", "history_id"),
    )


class FavoritePromptCategory(Base):
    """お気に入りプロンプトのカテゴリー（TSF Closet 内に保存する）."""

    __tablename__ = "favorite_prompt_categories"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    color: Mapped[str] = mapped_column(String(7), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )

    __table_args__ = (
        Index("idx_favorite_prompt_categories_user", "user_id", "sort_order"),
    )


class FavoritePrompt(Base):
    """お気に入りプロンプト（よく使うタグや文章の保存先。NovelAI とは同期しない）."""

    __tablename__ = "favorite_prompts"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    category_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("favorite_prompt_categories.id", ondelete="SET NULL"),
        nullable=True,
    )
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    color: Mapped[str] = mapped_column(String(7), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )

    __table_args__ = (
        Index("idx_favorite_prompts_user", "user_id", "sort_order"),
        Index("idx_favorite_prompts_category", "category_id"),
    )


class PromptExpanderSession(Base):
    """Prompt Expander のセッション（1セッション複数エントリ）."""

    __tablename__ = "prompt_expander_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(
        String(120), default="", nullable=False, server_default=""
    )
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )

    user: Mapped[User] = relationship(back_populates="prompt_expander_sessions")
    entries: Mapped[list[PromptExpanderEntry]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_prompt_expander_sessions_user_updated", "user_id", "updated_at"),
    )


class PromptExpanderEntry(Base):
    """Prompt Expander の履歴エントリ（生成画像またはアップロード画像）."""

    __tablename__ = "prompt_expander_entries"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("prompt_expander_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    # generated | uploaded
    kind: Mapped[str] = mapped_column(String, nullable=False, default="generated")
    # 拡張前のユーザー指示（拡張 OFF のときは final_prompt と同じ文面）。
    # 漫画のネームから作ったときはネームの文面
    instruction: Mapped[str | None] = mapped_column(Text, nullable=True)
    # ネームの下書き元のあらすじ。ネームから作ったときだけ入る（復元で欄を分けて戻すため）
    synopsis: Mapped[str | None] = mapped_column(Text, nullable=True)
    # instruction を書いた欄。instruction（指示・あらすじの欄）| script（ネームの欄）。
    # あらすじを空のままネームを手書きしたエントリも、復元でネームの欄へ戻すため。
    # NULL は記録前の古いエントリ（synopsis の有無で見分ける）
    instruction_source: Mapped[str | None] = mapped_column(String, nullable=True)
    # off | japanese | tags
    positive_expand_mode: Mapped[str] = mapped_column(
        String, default="off", nullable=False, server_default="off"
    )
    negative_expand_mode: Mapped[str] = mapped_column(
        String, default="off", nullable=False, server_default="off"
    )
    character_mode: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, server_default="0"
    )
    final_prompt: Mapped[str] = mapped_column(
        Text, default="", nullable=False, server_default=""
    )
    final_negative_prompt: Mapped[str] = mapped_column(
        Text, default="", nullable=False, server_default=""
    )
    # list[str] を JSON で保持
    character_prompts_json: Mapped[str] = mapped_column(
        Text, default="[]", nullable=False, server_default="[]"
    )
    image_model: Mapped[str | None] = mapped_column(String, nullable=True)
    text_model: Mapped[str | None] = mapped_column(String, nullable=True)
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    i2i_strength: Mapped[float | None] = mapped_column(Float, nullable=True)
    i2i_noise: Mapped[float | None] = mapped_column(Float, nullable=True)
    image_size: Mapped[str | None] = mapped_column(String, nullable=True)
    # 漫画モード（V5 のコマ割り）で拡張したプロンプトか。panel_count は None がおまかせ
    manga_mode: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, server_default="0"
    )
    manga_panel_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # none | history | entry | upload
    source_kind: Mapped[str] = mapped_column(
        String, default="none", nullable=False, server_default="none"
    )
    source_history_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("history.id", ondelete="SET NULL"), nullable=True
    )
    source_entry_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("prompt_expander_entries.id", ondelete="SET NULL"),
        nullable=True,
    )
    # 背景透過で生成したか（接尾辞は保存せず、生成時に image_model から導出する）
    transparent_background: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, server_default="0"
    )
    # 精密参照（複数枚）。[{kind, history_id, entry_id, character_preset_id, type,
    # include_outfit, strength, fidelity, name}] の JSON。NULL の古いエントリは下の
    # 単数の列（1 枚だけの参照）を読む
    references_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 精密参照（character reference）の参照元（1 枚だけだった頃の記録）。
    # none | history | entry | upload
    reference_kind: Mapped[str] = mapped_column(
        String, default="none", nullable=False, server_default="none"
    )
    reference_history_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("history.id", ondelete="SET NULL"), nullable=True
    )
    reference_entry_id: Mapped[str | None] = mapped_column(
        String,
        ForeignKey("prompt_expander_entries.id", ondelete="SET NULL"),
        nullable=True,
    )
    # character | style | character&style | costume（参照ありのときだけ値を持つ）
    reference_type: Mapped[str | None] = mapped_column(String, nullable=True)
    # 衣装も参照したか（V5 の参照のときだけ値を持つ）
    reference_include_outfit: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True
    )
    reference_strength: Mapped[float | None] = mapped_column(Float, nullable=True)
    # 忠実度（V4.5 の参照のときだけ値を持つ。V5 では廃止）
    reference_fidelity: Mapped[float | None] = mapped_column(Float, nullable=True)
    # インペイント（部分修正）で生成したか。マスクは画像と同じ場所へ _mask.png で残す
    inpaint: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, server_default="0"
    )
    inpaint_mask_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    # data/ からの相対パス（例: data/prompt_expander_images/{session_id}/{entry_id}.png）
    image_path: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )

    session: Mapped[PromptExpanderSession] = relationship(back_populates="entries")

    __table_args__ = (
        Index(
            "idx_prompt_expander_entries_session_created",
            "session_id",
            "created_at",
        ),
        Index("idx_prompt_expander_entries_created", "created_at"),
    )


class AvatarModel(Base):
    """ユーザーが登録した 3D アバター(VRM)。

    ファイル本体は settings.avatar_models_dir に ``{id}.vrm`` の名前で置き、
    file_path にはその bare filename だけを持つ(クライアントのファイル名は
    使わない)。meta_json は VRM の meta を正規化した JSON。
    """

    __tablename__ = "avatar_models"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    # 同じキャラクターの衣装差分をまとめるグループ名。空(None)は未分類。
    # 登録時はファイル名 ``名前_衣装_….vrm`` から自動で入れ、最終的にはユーザーが
    # 付け替える。run は個々のモデル ID を参照するため、付け替えても壊れない
    character_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    # グループ内での差分の説明(「水着 髪束ねたVer」など)。LLM が着替え先を
    # 選ぶときの手掛かりと、一覧・選択 UI の表示名に使う
    variant_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # "0" (VRM 0.x) または "1" (VRM 1.0)
    vrm_spec_version: Mapped[str] = mapped_column(
        String, nullable=False, default="0", server_default="0"
    )
    meta_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="{}", server_default="{}"
    )
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )

    __table_args__ = (
        Index("idx_avatar_models_created", "created_at"),
        Index("idx_avatar_models_character", "character_name"),
    )


class CharacterChatThread(Base):
    """キャラチャット(TSF シナリオを経由しない 1 対 1 の会話)のスレッド。

    kind は "base"(案内役キャラ。ユーザーごとに 1 件)、"session"(過去セッション
    時点の人物をスナップショットしたキャラ)、"adventure"(TSF シナリオの攻略対象)、
    "character"(キャラクターメイクで作ったキャラ)。persona_json / appearance_json は
    services/character_chat_service が読み書きする JSON で、立ち絵は
    data/character_chat_images/{thread_id}/ に置き portrait_path に data 相対パスを
    持つ(base で NULL のときは同梱 PNG を読み時に解決する)。
    """

    __tablename__ = "character_chat_threads"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    pronoun: Mapped[str] = mapped_column(String(16), nullable=False, default="私")
    persona_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="{}", server_default="{}"
    )
    appearance_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="{}", server_default="{}"
    )
    portrait_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_session_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("sessions.id", ondelete="SET NULL"), nullable=True
    )
    source_history_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("history.id", ondelete="SET NULL"), nullable=True
    )
    # Prompt Expander のエントリを姿の元にした場合の ID。
    # 画像はコピーして保持するため FK は張らない（SQLite の table rebuild 回避）
    source_prompt_expander_entry_id: Mapped[str | None] = mapped_column(
        String, nullable=True
    )
    # kind="adventure" のとき紐づく TSF シナリオ(AdventureRun)の ID。人物設定は
    # 毎回 run からライブで読む。run 削除後も会話を残すため FK は張らない
    source_run_id: Mapped[str | None] = mapped_column(String, nullable=True)
    # 紐づくキャラクター(CharacterPreset)の ID。性格・口調・知識は毎回ここから
    # ライブで読む。キャラクター削除後も会話を残すため FK は張らない
    character_preset_id: Mapped[str | None] = mapped_column(String, nullable=True)
    # 長いスレッド向けのローリング要約と、要約に反映済みのメッセージ数
    summary_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_message_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    language: Mapped[str] = mapped_column(
        String, nullable=False, default="ja", server_default="ja"
    )
    nsfw_mode: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )

    user: Mapped[User] = relationship(back_populates="character_chat_threads")
    messages: Mapped[list[CharacterChatMessage]] = relationship(
        back_populates="thread",
        cascade="all, delete-orphan",
        order_by="CharacterChatMessage.created_at",
    )

    __table_args__ = (
        Index("idx_character_chat_threads_user_updated", "user_id", "updated_at"),
        Index("idx_character_chat_threads_user_kind", "user_id", "kind"),
        Index("idx_character_chat_threads_source_run", "source_run_id"),
        Index("idx_character_chat_threads_character_preset", "character_preset_id"),
    )


class CharacterChatMessage(Base):
    """キャラチャットの発言 1 件。role は "user" | "character"。

    meta_json には応答時に実行した調べ物の明細(種類・検索語・キャラが読んだ本文・
    関係するセッション ID。UI の引用表示用)や着替え要求、差し替えた立ち絵の
    ファイル名などを持つ(表示用。無くても会話は再現できる)。
    """

    __tablename__ = "character_chat_messages"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    thread_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("character_chat_threads.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    meta_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )

    thread: Mapped[CharacterChatThread] = relationship(back_populates="messages")

    __table_args__ = (
        Index("idx_character_chat_messages_thread_created", "thread_id", "created_at"),
    )


class HakoniwaWorld(Base):
    """AI箱庭モードの世界1つ(住民・掟・年代記)。

    住民・掟・出来事は state_json にまとめて持つ。day は一覧の表示用に state と同じ値を写す。
    """

    __tablename__ = "hakoniwa_worlds"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    day: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    state_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )

    __table_args__ = (
        Index("idx_hakoniwa_worlds_user_updated", "user_id", "updated_at"),
    )
