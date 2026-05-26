"""correlate assistant messages with inference requests

Revision ID: 0002_message_request_id
Revises: 0001_initial_schema
Create Date: 2026-05-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_message_request_id"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("request_id", sa.Uuid(), nullable=True))
    op.create_index("ix_messages_request_id", "messages", ["request_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_messages_request_id", table_name="messages")
    op.drop_column("messages", "request_id")
