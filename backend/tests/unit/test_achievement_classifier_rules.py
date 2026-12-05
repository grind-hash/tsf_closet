"""実績の分類を規則で行う経路(分類が制限つきで NovelAI の文章 API へ向かう構成)のテスト。"""

from __future__ import annotations

import pytest

from gateway.services import novelai_generation_guard as guard
from gateway.services import providers
from gateway.services.achievement_classifier import classify_for_achievement_by_rule
from gateway.services.aux_text_routing import set_aux_text_provider


@pytest.mark.parametrize(
    ("query", "gender", "categories"),
    [
        ("女性用の服に着替える", "man", ["CROSS_DRESS"]),
        ("メイド服を着る", "man", ["CROSS_DRESS"]),
        ("メイド服を着る", "woman", []),
        ("学ランを着る", "woman", ["CROSS_DRESS"]),
        ("普通の服に着替える", "man", []),
        ("Tシャツに着替える", "man", []),
        ("女体化する", "man", ["GENDER_CHANGE"]),
        ("女体化してメイド服を着る", "man", ["CROSS_DRESS", "GENDER_CHANGE"]),
        (
            "女体化して周囲に女性として認識される",
            "man",
            ["GENDER_CHANGE", "REALITY_ALTER"],
        ),
        # 人を指す「女の子」は服の語として数えない
        ("みんなが彼を最初から女の子だと思っている", "man", ["REALITY_ALTER"]),
        ("女の子の服を着る", "man", ["CROSS_DRESS"]),
        ("魔法少女の衣装", "man", ["CROSS_DRESS"]),
        ("", "man", []),
    ],
)
def test_rule_classification(query: str, gender: str, categories: list[str]) -> None:
    assert classify_for_achievement_by_rule(query, gender) == categories


@pytest.mark.usefixtures("previous_behavior_available")
def test_judge_limit_follows_where_the_judge_text_goes(monkeypatch) -> None:
    settings = providers.settings
    monkeypatch.setattr(settings, "openrouter_api_key", "sk-test")
    monkeypatch.delenv("LITELLM_BASE_URL", raising=False)
    try:
        # 画像が NovelAI: 文章のプロバイダーが別でも、判定は NovelAI の文章 API を使う
        monkeypatch.setattr(settings, "image_provider", "novelai")
        monkeypatch.setattr(settings, "feeling_provider", "openrouter")
        assert providers.novelai_judge_text_limited() is True
        # 補助を別のプロバイダーへ移せば、判定はそちらへ送られる
        set_aux_text_provider("openrouter")
        assert providers.novelai_judge_text_limited() is False
        set_aux_text_provider(None)
        # 「以前の動き」ON では制限しない
        guard.set_novelai_auto_generation(True)
        assert providers.novelai_judge_text_limited() is False
        guard.set_novelai_auto_generation(False)
        # 画像も文章も NovelAI 以外なら、NovelAI へは向かわない
        monkeypatch.setattr(settings, "image_provider", "selfhost")
        assert providers.novelai_judge_text_limited() is False
        # 画像が別で文章が NovelAI なら、判定は NovelAI の文章 API を使う
        monkeypatch.setattr(settings, "feeling_provider", "novelai")
        assert providers.novelai_judge_text_limited() is True
    finally:
        set_aux_text_provider(None)
        guard.set_novelai_auto_generation(False)
