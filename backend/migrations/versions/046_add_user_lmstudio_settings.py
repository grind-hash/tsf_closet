"""add_user_lmstudio_settings

Revision ID: 046_add_user_lmstudio_settings
Revises: 045_add_history_pending_text
Create Date: 2026-12-04

Persist the LM Studio connection chosen on the settings screen: where it runs
(this PC or another PC on the LAN), the URL for the latter, the model decided by
the setup flow, and the API token.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "046_add_user_lmstudio_settings"
down_revision: str | None = "045_add_history_pending_text"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = (
    ("lmstudio_mode", 10),
    ("lmstudio_base_url", 255),
    ("lmstudio_model", 255),
    ("lmstudio_api_key", 255),
)


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        for name, length in _COLUMNS:
            batch_op.add_column(
                sa.Column(name, sa.String(length=length), nullable=True)
            )


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        for name, _ in reversed(_COLUMNS):
            batch_op.drop_column(name)
