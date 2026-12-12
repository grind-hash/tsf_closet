"""raise_history_lookback_default

Revision ID: 048_raise_history_lookback_default
Revises: 047_add_user_nanogpt_models
Create Date: 2026-12-11

Raise the default history lookback count from 10 to 15 (the maximum goes from 20
to 40 in code). A stored 10 cannot be told apart from the old default, so rows
holding 10 are moved to 15 together with the column default.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "048_raise_history_lookback_default"
down_revision: str | None = "047_add_user_nanogpt_models"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "UPDATE users SET history_lookback_count = 15 WHERE history_lookback_count = 10"
    )
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "history_lookback_count",
            existing_type=sa.Integer(),
            existing_nullable=False,
            server_default="15",
        )


def downgrade() -> None:
    # 15 を自分で選んだ行と見分けられないため、保存済みの値は戻さない。
    # 旧版の上限(20)を超える値は、旧版が読むときに 20 へ丸める
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "history_lookback_count",
            existing_type=sa.Integer(),
            existing_nullable=False,
            server_default="10",
        )
