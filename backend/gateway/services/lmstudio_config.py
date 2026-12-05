"""LM Studio のつなぎ先の設定(実行時の値と、URL の検査)。

URL・モデル・トークンは設定画面で入力し users に保存する(トークンは暗号化して保存する。
secret_box を参照)。文章生成の呼び出しは DB を読めないため、起動時と保存時に
set_lmstudio_config でここへ写し、呼ぶたびにここから読む。
ほかのサービスに依存しない(providers・settings_service・クライアントから読まれる)。
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from urllib.parse import urlsplit

from ..consts.lmstudio import (
    LMSTUDIO_LOCAL_BASE_URL,
    LMSTUDIO_MODE_LOCAL,
    LMSTUDIO_MODE_REMOTE,
    LMSTUDIO_MODES,
)
from ..settings.config import settings

# 配布用の設定ファイルの雛形に入っている、未記入を表す値
_API_KEY_PLACEHOLDER = "your_api_key_here"

# LAN 内の名前として受け付ける末尾
_LOCAL_NAME_SUFFIXES = (".local", ".lan", ".internal", ".home.arpa")
# 共有アドレス空間(一部の VPN が端末に割り当てる)。is_private には含まれない
_SHARED_ADDRESS_SPACE = ipaddress.ip_network("100.64.0.0/10")
_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


class LMStudioConfigError(ValueError):
    """設定値を受け付けられない。code は画面の文言を選ぶためのもの。"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class LMStudioConfig:
    """設定画面で決めた値。base_url は「LAN 内の別の PC」のときのつなぎ先。"""

    mode: str = LMSTUDIO_MODE_LOCAL
    base_url: str = ""
    model: str = ""
    api_key: str = ""


_config = LMStudioConfig()
# 成人向けの設定(NSFW モード)。つなぎ先とは別に持つ(つなぎ先の保存で変わらないように)
_adult_content = False
# 成人向けの文を足す生成の中にいるか(lmstudio_adult_note_scope)
_adult_note_scope: ContextVar[bool] = ContextVar(
    "lmstudio_adult_note_scope", default=False
)


def normalize_lmstudio_mode(value: object) -> str:
    """保存値を場所に正規化する。選べる値でなければ「この PC」。"""
    text = str(value or "").strip().lower()
    return text if text in LMSTUDIO_MODES else LMSTUDIO_MODE_LOCAL


def set_lmstudio_config(
    *,
    mode: object = None,
    base_url: object = None,
    model: object = None,
    api_key: object = None,
) -> None:
    """設定画面の値を反映する(起動時と保存時)。"""
    global _config
    _config = LMStudioConfig(
        mode=normalize_lmstudio_mode(mode),
        base_url=str(base_url or "").strip(),
        model=str(model or "").strip(),
        api_key=str(api_key or "").strip(),
    )


def lmstudio_config() -> LMStudioConfig:
    return _config


def set_lmstudio_adult_content(enabled: object) -> None:
    """成人向けの設定(NSFW モード)を反映する(起動時と保存時)。"""
    global _adult_content
    _adult_content = bool(enabled)


def lmstudio_adult_content() -> bool:
    """成人向けの設定が ON か。"""
    return _adult_content


@contextmanager
def lmstudio_adult_note_scope() -> Iterator[None]:
    """この中で LM Studio へ送る指示に、成人向けの文を足す(設定が ON のときだけ)。

    画像用のタグへ変換する生成を囲む。ほかの送り先へ送る指示は変わらない。
    """
    token = _adult_note_scope.set(True)
    try:
        yield
    finally:
        _adult_note_scope.reset(token)


def lmstudio_adult_note_wanted() -> bool:
    """いまの生成に成人向けの文を足すか(設定が ON で、スコープの中)。"""
    return _adult_content and _adult_note_scope.get()


def lmstudio_base_url() -> str:
    """いまのつなぎ先。「LAN 内の別の PC」で URL が未入力なら空文字。"""
    if _config.mode == LMSTUDIO_MODE_REMOTE:
        return _config.base_url
    return LMSTUDIO_LOCAL_BASE_URL


def _env_api_key() -> str:
    key = str(settings.lmstudio_api_key or "").strip()
    return "" if key == _API_KEY_PLACEHOLDER else key


def lmstudio_api_key() -> str:
    """送るトークン。設定画面の値が優先で、無ければ環境変数 LMSTUDIO_API_KEY。"""
    return _config.api_key or _env_api_key()


def lmstudio_api_key_source() -> str:
    """トークンの出どころ("settings" / "env" / "none")。"""
    if _config.api_key:
        return "settings"
    return "env" if _env_api_key() else "none"


def lmstudio_text_configured() -> bool:
    """文章生成に使える設定がそろっているか(つなぎ先と、準備で決めたモデル)。"""
    return bool(lmstudio_base_url() and _config.model)


def _invalid(message: str) -> LMStudioConfigError:
    return LMStudioConfigError("lmstudio_url_invalid", message)


def _check_host(host: str) -> None:
    """同じ PC か LAN 内を指すホストだけを受け付ける。

    名前は解決しない(名前の形だけで判断する)。プロンプトをインターネット上の
    サーバーへ誤って送らないための入力の検査で、名前解決のすり替えまでは防がない。
    """
    if "%" in host:
        raise _invalid("LM Studio URL must not contain an IPv6 zone id.")
    try:
        address: ipaddress.IPv4Address | ipaddress.IPv6Address | None = (
            ipaddress.ip_address(host)
        )
    except ValueError:
        address = None

    if address is not None:
        mapped = getattr(address, "ipv4_mapped", None)
        if mapped is not None:
            address = mapped
        if address.is_unspecified:
            raise LMStudioConfigError(
                "lmstudio_url_unspecified",
                "0.0.0.0 is a listen address. Use localhost or the PC's IP address.",
            )
        if (
            address.is_loopback
            or address.is_private
            or address.is_link_local
            or (
                isinstance(address, ipaddress.IPv4Address)
                and address in _SHARED_ADDRESS_SPACE
            )
        ):
            return
        raise LMStudioConfigError(
            "lmstudio_url_not_local",
            "LM Studio URL must point to this PC or a PC on the local network.",
        )

    if host == "localhost":
        return
    labels = host.split(".")
    if not all(_HOST_LABEL.fullmatch(label) for label in labels):
        raise _invalid("LM Studio URL has an invalid host name.")
    if len(labels) == 1:
        # 数字だけ・16 進の表記は IP アドレスとして解釈されるため、名前として扱わない
        if host.isdigit() or host.startswith("0x"):
            raise _invalid("LM Studio URL has an invalid host name.")
        return
    if host.endswith(_LOCAL_NAME_SUFFIXES):
        return
    raise LMStudioConfigError(
        "lmstudio_url_not_local",
        "LM Studio URL must point to this PC or a PC on the local network.",
    )


def normalize_lmstudio_base_url(value: object) -> str:
    """入力された URL を検査し、保存する形(スキーム + ホスト + ポート)にする。

    空は空のまま返す。スキームが無ければ http:// を補い、末尾の / と /v1 は除く。
    受け付けられないときは LMStudioConfigError。
    """
    text = str(value or "").strip()
    if not text:
        return ""
    if "://" not in text:
        text = f"http://{text}"
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError as exc:
        raise _invalid("LM Studio URL is not a valid URL.") from exc
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise _invalid("LM Studio URL must start with http:// or https://.")
    if parts.username or parts.password or parts.query or parts.fragment:
        raise _invalid("LM Studio URL must not contain credentials or a query.")
    if parts.path.rstrip("/") not in ("", "/v1"):
        raise _invalid("LM Studio URL must not contain a path.")

    host = parts.hostname.lower().rstrip(".")
    _check_host(host)
    netloc = f"[{host}]" if ":" in host else host
    if port is not None:
        netloc = f"{netloc}:{port}"
    return f"{parts.scheme}://{netloc}"
