from __future__ import annotations

import json
import logging
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..consts.history_lookback import HISTORY_LOOKBACK_DEFAULT
from ..consts.language import DEFAULT_LANGUAGE, normalize_language
from ..consts.lmstudio import LMSTUDIO_MODE_LOCAL, LMSTUDIO_MODE_REMOTE
from ..consts.nanogpt import (
    NANOGPT_DEFAULT_IMAGE_MODEL,
    NANOGPT_DEFAULT_TEXT_MODEL,
    find_image_model,
    find_text_model,
)
from ..consts.novelai_models import DEFAULT_NSFW_IMAGE_MODEL, DEFAULT_SFW_IMAGE_MODEL
from ..consts.novelai_text_models import DEFAULT_NOVELAI_TEXT_MODEL
from ..databases.base import async_session_factory
from ..databases.models import User
from . import nanogpt_usage
from .aux_text_routing import (
    AUX_TEXT_PROVIDER_CHOICES,
    AUX_TEXT_PROVIDER_DEFAULT,
    normalize_aux_text_provider,
    set_aux_text_provider,
)
from .history_context import clamp_history_lookback_count
from .lmstudio_config import (
    normalize_lmstudio_base_url,
    normalize_lmstudio_mode,
    set_lmstudio_adult_content,
    set_lmstudio_config,
)
from .nanogpt_config import (
    dump_custom_models,
    normalize_nanogpt_image_model,
    normalize_nanogpt_text_model,
    parse_custom_models,
    resolve_image_model,
    resolve_text_model,
    set_nanogpt_config,
    with_custom_image_model,
    with_custom_text_model,
    without_custom_model,
)
from .novelai_generation_guard import (
    novelai_auto_generation_available,
    set_novelai_auto_generation,
)
from .secret_box import decrypt_secret, encrypt_secret, is_encrypted

DEFAULT_USER_ID = "default-user"

logger = logging.getLogger(__name__)


def _normalize_feeling_mode_value(mode: str | None) -> str:
    """feeling_mode を API 向けに正規化する。"""
    from .gender_congruence import normalize_feeling_mode

    return normalize_feeling_mode(mode)


class SettingsService:
    @staticmethod
    def _default_user_settings() -> dict:
        return {
            "nsfw_mode": False,
            "difficulty": "normal",
            "bloom_calc_method": "legacy",
            "feeling_mode": "legacy",  # legacy | gender_aware
            "gender_congruence_llm_enabled": False,
            "language": DEFAULT_LANGUAGE,
            "novelai_text_model": DEFAULT_NOVELAI_TEXT_MODEL,
            "novelai_image_model": DEFAULT_NSFW_IMAGE_MODEL,
            "novelai_curated_image_model": DEFAULT_SFW_IMAGE_MODEL,
            "tts_enabled": False,
            "tts_use_gpu": False,
            "tts_engine_dir": None,
            "tts_engine_port": None,
            "tts_model_dir": None,
            "tts_speaker_id": None,
            "tts_style_id": None,
            "tts_output_format": "wav",
            "history_lookback_count": HISTORY_LOOKBACK_DEFAULT,
            "novelai_auto_generation": False,
            "aux_text_provider": AUX_TEXT_PROVIDER_DEFAULT,
            "lmstudio_mode": LMSTUDIO_MODE_LOCAL,
            "lmstudio_base_url": "",
            "lmstudio_model": "",
            "lmstudio_api_key_set": False,
            "nanogpt_text_model": NANOGPT_DEFAULT_TEXT_MODEL,
            "nanogpt_image_model": NANOGPT_DEFAULT_IMAGE_MODEL,
        }

    @staticmethod
    def _serialize_user_settings(user: User) -> dict:
        nanogpt_custom = parse_custom_models(
            getattr(user, "nanogpt_custom_models", None)
        )
        return {
            "nsfw_mode": bool(user.nsfw_mode),
            "difficulty": user.difficulty or "normal",
            "bloom_calc_method": user.bloom_calc_method or "legacy",
            "feeling_mode": _normalize_feeling_mode_value(
                getattr(user, "feeling_mode", None)
            ),
            "gender_congruence_llm_enabled": bool(
                getattr(user, "gender_congruence_llm_enabled", 0)
            ),
            "language": normalize_language(user.language),
            "novelai_text_model": user.novelai_text_model or DEFAULT_NOVELAI_TEXT_MODEL,
            "novelai_image_model": getattr(user, "novelai_image_model", None)
            or DEFAULT_NSFW_IMAGE_MODEL,
            "novelai_curated_image_model": getattr(
                user, "novelai_curated_image_model", None
            )
            or DEFAULT_SFW_IMAGE_MODEL,
            "tts_enabled": bool(user.tts_enabled),
            "tts_use_gpu": bool(user.tts_use_gpu),
            "tts_engine_dir": user.tts_engine_dir,
            "tts_engine_port": getattr(user, "tts_engine_port", None),
            "tts_model_dir": user.tts_model_dir,
            "tts_speaker_id": user.tts_speaker_id,
            "tts_style_id": user.tts_style_id,
            "tts_output_format": user.tts_output_format or "wav",
            "history_lookback_count": clamp_history_lookback_count(
                getattr(user, "history_lookback_count", None)
            ),
            # 選べない作りでは、保存済みの ON を効かせない
            "novelai_auto_generation": novelai_auto_generation_available()
            and bool(getattr(user, "novelai_auto_generation", 0)),
            "aux_text_provider": normalize_aux_text_provider(
                getattr(user, "aux_text_provider", None)
            )
            or AUX_TEXT_PROVIDER_DEFAULT,
            "lmstudio_mode": normalize_lmstudio_mode(
                getattr(user, "lmstudio_mode", None)
            ),
            "lmstudio_base_url": getattr(user, "lmstudio_base_url", None) or "",
            "lmstudio_model": getattr(user, "lmstudio_model", None) or "",
            # トークンの中身は返さない(有無だけ)。鍵ファイルを無くして読めない保存値は
            # 未設定として扱う
            "lmstudio_api_key_set": bool(
                decrypt_secret(getattr(user, "lmstudio_api_key", None))
            ),
            # 確認済みの一覧にも、自分で選んだモデルの控えにも無い保存値は、
            # 既定のモデルとして返す
            "nanogpt_text_model": normalize_nanogpt_text_model(
                getattr(user, "nanogpt_text_model", None), nanogpt_custom
            ),
            "nanogpt_image_model": normalize_nanogpt_image_model(
                getattr(user, "nanogpt_image_model", None), nanogpt_custom
            ),
        }

    async def _get_user_settings_with_session(
        self,
        user_id: str,
        session: AsyncSession,
    ) -> dict:
        result = await session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if user is None:
            return self._default_user_settings()
        return self._serialize_user_settings(user)

    async def get_user_settings(
        self,
        user_id: str = DEFAULT_USER_ID,
    ) -> dict:
        async with async_session_factory() as session:
            return await self._get_user_settings_with_session(user_id, session)

    async def update_user_settings(
        self,
        user_id: str = DEFAULT_USER_ID,
        nsfw_mode: bool | None = None,
        difficulty: str | None = None,
        bloom_calc_method: str | None = None,
        feeling_mode: str | None = None,
        gender_congruence_llm_enabled: bool | None = None,
        language: str | None = None,
        novelai_text_model: str | None = None,
        novelai_image_model: str | None = None,
        novelai_curated_image_model: str | None = None,
        tts_enabled: bool | None = None,
        tts_use_gpu: bool | None = None,
        tts_engine_dir: str | None = None,
        tts_engine_port: int | None = None,
        tts_model_dir: str | None = None,
        tts_speaker_id: str | None = None,
        tts_style_id: str | None = None,
        tts_output_format: str | None = None,
        history_lookback_count: int | None = None,
        novelai_auto_generation: bool | None = None,
        aux_text_provider: str | None = None,
        lmstudio_mode: str | None = None,
        lmstudio_base_url: str | None = None,
        lmstudio_model: str | None = None,
        lmstudio_api_key: str | None = None,
        nanogpt_text_model: str | None = None,
        nanogpt_image_model: str | None = None,
    ) -> dict:
        has_updates = any(
            value is not None
            for value in (
                nsfw_mode,
                difficulty,
                bloom_calc_method,
                feeling_mode,
                gender_congruence_llm_enabled,
                language,
                novelai_text_model,
                novelai_image_model,
                novelai_curated_image_model,
                tts_enabled,
                tts_use_gpu,
                tts_engine_dir,
                tts_engine_port,
                tts_model_dir,
                tts_speaker_id,
                tts_style_id,
                tts_output_format,
                history_lookback_count,
                novelai_auto_generation,
                aux_text_provider,
                lmstudio_mode,
                lmstudio_base_url,
                lmstudio_model,
                lmstudio_api_key,
                nanogpt_text_model,
                nanogpt_image_model,
            )
        )

        async with async_session_factory() as session:
            result = await session.execute(select(User).where(User.id == user_id))
            user = result.scalar_one_or_none()

            if user is None and not has_updates:
                return self._default_user_settings()

            if user is None:
                user = User(
                    id=user_id,
                    nsfw_mode=0,
                    difficulty="normal",
                    language=DEFAULT_LANGUAGE,
                    tts_enabled=0,
                    tts_use_gpu=0,
                    tts_output_format="wav",
                )
                session.add(user)

            if nsfw_mode is not None:
                user.nsfw_mode = 1 if nsfw_mode else 0
            if difficulty is not None:
                user.difficulty = difficulty
            if bloom_calc_method is not None:
                user.bloom_calc_method = bloom_calc_method
            if feeling_mode is not None:
                from .gender_congruence import (
                    VALID_FEELING_MODES,
                    normalize_feeling_mode,
                )

                # new/experimental は誤って保存された別名として受け入れる
                allowed = set(VALID_FEELING_MODES) | {"new", "experimental"}
                if feeling_mode not in allowed:
                    raise ValueError(
                        f"Invalid feeling_mode: {feeling_mode}. "
                        "Use 'legacy' or 'gender_aware'."
                    )
                user.feeling_mode = normalize_feeling_mode(feeling_mode)
            if gender_congruence_llm_enabled is not None:
                user.gender_congruence_llm_enabled = (
                    1 if gender_congruence_llm_enabled else 0
                )
            if language is not None:
                user.language = normalize_language(language)
            if novelai_text_model is not None:
                user.novelai_text_model = novelai_text_model
            if novelai_image_model is not None:
                user.novelai_image_model = novelai_image_model
            if novelai_curated_image_model is not None:
                user.novelai_curated_image_model = novelai_curated_image_model
            if tts_enabled is not None:
                user.tts_enabled = 1 if tts_enabled else 0
            if tts_use_gpu is not None:
                user.tts_use_gpu = 1 if tts_use_gpu else 0
            if tts_engine_dir is not None:
                user.tts_engine_dir = tts_engine_dir.strip() or None
            if tts_engine_port is not None:
                user.tts_engine_port = tts_engine_port
            if tts_model_dir is not None:
                user.tts_model_dir = tts_model_dir.strip() or None
            if tts_speaker_id is not None:
                user.tts_speaker_id = tts_speaker_id.strip() or None
            if tts_style_id is not None:
                user.tts_style_id = tts_style_id.strip() or None
            if tts_output_format is not None:
                user.tts_output_format = tts_output_format
            if history_lookback_count is not None:
                user.history_lookback_count = clamp_history_lookback_count(
                    history_lookback_count
                )

            if novelai_auto_generation is not None:
                if novelai_auto_generation and not novelai_auto_generation_available():
                    # 選べない作りでは ON を保存させない(OFF へ戻すのは通す)
                    raise ValueError(
                        "The previous NovelAI behavior is not available in this build."
                    )
                user.novelai_auto_generation = 1 if novelai_auto_generation else 0
            if aux_text_provider is not None:
                if aux_text_provider == AUX_TEXT_PROVIDER_DEFAULT:
                    user.aux_text_provider = None
                elif aux_text_provider in AUX_TEXT_PROVIDER_CHOICES:
                    # 準備(設定ファイルへの記入や LM Studio の準備)が済む前でも選んでおける。
                    # 済むまでは route_text_provider が回さず、補助も NovelAI で行う
                    user.aux_text_provider = aux_text_provider
                else:
                    raise ValueError(
                        f"Unknown aux text provider '{aux_text_provider}'."
                    )

            # LM Studio のつなぎ先。場所か URL を変えたら、準備で決めたモデルは消す
            # (前のつなぎ先のものなので、準備し直す)
            if lmstudio_mode is not None:
                mode = normalize_lmstudio_mode(lmstudio_mode)
                if mode != normalize_lmstudio_mode(user.lmstudio_mode):
                    user.lmstudio_mode = mode
                    user.lmstudio_model = None
            if lmstudio_base_url is not None:
                # 受け付けられない URL は LMStudioConfigError(保存しない)
                base_url = normalize_lmstudio_base_url(lmstudio_base_url)
                if base_url != (user.lmstudio_base_url or ""):
                    user.lmstudio_base_url = base_url or None
                    if (
                        normalize_lmstudio_mode(user.lmstudio_mode)
                        == LMSTUDIO_MODE_REMOTE
                    ):
                        user.lmstudio_model = None
            if lmstudio_model is not None:
                user.lmstudio_model = lmstudio_model.strip() or None
            if lmstudio_api_key is not None:
                # トークンは暗号化して保存する(services/secret_box を参照)
                token = lmstudio_api_key.strip()
                user.lmstudio_api_key = encrypt_secret(token) if token else None

            if nanogpt_text_model is not None:
                text_id = nanogpt_text_model.strip()
                if find_text_model(text_id) is None:
                    await self._keep_custom_nanogpt_text_model(user, text_id)
                user.nanogpt_text_model = text_id
            if nanogpt_image_model is not None:
                image_id = nanogpt_image_model.strip()
                if find_image_model(image_id) is None:
                    await self._keep_custom_nanogpt_image_model(user, image_id)
                user.nanogpt_image_model = image_id

            if has_updates:
                await session.commit()

            serialized = self._serialize_user_settings(user)
            if user_id == DEFAULT_USER_ID:
                self._apply_generation_settings(serialized, user)
                self._apply_lmstudio_settings(user)
            return serialized

    @staticmethod
    async def _keep_custom_nanogpt_text_model(user: User, model_id: str) -> None:
        """確認済みの一覧に無い文章モデルを、NanoGPT の一覧で確かめて控える。

        一覧に無い・選べないモデルは NanoGPTModelError。一覧を読めないときは、前に選んだ
        控えがあるモデルだけを選び直せる。
        """
        custom = parse_custom_models(user.nanogpt_custom_models)
        model = await nanogpt_usage.catalog_text_model(model_id)
        if model is None:
            model = resolve_text_model(model_id, custom)
        if model is None:
            raise nanogpt_usage.NanoGPTModelError(
                nanogpt_usage.MODEL_LIST_UNAVAILABLE,
                f"Unknown NanoGPT text model '{model_id}'.",
            )
        user.nanogpt_custom_models = dump_custom_models(
            with_custom_text_model(custom, model)
        )

    @staticmethod
    async def _keep_custom_nanogpt_image_model(user: User, model_id: str) -> None:
        """確認済みの一覧に無い画像モデルを、NanoGPT の一覧で確かめて控える。"""
        custom = parse_custom_models(user.nanogpt_custom_models)
        model = await nanogpt_usage.catalog_image_model(model_id)
        if model is None:
            model = resolve_image_model(model_id, custom)
        if model is None:
            raise nanogpt_usage.NanoGPTModelError(
                nanogpt_usage.MODEL_LIST_UNAVAILABLE,
                f"Unknown NanoGPT image model '{model_id}'.",
            )
        user.nanogpt_custom_models = dump_custom_models(
            with_custom_image_model(custom, model)
        )

    async def remove_nanogpt_custom_model(
        self,
        kind: Literal["text", "image"],
        model_id: str,
        user_id: str = DEFAULT_USER_ID,
    ) -> None:
        """自分で選んだモデルを選択欄から消す。控えに無いモデルでは何もしない。

        生成に使うモデルとして選んでいるあいだは消さない(NanoGPTModelError)。消すと
        知らないうちに既定のモデルへ変わり、料金も変わることがあるため。
        """
        async with async_session_factory() as session:
            result = await session.execute(select(User).where(User.id == user_id))
            user = result.scalar_one_or_none()
            if user is None:
                return
            custom = parse_custom_models(user.nanogpt_custom_models)
            remaining = without_custom_model(custom, kind, model_id)
            if remaining == custom:
                return
            selected = (
                user.nanogpt_text_model if kind == "text" else user.nanogpt_image_model
            )
            if model_id == selected:
                raise nanogpt_usage.NanoGPTModelError(
                    nanogpt_usage.MODEL_IN_USE,
                    f"NanoGPT {kind} model '{model_id}' is in use.",
                )
            user.nanogpt_custom_models = dump_custom_models(remaining)
            await session.commit()
            if user_id == DEFAULT_USER_ID:
                self._apply_generation_settings(
                    self._serialize_user_settings(user), user
                )

    @staticmethod
    def _apply_generation_settings(current: dict, user: User | None) -> None:
        set_novelai_auto_generation(current["novelai_auto_generation"])
        set_aux_text_provider(current["aux_text_provider"])
        set_nanogpt_config(
            text_model=current["nanogpt_text_model"],
            image_model=current["nanogpt_image_model"],
            custom_models=getattr(user, "nanogpt_custom_models", None),
        )
        # LM Studio へ送るタグ変換の指示に、成人向けの文を足すかどうか
        set_lmstudio_adult_content(current["nsfw_mode"])

    @staticmethod
    def _apply_lmstudio_settings(user: User | None) -> None:
        """LM Studio のつなぎ先を実行時の設定へ写す。

        トークンは API の応答に載せないため、直列化した値ではなく行から読む
        (保存値は暗号化してあるので、ここで元へ戻す)。
        """
        set_lmstudio_config(
            mode=getattr(user, "lmstudio_mode", None),
            base_url=getattr(user, "lmstudio_base_url", None),
            model=getattr(user, "lmstudio_model", None),
            api_key=decrypt_secret(getattr(user, "lmstudio_api_key", None)),
        )

    async def load_generation_settings(self) -> None:
        """保存されている生成の設定を反映する(起動時)。

        「NovelAI でも以前の動きを使う」、「補助の文章生成」の送り先、NanoGPT のモデル、
        LM Studio のつなぎ先と、LM Studio へ送るタグ変換の指示に成人向けの文を足すか
        どうか(NSFW モード)。
        """
        async with async_session_factory() as session:
            result = await session.execute(
                select(User).where(User.id == DEFAULT_USER_ID)
            )
            user = result.scalar_one_or_none()
            current = (
                self._default_user_settings()
                if user is None
                else self._serialize_user_settings(user)
            )
            self._apply_generation_settings(current, user)
            self._apply_lmstudio_settings(user)
            await self._encrypt_plain_lmstudio_api_key(session, user)

    @staticmethod
    async def _encrypt_plain_lmstudio_api_key(
        session: AsyncSession, user: User | None
    ) -> None:
        """暗号化を入れる前に保存した平文のトークンを、暗号化した形へ直す(起動時)。

        直せなくても起動は止めない(平文のままでも読める)。
        """
        stored = getattr(user, "lmstudio_api_key", None)
        if user is None or not stored or is_encrypted(stored):
            return
        try:
            user.lmstudio_api_key = encrypt_secret(stored)
            await session.commit()
        except Exception as exc:
            logger.warning(
                "could not encrypt the stored LM Studio token: %s: %s",
                type(exc).__name__,
                exc,
            )

    async def get_self_profile(
        self,
        user_id: str = DEFAULT_USER_ID,
    ) -> dict | None:
        """Return the parsed self_profile_json for the given user, or None."""
        async with async_session_factory() as session:
            result = await session.execute(select(User).where(User.id == user_id))
            user = result.scalar_one_or_none()
            if user is None or not user.self_profile_json:
                return None
            try:
                return json.loads(user.self_profile_json)
            except (json.JSONDecodeError, TypeError):
                return None

    async def generate_self_profile(self, input_text: str) -> dict:
        """Generate a SelfProfile JSON from free-form user text via LLM (R-008).

        Args:
            input_text: User's self-introduction or personality description

        Returns:
            Parsed SelfProfile dict

        Raises:
            ValueError: If LLM output is not valid JSON
        """
        from .llm_service import llm_service
        from .self_mode_prompts import build_self_profile_generation_prompt

        system_prompt, user_prompt = build_self_profile_generation_prompt(input_text)
        result = await llm_service.generate_text(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )

        # Parse the JSON output from LLM
        raw = result.content.strip()
        # Handle markdown code blocks
        if raw.startswith("```"):
            lines = raw.split("\n")
            # Remove first and last lines (``` markers)
            lines = [line for line in lines if not line.strip().startswith("```")]
            raw = "\n".join(lines).strip()

        try:
            profile = json.loads(raw)
        except json.JSONDecodeError as e:
            logger.error("LLM returned invalid JSON for profile generation: %s", raw)
            raise ValueError(f"Failed to parse generated profile: {e}") from e

        # Attach raw_input for traceability
        profile["raw_input"] = input_text[:1000]
        return profile

    async def save_self_profile(
        self,
        profile: dict,
        user_id: str = DEFAULT_USER_ID,
    ) -> dict:
        """Save a SelfProfile JSON to the user record.

        Args:
            profile: SelfProfile dict to persist
            user_id: User identifier

        Returns:
            The saved profile dict
        """
        profile_json = json.dumps(profile, ensure_ascii=False)

        async with async_session_factory() as session:
            result = await session.execute(select(User).where(User.id == user_id))
            user = result.scalar_one_or_none()

            if user is None:
                user = User(
                    id=user_id,
                    nsfw_mode=0,
                    difficulty="normal",
                    language=DEFAULT_LANGUAGE,
                    self_profile_json=profile_json,
                )
                session.add(user)
            else:
                user.self_profile_json = profile_json

            await session.commit()

        logger.info("Saved self profile for user %s", user_id)
        return profile

    async def get_memory_text(
        self,
        user_id: str = DEFAULT_USER_ID,
    ) -> str | None:
        """Return the stored memory text for the given user, or None."""
        async with async_session_factory() as session:
            result = await session.execute(select(User).where(User.id == user_id))
            user = result.scalar_one_or_none()
            if user is None or not user.memory_text:
                return None
            return user.memory_text

    async def save_memory_text(
        self,
        memory_text: str,
        user_id: str = DEFAULT_USER_ID,
    ) -> str:
        """Save the memory text (user preference/kink summary) to the user record.

        Args:
            memory_text: Free-form text describing the user's preferences
            user_id: User identifier

        Returns:
            The saved memory text
        """
        async with async_session_factory() as session:
            result = await session.execute(select(User).where(User.id == user_id))
            user = result.scalar_one_or_none()

            if user is None:
                user = User(
                    id=user_id,
                    nsfw_mode=0,
                    difficulty="normal",
                    language=DEFAULT_LANGUAGE,
                    memory_text=memory_text,
                )
                session.add(user)
            else:
                user.memory_text = memory_text

            await session.commit()

        logger.info(
            "Saved memory text for user %s (%d chars)", user_id, len(memory_text)
        )
        return memory_text


settings_service = SettingsService()
