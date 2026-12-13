"""049_adventure_relative_image_paths（Adventure の画像パスを data 相対へ書き直す）の検証。

048 まで上げた一時 SQLite に旧形式（絶対パス）の行を入れ、head まで上げて確かめる。
alembic.ini は読ませない（env.py の fileConfig が既存のロガーを止め、caplog のテストに響くため）。
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config

from gateway.settings.config import settings

BACKEND_DIR = Path(__file__).resolve().parents[2]
BEFORE_REVISION = "048_raise_history_lookback_default"

WINDOWS_DIR = "C:\\Users\\user\\Desktop\\tsf_closet_v0.12.0_novelai\\backend\\data"
POSIX_DIR = "/home/user/tsf_closet_v0.12.0_novelai_linux/backend/data"
UNRELATED_ABSOLUTE = "C:\\Users\\user\\Pictures\\adventure_images.png"


def _windows(run_id: str, name: str) -> str:
    return f"{WINDOWS_DIR}\\adventure_images\\{run_id}\\{name}"


def _posix(run_id: str, name: str) -> str:
    return f"{POSIX_DIR}/adventure_images/{run_id}/{name}"


def _alembic_config() -> Config:
    config = Config()
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return config


def _insert(conn: sqlite3.Connection, table: str, values: dict[str, Any]) -> None:
    """NOT NULL で既定値のない列を仮の値で埋めて 1 行入れる。"""
    row = dict(values)
    for _cid, name, column_type, notnull, default, _pk in conn.execute(
        f'PRAGMA table_info("{table}")'
    ):
        if name in row or not notnull or default is not None:
            continue
        upper = (column_type or "").upper()
        row[name] = 0 if any(t in upper for t in ("INT", "BOOL", "FLOAT")) else "x"
    columns = ", ".join(f'"{name}"' for name in row)
    placeholders = ", ".join("?" for _ in row)
    conn.execute(
        f'INSERT INTO "{table}" ({columns}) VALUES ({placeholders})',
        list(row.values()),
    )


def _row(conn: sqlite3.Connection, table: str, row_id: str) -> sqlite3.Row:
    conn.row_factory = sqlite3.Row
    return conn.execute(f'SELECT * FROM "{table}" WHERE id = ?', (row_id,)).fetchone()


@pytest.fixture
def migrated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_path = tmp_path / "adventure_paths.sqlite"
    monkeypatch.setattr(settings, "database_path", db_path)
    command.upgrade(_alembic_config(), BEFORE_REVISION)

    win_state = {
        "opening_image_path": _windows("run-win", "initial.png"),
        "partner_image_path": _windows("run-win", "partner_initial.png"),
        "partner_portrait_path": _windows("run-win", "partner-0-abc.png"),
        "background_cache": {"campus|day": "background-1.png"},
        "visual_state": {"location": "教室", "surroundings": "adventure_images の話"},
        "history": [{"image": _windows("run-win", "turn-1-def.png")}],
        "unrelated": UNRELATED_ABSOLUTE,
    }
    with closing(sqlite3.connect(db_path)) as conn:
        _insert(conn, "users", {"id": "user-1"})
        _insert(
            conn,
            "adventure_runs",
            {
                "id": "run-win",
                "user_id": "user-1",
                "state_json": json.dumps(win_state, ensure_ascii=False),
                "opening_state_json": json.dumps(
                    {"current_image_path": _windows("run-win", "initial.png")}
                ),
                "snapshot_json": json.dumps({"image_path": "history_images/a.png"}),
                "current_image_path": _windows("run-win", "turn-1-def.png"),
                "initial_image_path": _windows("run-win", "initial.png"),
                "background_image_path": _windows("run-win", "background-1.png"),
                "portrait_image_path": _windows("run-win", "portrait-0-ghi.png"),
            },
        )
        _insert(
            conn,
            "adventure_runs",
            {
                "id": "run-posix",
                "user_id": "user-1",
                "state_json": json.dumps(
                    {"opening_image_path": _posix("run-posix", "initial.png")}
                ),
                "snapshot_json": "{}",
                "current_image_path": "adventure_images/run-posix/initial.png",
                "initial_image_path": _posix("run-posix", "initial.png"),
                "background_image_path": None,
                "portrait_image_path": UNRELATED_ABSOLUTE,
            },
        )
        _insert(
            conn,
            "adventure_turns",
            {
                "id": "turn-1",
                "run_id": "run-win",
                "state_delta_json": json.dumps(
                    {"background_image_path": _windows("run-win", "background-1.png")}
                ),
                "image_path": _windows("run-win", "turn-1-def.png"),
                "portrait_image_path": None,
            },
        )
        _insert(
            conn,
            "character_chat_threads",
            {
                "id": "thread-1",
                "appearance_json": json.dumps(
                    {
                        "source": {
                            "type": "adventure",
                            "adventure_image": _windows("run-win", "turn-1-def.png"),
                        }
                    }
                ),
                "persona_json": json.dumps({"summary_title": "放課後の約束"}),
                "portrait_path": "character_chat_images/thread-1/source-1.png",
            },
        )
        conn.commit()

    command.upgrade(_alembic_config(), "head")
    return db_path


def test_run_columns_become_data_relative(migrated: Path) -> None:
    with closing(sqlite3.connect(migrated)) as conn:
        run = _row(conn, "adventure_runs", "run-win")
        assert run["current_image_path"] == "adventure_images/run-win/turn-1-def.png"
        assert run["initial_image_path"] == "adventure_images/run-win/initial.png"
        assert run["background_image_path"] == (
            "adventure_images/run-win/background-1.png"
        )
        assert run["portrait_image_path"] == (
            "adventure_images/run-win/portrait-0-ghi.png"
        )
        opening = json.loads(run["opening_state_json"])
        assert opening["current_image_path"] == "adventure_images/run-win/initial.png"

        posix = _row(conn, "adventure_runs", "run-posix")
        assert posix["initial_image_path"] == "adventure_images/run-posix/initial.png"
        assert posix["current_image_path"] == "adventure_images/run-posix/initial.png"
        assert posix["background_image_path"] is None
        # adventure_images の下のファイルでない絶対パスは変えない
        assert posix["portrait_image_path"] == UNRELATED_ABSOLUTE
        assert json.loads(posix["state_json"]) == {
            "opening_image_path": "adventure_images/run-posix/initial.png"
        }


def test_paths_inside_json_become_data_relative(migrated: Path) -> None:
    with closing(sqlite3.connect(migrated)) as conn:
        state = json.loads(_row(conn, "adventure_runs", "run-win")["state_json"])
        assert state["opening_image_path"] == "adventure_images/run-win/initial.png"
        assert state["partner_image_path"] == (
            "adventure_images/run-win/partner_initial.png"
        )
        assert state["partner_portrait_path"] == (
            "adventure_images/run-win/partner-0-abc.png"
        )
        assert state["history"] == [
            {"image": "adventure_images/run-win/turn-1-def.png"}
        ]
        # パスでない値・ファイル名だけの値はそのまま残す
        assert state["background_cache"] == {"campus|day": "background-1.png"}
        assert state["visual_state"] == {
            "location": "教室",
            "surroundings": "adventure_images の話",
        }
        assert state["unrelated"] == UNRELATED_ABSOLUTE

        turn = _row(conn, "adventure_turns", "turn-1")
        assert turn["image_path"] == "adventure_images/run-win/turn-1-def.png"
        assert json.loads(turn["state_delta_json"]) == {
            "background_image_path": "adventure_images/run-win/background-1.png"
        }

        thread = _row(conn, "character_chat_threads", "thread-1")
        assert json.loads(thread["appearance_json"])["source"] == {
            "type": "adventure",
            "adventure_image": "adventure_images/run-win/turn-1-def.png",
        }
        assert json.loads(thread["persona_json"]) == {"summary_title": "放課後の約束"}
        assert thread["portrait_path"] == "character_chat_images/thread-1/source-1.png"


def test_json_without_absolute_paths_is_not_rewritten(migrated: Path) -> None:
    """書き直す値のない JSON は、書式（エスケープ等）も含めて元の文字列のまま残す。"""
    with closing(sqlite3.connect(migrated)) as conn:
        run = _row(conn, "adventure_runs", "run-win")
        assert run["snapshot_json"] == json.dumps(
            {"image_path": "history_images/a.png"}
        )
        thread = _row(conn, "character_chat_threads", "thread-1")
        assert thread["persona_json"] == json.dumps({"summary_title": "放課後の約束"})
