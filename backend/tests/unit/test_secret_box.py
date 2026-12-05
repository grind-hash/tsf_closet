"""DB に保存する秘密の値の暗号化(secret_box)のテスト。"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

from gateway.services import secret_box


@pytest.fixture
def key_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """鍵ファイルの場所を、まだ無いフォルダの下へ向ける。"""
    path = tmp_path / "data" / secret_box.SECRET_KEY_FILE_NAME
    monkeypatch.setattr(secret_box, "secret_key_path", lambda: path)
    return path


def test_round_trip_does_not_keep_the_plain_value(key_path: Path) -> None:
    stored = secret_box.encrypt_secret("sk-lm-secret-token")

    assert secret_box.is_encrypted(stored)
    assert "sk-lm-secret-token" not in stored
    assert secret_box.decrypt_secret(stored) == "sk-lm-secret-token"
    # 同じ値でも保存値は毎回変わる
    assert secret_box.encrypt_secret("sk-lm-secret-token") != stored


def test_key_file_is_created_once(key_path: Path) -> None:
    assert not key_path.exists()

    first = secret_box.encrypt_secret("one")
    key = key_path.read_bytes()
    second = secret_box.encrypt_secret("two")

    # フォルダが無ければ作り、2 回目からは同じ鍵を使う
    assert key_path.read_bytes() == key
    assert secret_box.decrypt_secret(first) == "one"
    assert secret_box.decrypt_secret(second) == "two"
    if os.name == "posix":
        assert key_path.stat().st_mode & 0o777 == 0o600


def test_existing_key_is_not_overwritten(key_path: Path) -> None:
    # ほかのプロセスが先に鍵を作っていた場合
    key_path.parent.mkdir(parents=True)
    key = Fernet.generate_key()
    key_path.write_bytes(key)

    fernet = secret_box._create_key(key_path)

    assert key_path.read_bytes() == key
    assert Fernet(key).decrypt(fernet.encrypt(b"value")) == b"value"


def test_plain_value_saved_before_encryption_is_read_as_is(key_path: Path) -> None:
    assert secret_box.is_encrypted("sk-lm-plain") is False
    assert secret_box.decrypt_secret("sk-lm-plain") == "sk-lm-plain"
    # 平文を読むだけなら鍵ファイルは作らない
    assert not key_path.exists()


@pytest.mark.parametrize("stored", [None, "", 0, object()])
def test_empty_or_non_text_value_is_unset(key_path: Path, stored: object) -> None:
    assert secret_box.decrypt_secret(stored) == ""


def test_value_is_unset_when_the_key_file_is_replaced_or_lost(key_path: Path) -> None:
    stored = secret_box.encrypt_secret("sk-lm-secret-token")

    key_path.write_bytes(Fernet.generate_key())
    assert secret_box.decrypt_secret(stored) == ""

    key_path.unlink()
    assert secret_box.decrypt_secret(stored) == ""
    # 読めなくても鍵ファイルは作らない(作るのは暗号化するとき)
    assert not key_path.exists()


def test_altered_value_is_unset(key_path: Path) -> None:
    stored = secret_box.encrypt_secret("sk-lm-secret-token")

    assert secret_box.decrypt_secret(stored[:-4] + "AAAA") == ""
    assert secret_box.decrypt_secret("enc:v1:not-a-token") == ""


def test_broken_key_file_is_recreated_on_encrypt(key_path: Path) -> None:
    # 書き込みの途中で止まるなどして、鍵の形でないファイルが残った場合
    key_path.parent.mkdir(parents=True)
    key_path.write_bytes(b"")

    stored = secret_box.encrypt_secret("sk-lm-secret-token")

    assert secret_box.decrypt_secret(stored) == "sk-lm-secret-token"
