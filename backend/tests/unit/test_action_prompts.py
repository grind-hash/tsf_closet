"""Unit tests for action prompt generation (US4).

Covers build_action_prompt with various bloom levels, NSFW mode,
personality injection, and recent actions handling.
Also covers scene-change image prompt helpers (T017-T020).
"""

import pytest

from gateway.services.action_prompts import (
    ACTION_IMAGE_EDIT_SYSTEM_PROMPT,
    ACTION_IMAGE_EDIT_SYSTEM_PROMPT_NOVELAI,
    ACTION_IMAGE_EDIT_SYSTEM_PROMPT_NOVELAI_NSFW,
    ACTION_IMAGE_EDIT_SYSTEM_PROMPT_NSFW,
    ACTION_NOVELAI_PROMPT_GENERATION_SYSTEM,
    ACTION_NOVELAI_PROMPT_GENERATION_SYSTEM_NSFW,
    build_action_image_edit_prompt,
    build_action_prompt,
    get_action_image_edit_system_prompt,
    get_action_novelai_prompt_generation_system,
)


def test_basic_action_prompt_returns_tuple() -> None:
    system, user = build_action_prompt(
        instruction="go to the cafe",
        current_description="wearing a maid outfit",
    )
    assert isinstance(system, str)
    assert isinstance(user, str)
    assert len(system) > 0
    assert len(user) > 0


def test_action_prompt_includes_instruction() -> None:
    _, user = build_action_prompt(
        instruction="go shopping",
        current_description="casual dress",
    )
    assert "go shopping" in user


def test_action_prompt_includes_pronoun() -> None:
    _, user = build_action_prompt(
        instruction="walk",
        current_description="uniform",
        pronoun="あたし",
    )
    assert "あたし" in user


@pytest.mark.parametrize(
    ("bloom", "expected_fragment"),
    [
        (10, "confused"),
        (30, "wavering"),
        (60, "accepted"),
        (80, "embraces"),
    ],
)
def test_action_prompt_bloom_stages(bloom: int, expected_fragment: str) -> None:
    system, _ = build_action_prompt(
        instruction="go out",
        current_description="dress",
        bloom=bloom,
        transformation_count=1,
    )
    assert expected_fragment in system


def test_action_prompt_nsfw_mode() -> None:
    system, _ = build_action_prompt(
        instruction="go to beach",
        current_description="bikini",
        nsfw_mode=True,
        transformation_count=1,
    )
    assert "官能" in system
    assert "変身した姿" in system


def test_action_prompt_personality_injection() -> None:
    system, user = build_action_prompt(
        instruction="cafe",
        current_description="maid outfit",
        personality="明るくて元気",
        transformation_count=1,
    )
    assert "明るくて元気" in system
    assert "明るくて元気" in user


def test_action_prompt_description_in_system() -> None:
    system, _ = build_action_prompt(
        instruction="walk",
        current_description="dress",
        personality="cold and calm",
        description="A silver-haired elf",
        transformation_count=1,
    )
    assert "A silver-haired elf" in system


def test_action_prompt_recent_actions() -> None:
    _, user = build_action_prompt(
        instruction="go to park",
        current_description="dress",
        recent_actions=["went to cafe", "visited store"],
        transformation_count=1,
    )
    assert "went to cafe" in user
    assert "visited store" in user


def test_action_prompt_recent_actions_truncated_to_five() -> None:
    """spec 004 (US4): lookback_count=5 で末尾 5 件のみ含むこと。"""
    actions = [f"action_{i}" for i in range(10)]
    _, user = build_action_prompt(
        instruction="next",
        current_description="outfit",
        recent_actions=actions,
        transformation_count=1,
        lookback_count=5,
    )
    # Should only include last 5
    assert "action_5" in user
    assert "action_9" in user
    assert "action_0" not in user


def test_action_prompt_recent_actions_default_lookback_fifteen() -> None:
    """spec 004 (US4): lookback_count 未指定時はデフォルト 15 件まで含む。"""
    actions = [f"act_{i}" for i in range(20)]
    _, user = build_action_prompt(
        instruction="next",
        current_description="outfit",
        recent_actions=actions,
        transformation_count=1,
    )
    # Default lookback = HISTORY_LOOKBACK_DEFAULT (15)
    assert "act_5" in user  # 末尾 15 件に含まれる
    assert "act_19" in user
    assert "act_4" not in user  # 範囲外


def test_action_prompt_recent_actions_capped_by_characters() -> None:
    """件数の範囲内でも、履歴の欄が文字数の上限を超えたら古い方から落とす。"""
    # 1 行 1414 字。上限 6000 字には新しい 4 行(5659 字)まで入る
    actions = [("action", f"act_{i:02d} " + "あ" * 1400) for i in range(10)]
    _, user = build_action_prompt(
        instruction="next",
        current_description="outfit",
        recent_actions=actions,
        transformation_count=1,
        lookback_count=10,
    )
    assert "act_09" in user
    assert "act_06" in user
    assert "act_05" not in user


def test_action_prompt_empty_description_fallback() -> None:
    _, user = build_action_prompt(
        instruction="walk",
        current_description="",
        transformation_count=1,
    )
    # Fallback to "不明"
    assert "不明" in user


# ── Pre-transformation (transformation_count == 0) tests ──


def test_pre_transform_action_no_transformation_reference() -> None:
    """transformation_count==0 should produce a daily-life prompt with no TSF."""
    system, user = build_action_prompt(
        instruction="カフェに行く",
        current_description="",
        transformation_count=0,
    )
    assert "まだ変身していない" in system or "まだ変身して" in system
    assert "変身した姿" not in system
    assert "普段の姿" in user or "何の変身も起きて" in user
    # The bloom-based stage description should NOT appear
    assert "confused" not in system
    assert "wavering" not in system


def test_pre_transform_action_nsfw_mode() -> None:
    system, _ = build_action_prompt(
        instruction="カフェに行く",
        current_description="",
        nsfw_mode=True,
        transformation_count=0,
    )
    assert "官能" in system
    assert "まだ変身して" in system


def test_pre_transform_action_user_prompt_no_outfit() -> None:
    """Pre-transform user prompt should not include outfit/description section."""
    _, user = build_action_prompt(
        instruction="散歩する",
        current_description="maid outfit",
        transformation_count=0,
    )
    # current_description should NOT appear in pre-transform user prompt
    assert "maid outfit" not in user
    assert "散歩する" in user


def test_post_transform_action_includes_description() -> None:
    """transformation_count>=1 should include outfit description as before."""
    system, user = build_action_prompt(
        instruction="カフェに行く",
        current_description="メイド服を着た少女",
        bloom=10,
        transformation_count=1,
    )
    assert "メイド服を着た少女" in user
    assert "confused" in system  # bloom < 25


def test_pre_transform_with_personality() -> None:
    system, user = build_action_prompt(
        instruction="カフェに行く",
        current_description="",
        personality="明るくて元気",
        transformation_count=0,
    )
    assert "明るくて元気" in system
    assert "明るくて元気" in user


# ── T017: get_action_image_edit_system_prompt tests ──


@pytest.mark.parametrize(
    ("provider", "nsfw", "expected_template"),
    [
        ("novelai", False, ACTION_IMAGE_EDIT_SYSTEM_PROMPT_NOVELAI),
        ("novelai", True, ACTION_IMAGE_EDIT_SYSTEM_PROMPT_NOVELAI_NSFW),
        ("qwen", False, ACTION_IMAGE_EDIT_SYSTEM_PROMPT),
        ("qwen", True, ACTION_IMAGE_EDIT_SYSTEM_PROMPT_NSFW),
    ],
)
def test_get_action_image_edit_system_prompt_variants(
    provider: str, nsfw: bool, expected_template: str
) -> None:
    result = get_action_image_edit_system_prompt(
        image_provider=provider, nsfw_mode=nsfw
    )
    assert result == expected_template


def test_get_action_image_edit_system_prompt_default_provider() -> None:
    """Default provider (no arg) should return Qwen SFW template."""
    result = get_action_image_edit_system_prompt()
    assert result == ACTION_IMAGE_EDIT_SYSTEM_PROMPT


def test_get_action_image_edit_system_prompt_unknown_provider_returns_qwen() -> None:
    """Unknown provider should fall back to Qwen template."""
    result = get_action_image_edit_system_prompt(image_provider="openrouter")
    assert result == ACTION_IMAGE_EDIT_SYSTEM_PROMPT


# ── T018: build_action_image_edit_prompt tests ──


def test_build_action_image_edit_prompt_includes_instruction() -> None:
    result = build_action_image_edit_prompt(
        instruction="go to the cafe",
        current_description="wearing a maid outfit",
    )
    assert "go to the cafe" in result


def test_build_action_image_edit_prompt_includes_description() -> None:
    result = build_action_image_edit_prompt(
        instruction="walk in the park",
        current_description="character in school uniform",
    )
    assert "character in school uniform" in result


def test_build_action_image_edit_prompt_preserves_person() -> None:
    """The prompt must instruct to keep the person unchanged."""
    result = build_action_image_edit_prompt(
        instruction="beach",
        current_description="dress",
    )
    assert "keep the person" in result.lower() or "Keep the person" in result


# ── T019: get_action_novelai_prompt_generation_system tests ──


def test_get_action_novelai_prompt_generation_system_sfw() -> None:
    # 7f9c9bb でシーン変更特化から ACTION 指示全般のプロンプトへ書き換えられた
    result = get_action_novelai_prompt_generation_system(nsfw_mode=False)
    assert "ACTION instructions" in result
    assert "Adult content" not in result


def test_get_action_novelai_prompt_generation_system_nsfw() -> None:
    result = get_action_novelai_prompt_generation_system(nsfw_mode=True)
    assert "Adult content" in result or "NSFW" in result


def test_get_action_novelai_prompt_generation_system_language_en() -> None:
    result = get_action_novelai_prompt_generation_system(nsfw_mode=False, language="en")
    assert "English" in result


def test_get_action_novelai_prompt_generation_system_language_ja() -> None:
    result = get_action_novelai_prompt_generation_system(nsfw_mode=False, language="ja")
    assert "Japanese" in result


# ── T020: Character preservation constraint verification ──


@pytest.mark.parametrize(
    "template",
    [
        ACTION_IMAGE_EDIT_SYSTEM_PROMPT,
        ACTION_IMAGE_EDIT_SYSTEM_PROMPT_NSFW,
        ACTION_IMAGE_EDIT_SYSTEM_PROMPT_NOVELAI,
        ACTION_IMAGE_EDIT_SYSTEM_PROMPT_NOVELAI_NSFW,
    ],
    ids=["qwen_sfw", "qwen_nsfw", "novelai_sfw", "novelai_nsfw"],
)
def test_image_edit_templates_preserve_person(template: str) -> None:
    """All image edit templates must contain a person-preservation constraint."""
    lower = template.lower()
    assert any(
        phrase in lower
        for phrase in [
            "keep the person exactly",
            "character must remain exactly",
            "keep all character",
        ]
    ), f"Template missing person-preservation constraint: {template[:80]}..."


@pytest.mark.parametrize(
    "template",
    [
        ACTION_NOVELAI_PROMPT_GENERATION_SYSTEM,
        ACTION_NOVELAI_PROMPT_GENERATION_SYSTEM_NSFW,
    ],
    ids=["glm_sfw", "glm_nsfw"],
)
def test_novelai_tag_gen_templates_preserve_character(template: str) -> None:
    """All NovelAI tag generation templates must contain character preservation."""
    lower = template.lower()
    assert any(
        phrase in lower
        for phrase in [
            "character preservation",
            "character appearance tags",
            "copy all character",
        ]
    ), f"Template missing character-preservation constraint: {template[:80]}..."


def test_build_action_image_edit_prompt_has_background_change_instruction() -> None:
    """The user prompt must instruct to change background/environment."""
    result = build_action_image_edit_prompt(
        instruction="go shopping",
        current_description="maid outfit",
    )
    lower = result.lower()
    assert "background" in lower or "environment" in lower


# ── Gender parameter tests ──


def test_action_prompt_default_gender_man() -> None:
    """Default gender should produce male label in user prompt."""
    _, user = build_action_prompt(
        instruction="walk",
        current_description="casual outfit",
        transformation_count=1,
    )
    assert "男性" in user


def test_action_prompt_gender_woman() -> None:
    """Passing gender='woman' should produce female label in user prompt."""
    _, user = build_action_prompt(
        instruction="walk",
        current_description="casual outfit",
        gender="woman",
        transformation_count=1,
    )
    assert "女性" in user


def test_pre_transform_action_gender_included() -> None:
    """Pre-transform prompt should include gender info."""
    _, user = build_action_prompt(
        instruction="walk",
        current_description="",
        gender="man",
        transformation_count=0,
    )
    assert "男性" in user


def test_pre_transform_action_gender_woman() -> None:
    """Pre-transform prompt should include female gender when specified."""
    _, user = build_action_prompt(
        instruction="walk",
        current_description="",
        gender="woman",
        transformation_count=0,
    )
    assert "女性" in user


@pytest.mark.parametrize(
    "prompt",
    [
        ACTION_IMAGE_EDIT_SYSTEM_PROMPT_NOVELAI_NSFW,
        ACTION_IMAGE_EDIT_SYSTEM_PROMPT_NSFW,
        ACTION_NOVELAI_PROMPT_GENERATION_SYSTEM_NSFW,
    ],
)
def test_nsfw_action_image_prompts_keep_everyone_adult(prompt: str) -> None:
    # サロンの過激施術の体験の場面もこの経路で描く
    assert "Everyone depicted is an adult (18 or older)" in prompt


def test_multi_person_action_tags_start_with_each_sex_token() -> None:
    # サロンの体験の場面で、男性の体の主人公が相手の女性に引きずられて女性に描かれないように
    prompt = get_action_novelai_prompt_generation_system(
        nsfw_mode=True, enable_multiple_people=True
    )
    assert "start with that person's own sex token (1girl or 1boy)" in prompt
    assert "keep 1boy for a male main character" in prompt
