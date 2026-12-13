"""Alembic マイグレーションの検証。

リリース前テストのチェックリスト第4章（過去バージョンからのマイグレーション確認）のうち、
次の項目を CI で毎回確かめる。

- 空の SQLite に ``alembic upgrade head`` が通り、current が head になる
- ``alembic heads`` が 1 つだけ（リビジョンが枝分かれしていない）
- 配布版で作った DB のスナップショットを ``upgrade head`` しても、主なテーブルの件数が変わらない

スナップショットは ``tests/fixtures/migrations/<版>.sqlite`` に置く（例: ``v0.12.0.sqlite``）。
その版の配布版を空の ``backend/data/`` から起動し、``COUNTED_TABLES`` の各テーブルに
1 行以上入るまで遊んでから ``stop.bat`` で止め、``backend/data/database.sqlite`` を写す。
リポジトリは公開しているので、API キーを保存した DB や実際のプレイデータは置かない。
Adventure の画像パスは絶対パスで保存されるため、OS のユーザー名が入る（adventure_runs の
画像パスの列と state_json）。置く前に別の名前へ置き換え、VACUUM で古い値を消しておく。
テストはスナップショットを一時フォルダへ写してから移行し、置いたファイルは書き換えない。

Alembic は Python の API で呼び、接続先は env.py が読む ``settings.database_path`` を
一時ファイルへ差し替えて決める。alembic.ini は読ませない。読ませると env.py の
``fileConfig`` が既存のロガーを止め、後に走る caplog のテストがログを拾えなくなる。
"""

from __future__ import annotations

import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from gateway.databases import models  # noqa: F401 - テーブル定義を Base に登録する
from gateway.databases.base import Base
from gateway.settings.config import settings

BACKEND_DIR = Path(__file__).resolve().parents[2]
MIGRATIONS_DIR = BACKEND_DIR / "migrations"
SNAPSHOT_DIR = BACKEND_DIR / "tests" / "fixtures" / "migrations"
SNAPSHOTS = sorted(SNAPSHOT_DIR.glob("*.sqlite"))

# 移行の前後で件数を比べるテーブル（チェックリストの呼び名 → テーブル名）
COUNTED_TABLES: dict[str, tuple[str, ...]] = {
    "ギャラリー": ("history",),
    "実績": ("user_achievements",),
    "セッション": ("sessions",),
    "設定": ("users",),
    "AI箱庭": ("hakoniwa_worlds",),
    "サロン経営モード": ("salon_runs", "salon_visits"),
}


def _alembic_config() -> Config:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    return config


def _heads() -> set[str]:
    return set(ScriptDirectory.from_config(_alembic_config()).get_heads())


def _upgrade_head(db_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "database_path", db_path)
    command.upgrade(_alembic_config(), "head")


def _current_revisions(db_path: Path) -> set[str]:
    with closing(sqlite3.connect(db_path)) as conn:
        return {
            row[0] for row in conn.execute("SELECT version_num FROM alembic_version")
        }


def _table_names(db_path: Path) -> set[str]:
    with closing(sqlite3.connect(db_path)) as conn:
        return {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }


def _row_counts(db_path: Path) -> dict[str, int]:
    with closing(sqlite3.connect(db_path)) as conn:
        return {
            table: conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            for tables in COUNTED_TABLES.values()
            for table in tables
        }


def test_alembic_has_single_head() -> None:
    heads = _heads()
    assert len(heads) == 1, f"alembic heads が {len(heads)} 個ある: {sorted(heads)}"


def test_upgrade_head_on_empty_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = tmp_path / "empty.sqlite"

    _upgrade_head(db_path, monkeypatch)

    assert _current_revisions(db_path) == _heads()
    missing = set(Base.metadata.tables) - _table_names(db_path)
    assert not missing, f"マイグレーションで作られないテーブルがある: {sorted(missing)}"


def test_snapshot_fixtures_exist() -> None:
    assert SNAPSHOTS, f"{SNAPSHOT_DIR} に配布版の DB スナップショット (*.sqlite) がない"


@pytest.mark.parametrize("snapshot", SNAPSHOTS, ids=lambda path: path.stem)
def test_upgrade_head_keeps_row_counts(
    snapshot: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = tmp_path / snapshot.name
    shutil.copyfile(snapshot, db_path)
    assert _current_revisions(db_path), (
        f"{snapshot.name} に alembic_version の行がない（配布版で作った DB ではない）"
    )
    before = _row_counts(db_path)
    empty = sorted(table for table, count in before.items() if count == 0)
    assert not empty, (
        f"{snapshot.name} の {empty} に行がなく、件数を比べても移行を確かめられない"
    )

    _upgrade_head(db_path, monkeypatch)

    assert _current_revisions(db_path) == _heads()
    assert _row_counts(db_path) == before
