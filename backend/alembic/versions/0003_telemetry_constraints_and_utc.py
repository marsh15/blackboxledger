"""add telemetry constraints and timezone-aware timestamps

Revision ID: 0003_telemetry_constraints_and_utc
Revises: 0002_message_request_id
Create Date: 2026-05-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_telemetry_constraints_and_utc"
down_revision: str | None = "0002_message_request_id"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("UPDATE conversations SET status = 'active' WHERE status NOT IN ('active', 'cancelled')")
    op.execute(
        "UPDATE inference_logs SET status = 'error' "
        "WHERE status NOT IN ('success', 'error', 'timeout', 'cancelled')"
    )
    op.execute("UPDATE inference_logs SET latency_ms = NULL WHERE latency_ms < 0")
    op.execute("UPDATE inference_logs SET input_tokens = NULL WHERE input_tokens < 0")
    op.execute("UPDATE inference_logs SET output_tokens = NULL WHERE output_tokens < 0")
    op.execute("UPDATE inference_logs SET total_tokens = NULL WHERE total_tokens < 0")
    op.create_check_constraint(
        "ck_conversations_status", "conversations", "status IN ('active', 'cancelled')"
    )
    op.create_check_constraint(
        "ck_inference_logs_status",
        "inference_logs",
        "status IN ('success', 'error', 'timeout', 'cancelled')",
    )
    op.create_check_constraint(
        "ck_inference_logs_latency", "inference_logs", "latency_ms IS NULL OR latency_ms >= 0"
    )
    op.create_check_constraint(
        "ck_inference_logs_input_tokens",
        "inference_logs",
        "input_tokens IS NULL OR input_tokens >= 0",
    )
    op.create_check_constraint(
        "ck_inference_logs_output_tokens",
        "inference_logs",
        "output_tokens IS NULL OR output_tokens >= 0",
    )
    op.create_check_constraint(
        "ck_inference_logs_total_tokens",
        "inference_logs",
        "total_tokens IS NULL OR total_tokens >= 0",
    )
    for table, columns in (
        ("conversations", ("created_at", "updated_at")),
        ("messages", ("created_at",)),
        ("inference_logs", ("started_at", "completed_at", "created_at")),
    ):
        for column in columns:
            op.alter_column(
                table,
                column,
                existing_type=sa.DateTime(),
                type_=sa.DateTime(timezone=True),
                postgresql_using=f"{column} AT TIME ZONE 'UTC'",
            )


def downgrade() -> None:
    for table, columns in (
        ("conversations", ("created_at", "updated_at")),
        ("messages", ("created_at",)),
        ("inference_logs", ("started_at", "completed_at", "created_at")),
    ):
        for column in columns:
            op.alter_column(
                table,
                column,
                existing_type=sa.DateTime(timezone=True),
                type_=sa.DateTime(),
                postgresql_using=f"{column} AT TIME ZONE 'UTC'",
            )
    op.drop_constraint("ck_inference_logs_total_tokens", "inference_logs", type_="check")
    op.drop_constraint("ck_inference_logs_output_tokens", "inference_logs", type_="check")
    op.drop_constraint("ck_inference_logs_input_tokens", "inference_logs", type_="check")
    op.drop_constraint("ck_inference_logs_latency", "inference_logs", type_="check")
    op.drop_constraint("ck_inference_logs_status", "inference_logs", type_="check")
    op.drop_constraint("ck_conversations_status", "conversations", type_="check")
