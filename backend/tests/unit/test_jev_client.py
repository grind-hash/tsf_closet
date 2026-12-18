"""services/jev_client.py: Jev (構造化判定モデル) の呼び出しと応答のパース。"""

from __future__ import annotations

import json

import httpx
import pytest

from gateway.services import jev_client as svc
from gateway.services import nanogpt_client, nanogpt_usage
from gateway.services.jev_client import (
    JEV_OPENROUTER_URL,
    JEV_TYPESAFE_URL,
    JevClient,
    JevClientError,
    ask,
    choice,
    jev_model_for,
    jev_use_enabled,
    noul,
    score,
)
from gateway.services.providers import DecisionTransport
from gateway.settings.config import settings

_REAL_ASYNC_CLIENT = httpx.AsyncClient

QUESTIONS = {
    "is_true": noul("Is it true?", true="yes", false="no"),
    "pick": choice("Which one?", {"a": "first", "b": "second"}),
    "level": score("How much?", ["low", "mid", "high"]),
}

_DEFAULT_RESPONSE = {
    "model": "typesafe/jev-1.13",
    "answers": {
        "is_true": {"type": "noul", "noul": 0.82},
        "pick": {
            "type": "choice",
            "choice": "a",
            "probabilities": {"a": 0.7, "b": 0.3},
            "confidence": 0.85,
        },
        "level": {
            "type": "score",
            "score": 1.5,
            "legend": ["low", "mid", "high"],
            "probabilities": [0.1, 0.6, 0.3],
            "confidence": 0.75,
        },
    },
    "usage": {"input_tokens": 1000, "output_tokens": 0, "cost": 0.000042},
}


def _configure(
    monkeypatch,
    *,
    provider: str = "openrouter",
    openrouter_key: str = "sk-openrouter",
    typesafe_key: str = "ts-key",
    model: str = "",
) -> None:
    monkeypatch.setattr(settings, "jev_provider", provider)
    monkeypatch.setattr(settings, "openrouter_api_key", openrouter_key)
    monkeypatch.setattr(settings, "typesafe_api_key", typesafe_key)
    monkeypatch.setattr(settings, "jev_model", model)
    monkeypatch.setattr(settings, "jev_timeout", 5.0)
    monkeypatch.setattr(settings, "jev_input_price_usd_per_mtok", 0.042)
    monkeypatch.setattr(settings, "jev_min_confidence", 0.5)


def _mock_http(
    monkeypatch,
    *,
    status: int = 200,
    payload: dict | None = None,
    statuses: list[int] | None = None,
) -> list[httpx.Request]:
    requests: list[httpx.Request] = []
    remaining = list(statuses or [])

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        code = remaining.pop(0) if remaining else status
        if code != 200:
            return httpx.Response(code, json={"error": "nope"}, request=request)
        return httpx.Response(
            200,
            json=payload if payload is not None else _DEFAULT_RESPONSE,
            request=request,
        )

    def factory(*args, **kwargs):
        return _REAL_ASYNC_CLIENT(transport=httpx.MockTransport(handler))

    monkeypatch.setattr(httpx, "AsyncClient", factory)
    return requests


async def test_openrouter_transport_posts_decisions_endpoint(monkeypatch) -> None:
    _configure(monkeypatch)
    requests = _mock_http(monkeypatch)

    decision = await JevClient().decide(state={"x": 1}, questions=QUESTIONS)

    assert len(requests) == 1
    request = requests[0]
    assert str(request.url) == JEV_OPENROUTER_URL
    assert request.headers["Authorization"] == "Bearer sk-openrouter"
    sent = json.loads(request.content)
    # body は {model, state, questions} だけ
    assert set(sent) == {"model", "state", "questions"}
    assert sent["model"] == "typesafe/jev-1.13"
    assert decision.transport is DecisionTransport.OPENROUTER


async def test_typesafe_transport_uses_its_own_url_key_and_model(monkeypatch) -> None:
    _configure(monkeypatch, provider="typesafe")
    payload = dict(_DEFAULT_RESPONSE)
    payload["usage"] = {"input_tokens": 2000, "output_tokens": 0}
    requests = _mock_http(monkeypatch, payload=payload)

    decision = await JevClient().decide(state="hello", questions=QUESTIONS)

    request = requests[0]
    assert str(request.url) == JEV_TYPESAFE_URL
    assert request.headers["Authorization"] == "Bearer ts-key"
    assert "X-Title" not in request.headers
    # 料金が返らないので公表単価から推定する
    assert decision.cost_estimated is True
    assert decision.cost_usd == pytest.approx(2000 * 0.042 / 1_000_000)


async def test_openrouter_cost_comes_from_the_response(monkeypatch) -> None:
    _configure(monkeypatch)
    _mock_http(monkeypatch)

    decision = await JevClient().decide(state={}, questions=QUESTIONS)

    assert decision.cost_estimated is False
    assert decision.cost_usd == pytest.approx(0.000042)
    assert decision.input_tokens == 1000


async def test_answers_are_parsed_by_kind(monkeypatch) -> None:
    _configure(monkeypatch)
    _mock_http(monkeypatch)

    decision = await JevClient().decide(state={}, questions=QUESTIONS)

    truth = decision.answer("is_true")
    assert truth is not None and truth.truth == pytest.approx(0.82)
    assert truth.is_true() is True
    assert truth.is_true(threshold=0.9) is False

    picked = decision.answer("pick")
    assert picked is not None and picked.option == "a"
    assert picked.picked(min_confidence=0.5) == "a"
    # confidence が足りなければ採用しない
    assert picked.picked(min_confidence=0.9) is None

    level = decision.answer("level")
    assert level is not None and level.position == 2
    assert level.legend == "high"
    assert level.probabilities == {"low": 0.1, "mid": 0.6, "high": 0.3}


async def test_field_name_variants_are_tolerated(monkeypatch) -> None:
    _configure(monkeypatch)
    _mock_http(
        monkeypatch,
        payload={
            "answers": {
                # noul の確率が分布としてだけ返る場合
                "is_true": {"probabilities": {"true": 0.4, "false": 0.6}},
                # choice の選択肢名が無く、分布から決める場合
                "pick": {"type": "choice", "probabilities": {"a": 0.2, "b": 0.8}},
                # score が value で返る場合
                "level": {"type": "score", "value": 0.2},
            },
            "usage": {"input_tokens": 10},
        },
    )

    decision = await JevClient().decide(state={}, questions=QUESTIONS)

    assert decision.answer("is_true").truth == pytest.approx(0.4)
    assert decision.answer("pick").option == "b"
    assert decision.answer("level").legend == "low"


async def test_rate_limit_is_retried_once(monkeypatch) -> None:
    _configure(monkeypatch)

    async def _no_sleep(_seconds: float) -> None:
        return None

    monkeypatch.setattr("gateway.services.http_client.asyncio.sleep", _no_sleep)
    requests = _mock_http(monkeypatch, statuses=[429, 200])

    decision = await JevClient().decide(state={}, questions=QUESTIONS)

    assert len(requests) == 2
    assert decision.answer("is_true") is not None


async def test_http_errors_and_bad_payloads_raise_jev_client_error(monkeypatch) -> None:
    _configure(monkeypatch)
    _mock_http(monkeypatch, status=500)
    with pytest.raises(JevClientError):
        await JevClient().decide(state={}, questions=QUESTIONS)

    _mock_http(monkeypatch, payload={"nothing": "here"})
    with pytest.raises(JevClientError):
        await JevClient().decide(state={}, questions=QUESTIONS)


async def test_disabled_provider_never_sends_a_request(monkeypatch) -> None:
    # キーはあるが JEV_PROVIDER=off。キーの存在は利用の根拠にしない
    _configure(monkeypatch, provider="off")
    requests = _mock_http(monkeypatch)

    with pytest.raises(JevClientError):
        await JevClient().decide(state={}, questions=QUESTIONS)
    assert requests == []

    # ask() は例外を投げずに None を返す
    assert await ask({}, QUESTIONS, what="test") is None
    assert requests == []


async def test_ask_swallows_failures_and_returns_none(monkeypatch) -> None:
    _configure(monkeypatch)
    _mock_http(monkeypatch, status=503)

    assert await ask({}, QUESTIONS, what="test") is None


async def test_model_follows_settings_then_transport_default(monkeypatch) -> None:
    _configure(monkeypatch, provider="typesafe")
    assert JevClient().model == "jev-latest"

    _configure(monkeypatch, provider="openrouter")
    assert JevClient().model == "typesafe/jev-1.13"

    _configure(monkeypatch, provider="openrouter", model="typesafe/jev-9.9")
    assert JevClient().model == "typesafe/jev-9.9"

    # NanoGPT の既定は Jev ではない(実機の比較で選んだ判断専用モデル)
    _configure(monkeypatch, provider="nanogpt")
    assert JevClient().model == "perplexity-ai/pplx-decider-v1.3"

    _configure(monkeypatch, provider="nanogpt", model="typesafe/jev-1.13")
    assert JevClient().model == "typesafe/jev-1.13"


def test_question_builders_shape(monkeypatch) -> None:
    assert svc.noul("q") == {"type": "noul", "instructions": "q"}
    assert svc.noul("q", true="t")["criteria"] == {"true": "t"}
    assert svc.choice("q", {"a": "x"})["criteria"] == {"a": "x"}
    assert svc.score("q", ["a", "b"])["criteria"] == ["a", "b"]


# --- NanoGPT 経由 ---

NANOGPT_URL = "https://nano.test/api/v1/decisions"

# NanoGPT の応答の形(実機 2026-12-18)。score の legend と probabilities は添字がキー
_NANOGPT_RESPONSE = {
    "id": "decision_test",
    "model": "typesafe/jev-1.13",
    "answers": {
        "is_true": {"type": "noul", "noul": 0.82},
        "pick": {
            "type": "choice",
            "choice": "a",
            "confidence": 0.85,
            "probabilities": {"a": 0.7, "b": 0.3},
        },
        "level": {
            "type": "score",
            "score": 1.5,
            "confidence": 0.75,
            "legend": {"0": "low", "1": "mid", "2": "high"},
            "probabilities": {"0": 0.1, "1": 0.6, "2": 0.3},
        },
    },
    "usage": {"input_tokens": 1000, "output_tokens": 8, "cost": 0},
}


def _configure_nanogpt(monkeypatch, *, key: str = "sk-nano", model: str = "") -> list:
    """NanoGPT 経由にそろえ、record_cost に渡った額を集めるリストを返す。"""
    _configure(monkeypatch, provider="nanogpt", model=model)
    monkeypatch.setattr(settings, "nanogpt_api_key", key)
    monkeypatch.setattr(settings, "nanogpt_base_url", "https://nano.test")

    async def _no_sleep(_seconds: float) -> None:
        return None

    monkeypatch.setattr(nanogpt_client.asyncio, "sleep", _no_sleep)
    recorded: list = []
    monkeypatch.setattr(svc, "record_cost", recorded.append)
    return recorded


async def test_nanogpt_transport_posts_decisions_with_the_nanogpt_key(
    monkeypatch,
) -> None:
    _configure_nanogpt(monkeypatch)
    requests = _mock_http(monkeypatch, payload=_NANOGPT_RESPONSE)

    decision = await JevClient().decide(state={"x": 1}, questions=QUESTIONS)

    assert len(requests) == 1
    request = requests[0]
    assert str(request.url) == NANOGPT_URL
    assert request.headers["Authorization"] == "Bearer sk-nano"
    assert "X-Title" not in request.headers
    sent = json.loads(request.content)
    # 実際の請求額を受け取るための include_usage だけを足す。
    # 従量課金へ切り替わる項目(provider・billing_mode)は送らない
    assert set(sent) == {"model", "state", "questions", "include_usage"}
    assert sent["include_usage"] is True
    assert sent["model"] == "perplexity-ai/pplx-decider-v1.3"
    assert sent["questions"] == QUESTIONS
    assert decision.transport is DecisionTransport.NANOGPT
    assert decision.input_tokens == 1000


async def test_nanogpt_usage_goes_to_the_nanogpt_ledger_not_the_turn_cost(
    monkeypatch,
) -> None:
    recorded = _configure_nanogpt(monkeypatch, model="typesafe/jev-1.13")
    _mock_http(monkeypatch, payload=_NANOGPT_RESPONSE)

    decision = await JevClient().decide(state={}, questions=QUESTIONS)

    # サブスクリプションの枠内は請求 0。ターンごとの料金には載せない
    assert recorded == []
    assert decision.cost_usd == 0
    assert decision.cost_estimated is False
    ledger = nanogpt_usage.ledger_snapshot()
    assert ledger["text_requests"] == 1
    assert ledger["charged_usd"] == 0
    # 参考額は入力トークン × 単価(Jev は 0.042 USD / 100 万トークン)
    assert ledger["reference_usd"] == pytest.approx(1000 * 0.042 / 1_000_000)


async def test_nanogpt_charge_is_kept_when_the_key_pays_per_request(
    monkeypatch,
) -> None:
    recorded = _configure_nanogpt(monkeypatch)
    payload = dict(_NANOGPT_RESPONSE)
    payload["usage"] = {"input_tokens": 1000, "output_tokens": 8, "cost": 0.000042}
    _mock_http(monkeypatch, payload=payload)

    decision = await JevClient().decide(state={}, questions=QUESTIONS)

    assert decision.cost_usd == pytest.approx(0.000042)
    assert nanogpt_usage.ledger_snapshot()["charged_usd"] == pytest.approx(0.000042)
    # 請求があっても、出すのは NanoGPT の利用状況の欄
    assert recorded == []


async def test_nanogpt_score_legend_and_probabilities_keyed_by_index(
    monkeypatch,
) -> None:
    _configure_nanogpt(monkeypatch)
    _mock_http(monkeypatch, payload=_NANOGPT_RESPONSE)

    decision = await JevClient().decide(state={}, questions=QUESTIONS)

    level = decision.answer("level")
    assert level is not None and level.position == 2
    assert level.legend == "high"
    assert level.probabilities == {"low": 0.1, "mid": 0.6, "high": 0.3}
    assert level.picked(min_confidence=0.5) == "high"
    # choice の確率は選択肢名のまま
    assert decision.answer("pick").probabilities == {"a": 0.7, "b": 0.3}


async def test_score_label_comes_from_the_question_when_criteria_are_objects(
    monkeypatch,
) -> None:
    # 基準が辞書のとき、応答の legend はモデルによって辞書・JSON 文字列・YAML 風の文字列で
    # 返る。ラベルは質問の summary から作る
    _configure_nanogpt(monkeypatch)
    questions = {
        "level": score(
            "How much?",
            [
                {"summary": "low", "signals": ["a"]},
                {"summary": "high", "signals": ["b"]},
            ],
        )
    }
    for legend in (
        {"0": {"summary": "low", "signals": ["a"]}, "1": {"signals": ["b"]}},
        {"0": '{"summary":"low","signals":["a"]}', "1": "summary: high"},
    ):
        _mock_http(
            monkeypatch,
            payload={
                "answers": {
                    "level": {
                        "type": "score",
                        "score": 0.9,
                        "confidence": 0.8,
                        "legend": legend,
                        "probabilities": {"0": 0.1, "1": 0.9},
                    }
                },
                "usage": {"input_tokens": 10, "cost": 0},
            },
        )

        decision = await JevClient().decide(state={}, questions=questions)

        level = decision.answer("level")
        assert level is not None and level.legend == "high"
        assert level.probabilities == {"low": 0.1, "high": 0.9}


async def test_response_legend_is_used_when_the_question_has_no_criteria(
    monkeypatch,
) -> None:
    _configure_nanogpt(monkeypatch)
    _mock_http(
        monkeypatch,
        payload={
            "answers": {
                "level": {
                    "type": "score",
                    "score": 1.2,
                    "legend": {"1": "mid", "0": "low", "2": "high"},
                }
            },
            "usage": {"input_tokens": 10, "cost": 0},
        },
    )

    decision = await JevClient().decide(
        state={}, questions={"level": {"type": "score", "instructions": "How much?"}}
    )

    assert decision.answer("level").legend == "mid"


async def test_refused_questions_are_left_unanswered(monkeypatch) -> None:
    _configure_nanogpt(monkeypatch)
    payload = dict(_NANOGPT_RESPONSE)
    payload["answers"] = {
        **_NANOGPT_RESPONSE["answers"],
        "is_true": {"type": "refusal"},
    }
    _mock_http(monkeypatch, payload=payload)

    decision = await JevClient().decide(state={}, questions=QUESTIONS)

    # 断られた質問は答えなし。ほかの質問の答えは使える
    assert decision.answer("is_true") is None
    assert decision.refused == ("is_true",)
    assert decision.answer("pick").option == "a"


async def test_nanogpt_rate_limit_is_retried_once_after_a_short_wait(
    monkeypatch,
) -> None:
    _configure_nanogpt(monkeypatch)
    requests = _mock_http(monkeypatch, payload=_NANOGPT_RESPONSE, statuses=[429, 200])

    decision = await JevClient().decide(state={}, questions=QUESTIONS)

    assert len(requests) == 2
    assert decision.answer("is_true") is not None


async def test_nanogpt_long_retry_after_fails_without_waiting(monkeypatch) -> None:
    # 判定は従来の経路へ倒せるので、長い Retry-After は待たない
    _configure_nanogpt(monkeypatch)
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            429, headers={"Retry-After": "10"}, json={"error": "slow down"}
        )

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda *args, **kwargs: _REAL_ASYNC_CLIENT(
            transport=httpx.MockTransport(handler)
        ),
    )

    with pytest.raises(JevClientError):
        await JevClient().decide(state={}, questions=QUESTIONS)
    assert len(requests) == 1


async def test_nanogpt_failures_never_reach_the_caller_of_ask(monkeypatch) -> None:
    _configure_nanogpt(monkeypatch)
    # 全問が断られると 400 (content_policy_violation)
    _mock_http(monkeypatch, status=400)
    assert await ask({}, QUESTIONS, what="test") is None

    # 一時的に使えないモデルは 503
    _mock_http(monkeypatch, status=503)
    assert await ask({}, QUESTIONS, what="test") is None
    assert nanogpt_usage.ledger_snapshot()["text_requests"] == 0


async def test_nanogpt_without_a_key_never_sends_a_request(monkeypatch) -> None:
    # 雛形のままのキーは未設定として扱う
    _configure_nanogpt(monkeypatch, key="your_api_key_here")
    requests = _mock_http(monkeypatch, payload=_NANOGPT_RESPONSE)

    with pytest.raises(JevClientError):
        await JevClient().decide(state={}, questions=QUESTIONS)
    assert await ask({}, QUESTIONS, what="test") is None
    assert requests == []


# --- 用途ごとのモデル (JEV_MODEL_<用途>) ---


def test_use_model_follows_use_setting_then_base_then_defaults(monkeypatch) -> None:
    # NanoGPT の既定は用途で分かれる。成人向けの文が入りうる用途は別のモデル
    _configure(monkeypatch, provider="nanogpt")
    assert jev_model_for("chat") == "perplexity-ai/pplx-decider-v1.3"
    assert jev_model_for("congruence") == "eu-jev/eu-jeff-1.0.0"
    assert jev_model_for("tags") == "eu-jev/eu-jeff-1.0.0"
    assert jev_model_for(None) == "perplexity-ai/pplx-decider-v1.3"

    # JEV_MODEL を指定すると、用途ごとの既定より優先して全用途に効く
    _configure(monkeypatch, provider="nanogpt", model="typesafe/jev-1.14")
    assert jev_model_for("chat") == "typesafe/jev-1.14"
    assert jev_model_for("tags") == "typesafe/jev-1.14"

    # 用途ごとの指定がいちばん強い
    monkeypatch.setattr(settings, "jev_model_tags", "liquid/d1")
    assert jev_model_for("tags") == "liquid/d1"
    assert jev_model_for("congruence") == "typesafe/jev-1.14"

    # ほかの経路は用途で既定を分けない
    _configure(monkeypatch, provider="openrouter")
    monkeypatch.setattr(settings, "jev_model_tags", "")
    assert jev_model_for("chat") == "typesafe/jev-1.13"
    assert jev_model_for("congruence") == "typesafe/jev-1.13"
    assert jev_model_for("tags") == "typesafe/jev-1.13"


def test_use_set_to_off_is_not_called(monkeypatch) -> None:
    _configure(monkeypatch, provider="openrouter")
    monkeypatch.setattr(settings, "jev_model_congruence", "OFF")

    assert jev_model_for("congruence") is None
    assert jev_use_enabled("congruence") is False
    assert jev_use_enabled("chat") is True
    assert jev_use_enabled("tags") is True

    # 経路そのものが無効なら、どの用途も呼ばない
    _configure(monkeypatch, provider="off")
    assert jev_use_enabled("chat") is False


async def test_ask_sends_the_model_chosen_for_the_use(monkeypatch) -> None:
    _configure_nanogpt(monkeypatch)
    requests = _mock_http(monkeypatch, payload=_NANOGPT_RESPONSE)

    assert await ask({}, QUESTIONS, what="test", use="chat") is not None
    assert await ask({}, QUESTIONS, what="test", use="tags") is not None
    assert await ask({}, QUESTIONS, what="test") is not None

    models = [json.loads(request.content)["model"] for request in requests]
    assert models == [
        "perplexity-ai/pplx-decider-v1.3",
        "eu-jev/eu-jeff-1.0.0",
        "perplexity-ai/pplx-decider-v1.3",
    ]


async def test_ask_for_a_use_set_to_off_sends_nothing(monkeypatch) -> None:
    _configure_nanogpt(monkeypatch)
    monkeypatch.setattr(settings, "jev_model_tags", "off")
    requests = _mock_http(monkeypatch, payload=_NANOGPT_RESPONSE)

    assert await ask({"x": 1}, QUESTIONS, what="test", use="tags") is None
    assert requests == []

    # 止めていない用途は今までどおり送る
    assert await ask({"x": 1}, QUESTIONS, what="test", use="chat") is not None
    assert len(requests) == 1
