from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..schemas.settings import (
    SelfProfileGenerateRequest,
    SelfProfileSaveRequest,
    UserSettingsResponse,
    UserSettingsUpdateRequest,
)
from ..services.lmstudio_config import LMStudioConfigError
from ..services.nanogpt_usage import NanoGPTModelError
from ..services.novelai_generation_guard import novelai_auto_generation_available
from ..services.providers import (
    aux_text_provider_details,
    aux_text_provider_options,
    image_edit_supported,
    nanogpt_image_in_use,
    nanogpt_in_use,
    nanogpt_text_configured,
    nanogpt_text_in_use,
    novelai_aux_text_limited,
    novelai_main_text_limited,
    novelai_text_blocked_modes,
    novelai_text_in_use,
)
from ..services.real_world_lookup import real_world_configuration
from ..services.settings_service import settings_service
from ..settings.config import settings as app_settings

router = APIRouter(prefix="/settings", tags=["settings"])


def _read_only_fields() -> dict[str, object]:
    """環境変数といまの設定から決まる、読み取り専用の項目(DB には持たない)。"""
    return {
        "enable_prompt_preview": bool(app_settings.enable_prompt_preview),
        "novelai_auto_generation_available": novelai_auto_generation_available(),
        "aux_text_provider_options": aux_text_provider_options(),
        "aux_text_provider_details": aux_text_provider_details(),
        "novelai_text_in_use": novelai_text_in_use(),
        "novelai_text_blocked_modes": novelai_text_blocked_modes(),
        "novelai_main_text_limited": novelai_main_text_limited(),
        "novelai_aux_text_limited": novelai_aux_text_limited(),
        "nanogpt_in_use": nanogpt_in_use(),
        "nanogpt_image_in_use": nanogpt_image_in_use(),
        "nanogpt_text_in_use": nanogpt_text_in_use(),
        "nanogpt_configured": nanogpt_text_configured(),
        "image_edit_supported": image_edit_supported(),
        **real_world_configuration(),
    }


@router.get("/user", response_model=UserSettingsResponse)
async def get_user_settings() -> UserSettingsResponse:
    settings = await settings_service.get_user_settings()
    return UserSettingsResponse(**settings, **_read_only_fields())


@router.put("/user", response_model=UserSettingsResponse)
async def update_user_settings(
    request: UserSettingsUpdateRequest,
) -> UserSettingsResponse:
    try:
        updated = await settings_service.update_user_settings(
            nsfw_mode=request.nsfw_mode,
            difficulty=request.difficulty,
            bloom_calc_method=request.bloom_calc_method,
            feeling_mode=request.feeling_mode,
            gender_congruence_llm_enabled=request.gender_congruence_llm_enabled,
            language=request.language,
            novelai_text_model=request.novelai_text_model,
            novelai_image_model=request.novelai_image_model,
            novelai_curated_image_model=request.novelai_curated_image_model,
            tts_enabled=request.tts_enabled,
            tts_use_gpu=request.tts_use_gpu,
            tts_engine_dir=request.tts_engine_dir,
            tts_engine_port=request.tts_engine_port,
            tts_model_dir=request.tts_model_dir,
            tts_speaker_id=request.tts_speaker_id,
            tts_style_id=request.tts_style_id,
            tts_output_format=request.tts_output_format,
            history_lookback_count=request.history_lookback_count,
            novelai_auto_generation=request.novelai_auto_generation,
            aux_text_provider=request.aux_text_provider,
            lmstudio_mode=request.lmstudio_mode,
            lmstudio_base_url=request.lmstudio_base_url,
            lmstudio_model=request.lmstudio_model,
            lmstudio_api_key=request.lmstudio_api_key,
            nanogpt_text_model=request.nanogpt_text_model,
            nanogpt_image_model=request.nanogpt_image_model,
        )
        return UserSettingsResponse(**updated, **_read_only_fields())
    except (LMStudioConfigError, NanoGPTModelError) as exc:
        # 画面が文言を選べるよう、理由のコードを付けて返す
        raise HTTPException(
            status_code=400, detail={"message": str(exc), "code": exc.code}
        ) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ── Self-profile endpoints (US6 T032) ──


@router.post("/self-profile/generate")
async def generate_self_profile(request: SelfProfileGenerateRequest) -> dict:
    """Generate a SelfProfile from free-form text via LLM."""
    if not request.input_text or not request.input_text.strip():
        raise HTTPException(status_code=400, detail="input_text is required")
    try:
        profile = await settings_service.generate_self_profile(request.input_text)
        return profile
    except (ValueError, Exception) as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.put("/self-profile")
async def save_self_profile(request: SelfProfileSaveRequest) -> dict:
    """Save the user's self-profile."""
    profile = request.model_dump()
    saved = await settings_service.save_self_profile(profile)
    return saved


@router.get("/self-profile")
async def get_self_profile() -> dict:
    """Retrieve the user's self-profile, or empty dict if not set."""
    profile = await settings_service.get_self_profile()
    return profile or {}
