"""テストから Alembic のマイグレーションを流す共通処理。

接続先は env.py が読む ``settings.database_path`` を monkeypatch で一時ファイルへ
差し替えて決める（テストが終われば元に戻る）。alembic.ini は読ませない。読ませると
env.py の ``fileConfig`` が既存のロガーを止め、後に走る caplog のテストがログを
拾えなくなる。
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from gateway.settings.config import settings

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"


def alembic_config() -> Config:
    """alembic.ini を読まずに、マイグレーションの置き場所だけを渡した設定を返す。"""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    return config


def head_revisions() -> set[str]:
    return set(ScriptDirectory.from_config(alembic_config()).get_heads())


def upgrade_database(
    db_path: Path, monkeypatch: pytest.MonkeyPatch, revision: str = "head"
) -> None:
    """``db_path`` の SQLite を ``revision`` まで上げる（ファイルが無ければ作る）。"""
    monkeypatch.setattr(settings, "database_path", db_path)
    command.upgrade(alembic_config(), revision)


def current_revisions(db_path: Path) -> set[str]:
    """``db_path`` の alembic_version に記録されたリビジョン。"""
    with closing(sqlite3.connect(db_path)) as conn:
        return {
            row[0] for row in conn.execute("SELECT version_num FROM alembic_version")
        }
