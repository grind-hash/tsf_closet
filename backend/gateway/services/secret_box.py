"""DB に保存する秘密の値(API トークンなど)の暗号化。

鍵は DB と同じフォルダの鍵ファイル(secret.key)に置き、初めて暗号化するときに作る。
DB のファイルだけを人に渡したり別の場所へ写したりしても、値を読めないようにするためのもの。
鍵ファイルも一緒に渡せば読めるので、data フォルダをまるごと渡す場合までは守らない。

鍵ファイルは data フォルダの引き継ぎで一緒に移る。鍵ファイルを無くした保存値は読めず、
未設定として扱う(入れ直してもらう)。
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from ..settings.config import settings

logger = logging.getLogger(__name__)

SECRET_KEY_FILE_NAME = "secret.key"
# 暗号化した値の目印。目印の無い保存値は、暗号化を入れる前に保存した平文として読む
_PREFIX = "enc:v1:"

# 読めない保存値の警告は、起動してから 1 回だけ出す(設定を読むたびに出さない)
_warned_unreadable = False


def secret_key_path() -> Path:
    """鍵ファイルの場所(DB と同じフォルダ)。"""
    return settings.database_path.parent / SECRET_KEY_FILE_NAME


def _load_key(path: Path) -> Fernet | None:
    """鍵ファイルを読む。無い・読めない・鍵の形でないときは None。"""
    try:
        return Fernet(path.read_bytes().strip())
    except (OSError, ValueError):
        return None


def _create_key(path: Path) -> Fernet:
    """鍵を作って鍵ファイルへ書く。ほかのプロセスが先に作っていたら、そちらを使う。"""
    key = Fernet.generate_key()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Windows では O_BINARY を付けないと改行が変換される
    flags = os.O_WRONLY | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(path, flags | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        existing = _load_key(path)
        if existing is not None:
            return existing
        # 鍵の形でないファイルは作り直す(その鍵で暗号化した値は、どのみち読めない)
        logger.warning("secret key file is invalid and will be recreated: %s", path)
        fd = os.open(path, flags | os.O_TRUNC)
    with os.fdopen(fd, "wb") as file:
        file.write(key)
    return Fernet(key)


def is_encrypted(stored: object) -> bool:
    """保存値が暗号化した形か(目印の有無)。"""
    return isinstance(stored, str) and stored.startswith(_PREFIX)


def encrypt_secret(plain: str) -> str:
    """値を暗号化して、保存する形(目印つき)にする。鍵ファイルが無ければ作る。"""
    path = secret_key_path()
    fernet = _load_key(path) or _create_key(path)
    return _PREFIX + fernet.encrypt(plain.encode("utf-8")).decode("ascii")


def decrypt_secret(stored: object) -> str:
    """保存値を元の値へ戻す。読めないときは空文字(未設定として扱わせる)。

    目印の無い値は、暗号化を入れる前に保存した平文としてそのまま返す。
    """
    if not isinstance(stored, str) or not stored:
        return ""
    if not is_encrypted(stored):
        return stored
    path = secret_key_path()
    fernet = _load_key(path)
    if fernet is not None:
        try:
            return fernet.decrypt(stored[len(_PREFIX) :]).decode("utf-8")
        except (InvalidToken, UnicodeDecodeError):
            pass
    global _warned_unreadable
    if not _warned_unreadable:
        _warned_unreadable = True
        logger.warning(
            "stored secret cannot be decrypted (key file missing or replaced): %s",
            path,
        )
    return ""
