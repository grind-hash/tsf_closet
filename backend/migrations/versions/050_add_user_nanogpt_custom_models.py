"""add_user_nanogpt_custom_models

Revision ID: 050_add_user_nanogpt_custom_models
Revises: 049_adventure_relative_image_paths
Create Date: 2026-12-13

Persist the NanoGPT models picked from the full NanoGPT model list (models that are
not in the built-in verified list), together with the values generation needs
(prices, image sizes). NULL means none were picked.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "050_add_user_nanogpt_custom_models"
down_revision: str | None = "049_adventure_relative_image_paths"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column("nanogpt_custom_models", sa.Text(), nullable=True)
        )


def downgrade() -> None:
    # 控えを捨てる。控えにしか無いモデルを選んでいた行は、旧版が読むときに既定のモデルへ戻す
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("nanogpt_custom_models")
