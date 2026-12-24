"""Add BYOK credential rotation lifecycle columns and user_notifications table."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003_byok_rotation_lifecycle"
down_revision: str | None = "0002_byok_credentials"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("user_provider_credentials") as batch_op:
        batch_op.add_column(sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(
            sa.Column("last_rotated_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("last_rotation_reminder_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "rotation_reminder_dismissed_at",
                sa.DateTime(timezone=True),
                nullable=True,
            )
        )

    op.create_table(
        "user_notifications",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("credential_id", sa.Uuid(), nullable=True),
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.String(length=600), nullable=False),
        sa.Column("action_url", sa.String(length=255), nullable=False),
        sa.Column("dedupe_key", sa.String(length=160), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["credential_id"],
            ["user_provider_credentials.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dedupe_key", name="uq_user_notifications_dedupe_key"),
    )
    op.create_index("ix_user_notifications_user_id", "user_notifications", ["user_id"])
    op.create_index("ix_user_notifications_kind", "user_notifications", ["kind"])
    op.create_index(
        "ix_user_notifications_credential_id",
        "user_notifications",
        ["credential_id"],
    )
    op.create_index(
        "ix_user_notifications_user_dismissed_created",
        "user_notifications",
        ["user_id", "dismissed_at", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_user_notifications_user_dismissed_created",
        table_name="user_notifications",
    )
    op.drop_index("ix_user_notifications_credential_id", table_name="user_notifications")
    op.drop_index("ix_user_notifications_kind", table_name="user_notifications")
    op.drop_index("ix_user_notifications_user_id", table_name="user_notifications")
    op.drop_table("user_notifications")

    with op.batch_alter_table("user_provider_credentials") as batch_op:
        batch_op.drop_column("rotation_reminder_dismissed_at")
        batch_op.drop_column("last_rotation_reminder_at")
        batch_op.drop_column("last_rotated_at")
        batch_op.drop_column("last_used_at")
