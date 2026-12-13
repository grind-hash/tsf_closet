"""adventure_relative_image_paths

Revision ID: 049_adventure_relative_image_paths
Revises: 048_raise_history_lookback_default
Create Date: 2026-12-13

Adventure の画像パスを、生成時の絶対パスから data 相対
（adventure_images/<run_id>/<ファイル名>、区切りは /）へ書き直す。
v0.12.0 までは絶対パスで保存していたため、配布版を別フォルダへ移すと
保存値が旧フォルダを指したままになっていた。

対象は Adventure の表の画像パスの列と JSON の列、キャラチャットの JSON の列
（Adventure の画像を姿の元にした控え）。絶対パスで、かつ adventure_images の
後ろにファイルまでの要素がある文字列だけを書き直す。Windows で保存した値を
Linux で移行する場合もあるため、区切りは OS によらず \\ と / の両方を扱う。
"""

import json
import re
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "049_adventure_relative_image_paths"
down_revision: str | None = "048_raise_history_lookback_default"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ADVENTURE_IMAGES_DIR = "adventure_images"
_ABSOLUTE_PATH = re.compile(r"^(?:[A-Za-z]:[\\/]|[\\/])")
_PATH_SEPARATORS = re.compile(r"[\\/]+")

_PATH_COLUMNS: dict[str, tuple[str, ...]] = {
    "adventure_runs": (
        "current_image_path",
        "initial_image_path",
        "background_image_path",
        "portrait_image_path",
    ),
    "adventure_turns": ("image_path", "portrait_image_path"),
}
_JSON_COLUMNS: dict[str, tuple[str, ...]] = {
    "adventure_runs": ("state_json", "opening_state_json", "snapshot_json"),
    "adventure_turns": ("state_delta_json",),
    "character_chat_threads": ("appearance_json", "persona_json"),
}


def _relative_path(text: str) -> str | None:
    """adventure_images を含む絶対パスを data 相対にする。対象外なら None。"""
    if "\n" in text or not _ABSOLUTE_PATH.match(text):
        return None
    parts = [part for part in _PATH_SEPARATORS.split(text) if part]
    for index in range(len(parts) - 2, -1, -1):
        if parts[index] == _ADVENTURE_IMAGES_DIR:
            return "/".join(parts[index:])
    return None


def _convert_value(value: Any) -> Any:
    if isinstance(value, str):
        converted = _relative_path(value)
        return value if converted is None else converted
    if isinstance(value, list):
        return [_convert_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _convert_value(item) for key, item in value.items()}
    return value


def _convert_json_text(text: str | None) -> str | None:
    """JSON 文字列中の対象パスを書き直す。変化がない・読めない場合は None。"""
    if not text:
        return None
    try:
        loaded = json.loads(text)
    except (TypeError, ValueError):
        return None
    converted = _convert_value(loaded)
    if converted == loaded:
        return None
    return json.dumps(converted, ensure_ascii=False)


def upgrade() -> None:
    bind = op.get_bind()
    for table in sorted(set(_PATH_COLUMNS) | set(_JSON_COLUMNS)):
        path_columns = _PATH_COLUMNS.get(table, ())
        json_columns = _JSON_COLUMNS.get(table, ())
        columns = ", ".join(f'"{column}"' for column in (*path_columns, *json_columns))
        rows = bind.execute(sa.text(f'SELECT "id", {columns} FROM "{table}"')).all()
        for row in rows:
            values = dict(zip((*path_columns, *json_columns), row[1:], strict=True))
            updates: dict[str, str] = {}
            for column in path_columns:
                converted = _relative_path(values[column] or "")
                if converted is not None:
                    updates[column] = converted
            for column in json_columns:
                converted = _convert_json_text(values[column])
                if converted is not None:
                    updates[column] = converted
            if not updates:
                continue
            assignments = ", ".join(f'"{column}" = :{column}' for column in updates)
            bind.execute(
                sa.text(f'UPDATE "{table}" SET {assignments} WHERE "id" = :row_id'),
                {**updates, "row_id": row[0]},
            )


def downgrade() -> None:
    # 書き直す前の絶対パス（旧フォルダの場所）は残していないため戻さない。
    # v0.11.1 以降の版は data 相対の保存値も解決できる（image_paths.resolve_stored_image_path）
    pass
