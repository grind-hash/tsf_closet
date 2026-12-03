"""add_user_aux_text_provider

Revision ID: 044_add_user_aux_text_provider
Revises: 043_add_user_novelai_auto_generation
Create Date: 2026-12-03

Persist where auxiliary text generation (planning, judging, tag conversion,
summaries, JSON repair) goes instead of NovelAI. NULL keeps the configured
provider.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "044_add_user_aux_text_provider"
down_revision: str | None = "043_add_user_novelai_auto_generation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column("aux_text_provider", sa.String(length=20), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("aux_text_provider")
