"""add_user_nanogpt_models

Revision ID: 047_add_user_nanogpt_models
Revises: 046_add_user_lmstudio_settings
Create Date: 2026-12-07

Persist the NanoGPT text model and image model chosen on the settings screen.
NULL means the default model.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "047_add_user_nanogpt_models"
down_revision: str | None = "046_add_user_lmstudio_settings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = ("nanogpt_text_model", "nanogpt_image_model")


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        for name in _COLUMNS:
            batch_op.add_column(sa.Column(name, sa.String(length=100), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        for name in reversed(_COLUMNS):
            batch_op.drop_column(name)
