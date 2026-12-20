"""Add PDPL compliance tables and user privacy columns.

Revision ID: 0026_pdpl_compliance
Revises: 0025_billing_plan_catalog
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0026_pdpl_compliance"
down_revision: str | None = "0025_billing_plan_catalog"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "learner_memory_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "analytics_consent_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "processing_restricted",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "age_verified_16_plus",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "users",
        sa.Column("privacy_policy_version", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "user_consents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_user_consents_user"),
            nullable=False,
        ),
        sa.Column("purpose", sa.String(length=50), nullable=False),
        sa.Column("granted", sa.Boolean(), nullable=False),
        sa.Column("policy_version", sa.String(length=32), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("ip_hash", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "purpose IN ('TERMS_AND_PRIVACY', 'AGE_CONFIRMATION_16_PLUS', 'ANALYTICS', "
            "'AI_MEMORY_PERSONALIZATION', 'PROCESSING_RESTRICTION')",
            name="chk_user_consents_purpose",
        ),
        sa.CheckConstraint(
            "source IN ('REGISTER_FORM', 'GOOGLE_SSO', 'PRIVACY_SETTINGS', 'ACCOUNT_DELETED')",
            name="chk_user_consents_source",
        ),
    )
    op.create_index(
        "idx_user_consents_user_created",
        "user_consents",
        ["user_id", "created_at"],
    )
    op.create_index(
        "idx_user_consents_user_purpose",
        "user_consents",
        ["user_id", "purpose", "created_at"],
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("target_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=120), nullable=False),
        sa.Column("resource_type", sa.String(length=80), nullable=False),
        sa.Column("resource_id", sa.String(length=120), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "idx_audit_logs_actor_created",
        "audit_logs",
        ["actor_user_id", "created_at"],
    )
    op.create_index(
        "idx_audit_logs_target_created",
        "audit_logs",
        ["target_user_id", "created_at"],
    )
    op.create_index(
        "idx_audit_logs_action_created",
        "audit_logs",
        ["action", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("idx_audit_logs_action_created", table_name="audit_logs")
    op.drop_index("idx_audit_logs_target_created", table_name="audit_logs")
    op.drop_index("idx_audit_logs_actor_created", table_name="audit_logs")
    op.drop_table("audit_logs")

    op.drop_index("idx_user_consents_user_purpose", table_name="user_consents")
    op.drop_index("idx_user_consents_user_created", table_name="user_consents")
    op.drop_table("user_consents")

    op.drop_column("users", "deleted_at")
    op.drop_column("users", "privacy_policy_version")
    op.drop_column("users", "age_verified_16_plus")
    op.drop_column("users", "processing_restricted")
    op.drop_column("users", "analytics_consent_enabled")
    op.drop_column("users", "learner_memory_enabled")
