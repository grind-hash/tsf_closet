"""add_user_novelai_auto_generation

Revision ID: 043_add_user_novelai_auto_generation
Revises: 042_add_prompt_expander_entry_instruction_source
Create Date: 2026-12-03

Persist the "use the previous drawing behaviour with NovelAI" setting per user.
By default NovelAI draws one image per user action; when this is on, automatic
and batch generation work as in earlier versions.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "043_add_user_novelai_auto_generation"
down_revision: str | None = "042_add_prompt_expander_entry_instruction_source"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column(
                "novelai_auto_generation",
                sa.Integer(),
                nullable=False,
                server_default="0",
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("novelai_auto_generation")
