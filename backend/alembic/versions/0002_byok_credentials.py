"""Add BYOK user_provider_credentials, user_ai_configs, and ai_usage_logs tables."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_byok_credentials"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "user_provider_credentials",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column(
            "credential_type",
            sa.Enum("LLM", "YOUTUBE", name="credentialtype", native_enum=False, length=16),
            nullable=False,
        ),
        sa.Column("display_label", sa.String(length=120), nullable=True),
        sa.Column("encrypted_api_key", sa.Text(), nullable=False),
        sa.Column("key_hint", sa.String(length=32), nullable=False),
        sa.Column("encrypted_base_url", sa.Text(), nullable=True),
        sa.Column("base_url_host", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "validation_status",
            sa.Enum(
                "PENDING",
                "VALID",
                "INVALID",
                "QUOTA_EXCEEDED",
                "API_NOT_ENABLED",
                "ERROR",
                name="validationstatus",
                native_enum=False,
                length=32,
            ),
            nullable=False,
            server_default="PENDING",
        ),
        sa.Column("last_validated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_validation_error", sa.String(length=500), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "provider",
            "credential_type",
            name="uq_user_provider_credentials_owner_provider_type",
        ),
    )
    op.create_index(
        "ix_user_provider_credentials_user_id",
        "user_provider_credentials",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_user_provider_credentials_user_type_active",
        "user_provider_credentials",
        ["user_id", "credential_type", "is_active"],
        unique=False,
    )

    op.create_table(
        "user_ai_configs",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("primary_provider_id", sa.Uuid(), nullable=True),
        sa.Column("backup_provider_id", sa.Uuid(), nullable=True),
        sa.Column("primary_model", sa.String(length=160), nullable=True),
        sa.Column("backup_model", sa.String(length=160), nullable=True),
        sa.Column("fallback_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["backup_provider_id"],
            ["user_provider_credentials.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["primary_provider_id"],
            ["user_provider_credentials.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_user_ai_configs_user_id"),
    )
    op.create_index(
        "ix_user_ai_configs_user_id",
        "user_ai_configs",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "ai_usage_logs",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=True),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("model", sa.String(length=160), nullable=False),
        sa.Column("operation", sa.String(length=64), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "SUCCESS",
                "ERROR",
                "RATE_LIMITED",
                "AUTH_FAILED",
                name="usagestatus",
                native_enum=False,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("used_fallback", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["processing_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_usage_logs_user_id", "ai_usage_logs", ["user_id"], unique=False)
    op.create_index("ix_ai_usage_logs_job_id", "ai_usage_logs", ["job_id"], unique=False)
    op.create_index("ix_ai_usage_logs_created_at", "ai_usage_logs", ["created_at"], unique=False)
    op.create_index(
        "ix_ai_usage_logs_user_created",
        "ai_usage_logs",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_ai_usage_logs_job_created",
        "ai_usage_logs",
        ["job_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_ai_usage_logs_job_created", table_name="ai_usage_logs")
    op.drop_index("ix_ai_usage_logs_user_created", table_name="ai_usage_logs")
    op.drop_index("ix_ai_usage_logs_created_at", table_name="ai_usage_logs")
    op.drop_index("ix_ai_usage_logs_job_id", table_name="ai_usage_logs")
    op.drop_index("ix_ai_usage_logs_user_id", table_name="ai_usage_logs")
    op.drop_table("ai_usage_logs")

    op.drop_index("ix_user_ai_configs_user_id", table_name="user_ai_configs")
    op.drop_table("user_ai_configs")

    op.drop_index(
        "ix_user_provider_credentials_user_type_active",
        table_name="user_provider_credentials",
    )
    op.drop_index(
        "ix_user_provider_credentials_user_id",
        table_name="user_provider_credentials",
    )
    op.drop_table("user_provider_credentials")
