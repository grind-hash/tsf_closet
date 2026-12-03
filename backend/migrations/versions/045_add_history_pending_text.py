"""add_history_pending_text

Revision ID: 045_add_history_pending_text
Revises: 044_add_user_aux_text_provider
Create Date: 2026-12-03

Normal play under NovelAI's one-generation-per-action policy: a turn draws the
image first and writes the text on a second action. The prompt built at the
first action is kept on the history row until the text is written. NULL means
the turn has no text waiting.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "045_add_history_pending_text"
down_revision: str | None = "044_add_user_aux_text_provider"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("history") as batch_op:
        batch_op.add_column(sa.Column("pending_text_json", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("history") as batch_op:
        batch_op.drop_column("pending_text_json")
