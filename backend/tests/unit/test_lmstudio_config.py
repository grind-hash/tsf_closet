"""LM Studio のつなぎ先の設定(URL の検査・トークンの優先順・設定済みの判定)のテスト。"""

from __future__ import annotations

import pytest

from gateway.services import lmstudio_config as config
from gateway.services.lmstudio_config import (
    LMStudioConfigError,
    normalize_lmstudio_base_url,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("", ""),
        ("   ", ""),
        ("http://localhost:1234", "http://localhost:1234"),
        ("http://localhost:1234/", "http://localhost:1234"),
        ("http://localhost:1234/v1", "http://localhost:1234"),
        ("http://localhost:1234/v1/", "http://localhost:1234"),
        # スキームが無ければ http:// を補う
        ("192.168.11.112:1234", "http://192.168.11.112:1234"),
        ("HTTP://LocalHost:1234", "http://localhost:1234"),
        ("http://127.0.0.1:1234", "http://127.0.0.1:1234"),
        ("http://10.0.0.5:1234", "http://10.0.0.5:1234"),
        ("http://172.16.3.4:8080", "http://172.16.3.4:8080"),
        ("http://169.254.10.20:1234", "http://169.254.10.20:1234"),
        # 一部の VPN が端末に割り当てる共有アドレス空間
        ("http://100.100.1.2:1234", "http://100.100.1.2:1234"),
        ("http://[::1]:1234", "http://[::1]:1234"),
        ("http://[fd12:3456::1]:1234", "http://[fd12:3456::1]:1234"),
        ("https://gaming-pc:1234", "https://gaming-pc:1234"),
        ("http://gaming-pc.local:1234", "http://gaming-pc.local:1234"),
        ("http://nas.lan", "http://nas.lan"),
        ("http://host.docker.internal:1234", "http://host.docker.internal:1234"),
        ("http://router.home.arpa.:1234", "http://router.home.arpa:1234"),
    ],
)
def test_accepts_this_pc_and_lan_addresses(value: str, expected: str) -> None:
    assert normalize_lmstudio_base_url(value) == expected


@pytest.mark.parametrize(
    ("value", "code"),
    [
        ("http://8.8.8.8:1234", "lmstudio_url_not_local"),
        ("http://example.com:1234", "lmstudio_url_not_local"),
        ("https://api.example.org/v1", "lmstudio_url_not_local"),
        ("http://100.63.255.255:1234", "lmstudio_url_not_local"),
        ("http://[2001:4860:4860::8888]:1234", "lmstudio_url_not_local"),
        # 待ち受け用のアドレスはつなぎ先にできない
        ("http://0.0.0.0:1234", "lmstudio_url_unspecified"),
        ("http://[::]:1234", "lmstudio_url_unspecified"),
        ("ftp://localhost:1234", "lmstudio_url_invalid"),
        ("http://user:pass@localhost:1234", "lmstudio_url_invalid"),
        ("http://localhost:1234/api/v1", "lmstudio_url_invalid"),
        ("http://localhost:1234?x=1", "lmstudio_url_invalid"),
        ("http://localhost:1234/#frag", "lmstudio_url_invalid"),
        ("http://localhost:99999", "lmstudio_url_invalid"),
        ("http://:1234", "lmstudio_url_invalid"),
        # 数字だけ・16 進の表記は IP アドレスとして解釈される
        ("http://134744072:1234", "lmstudio_url_invalid"),
        ("http://0x08080808:1234", "lmstudio_url_invalid"),
        ("http://bad_host:1234", "lmstudio_url_invalid"),
        ("http://[fe80::1%25eth0]:1234", "lmstudio_url_invalid"),
    ],
)
def test_rejects_other_addresses_with_a_code(value: str, code: str) -> None:
    with pytest.raises(LMStudioConfigError) as raised:
        normalize_lmstudio_base_url(value)
    assert raised.value.code == code


def test_local_mode_uses_the_default_address_and_needs_a_model() -> None:
    config.set_lmstudio_config()
    assert config.lmstudio_config().mode == "local"
    assert config.lmstudio_base_url() == "http://127.0.0.1:1234"
    # 準備でモデルが決まるまでは設定済みにならない
    assert config.lmstudio_text_configured() is False

    config.set_lmstudio_config(mode="local", model="google/gemma-4-e4b")
    assert config.lmstudio_text_configured() is True


def test_remote_mode_needs_url_and_model() -> None:
    config.set_lmstudio_config(mode="remote", model="google/gemma-4-e4b")
    assert config.lmstudio_base_url() == ""
    assert config.lmstudio_text_configured() is False

    config.set_lmstudio_config(
        mode="remote", base_url="http://192.168.11.112:1234", model="m"
    )
    assert config.lmstudio_base_url() == "http://192.168.11.112:1234"
    assert config.lmstudio_text_configured() is True

    # 「この PC」に戻すと、保存してある URL は使わない
    config.set_lmstudio_config(
        mode="local", base_url="http://192.168.11.112:1234", model="m"
    )
    assert config.lmstudio_base_url() == "http://127.0.0.1:1234"


def test_unknown_mode_falls_back_to_local() -> None:
    config.set_lmstudio_config(mode="cloud")
    assert config.lmstudio_config().mode == "local"


def test_settings_token_wins_over_environment(monkeypatch) -> None:
    assert config.lmstudio_api_key() == ""
    assert config.lmstudio_api_key_source() == "none"

    monkeypatch.setattr(config.settings, "lmstudio_api_key", "sk-env")
    assert config.lmstudio_api_key() == "sk-env"
    assert config.lmstudio_api_key_source() == "env"

    config.set_lmstudio_config(api_key="sk-screen")
    assert config.lmstudio_api_key() == "sk-screen"
    assert config.lmstudio_api_key_source() == "settings"


def test_template_placeholder_is_not_a_token(monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "lmstudio_api_key", "your_api_key_here")
    assert config.lmstudio_api_key() == ""
    assert config.lmstudio_api_key_source() == "none"
