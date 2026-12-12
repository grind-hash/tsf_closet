"""設定ファイルの API キーの読み取り(雛形のままの値を未設定として扱う)のテスト。"""

from __future__ import annotations

import pytest

from gateway.settings.config import API_KEY_PLACEHOLDER, api_key_from_env

_ENV_NAME = "TSF_TEST_API_KEY"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (API_KEY_PLACEHOLDER, ""),
        (f"  {API_KEY_PLACEHOLDER}  ", ""),
        ("", ""),
        ("   ", ""),
        ("pst-abc123", "pst-abc123"),
        ("  pst-abc123  ", "pst-abc123"),
    ],
)
def test_api_key_from_env(
    monkeypatch: pytest.MonkeyPatch, value: str, expected: str
) -> None:
    monkeypatch.setenv(_ENV_NAME, value)
    assert api_key_from_env(_ENV_NAME) == expected


def test_api_key_from_env_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(_ENV_NAME, raising=False)
    assert api_key_from_env(_ENV_NAME) == ""
