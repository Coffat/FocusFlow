"""Add multi-gateway billing columns and subscription expiry tracking (0016).

Revision ID: 0016_multi_gateway_billing
Revises: 0015_add_notifications_table
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0016_multi_gateway_billing"
down_revision: str | None = "0015_add_notifications_table"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Extend users table with subscription expiration tracking (UC-05 / UC-ACC-10)
    op.add_column(
        "users",
        sa.Column("premium_expires_at", sa.DateTime(timezone=True), nullable=True),
        schema="public",
    )
    op.create_index(
        "idx_users_premium_expires",
        "users",
        ["tier", "premium_expires_at"],
        unique=False,
        schema="public",
        postgresql_where=sa.text("tier = 'PREMIUM' AND premium_expires_at IS NOT NULL"),
    )

    # 2. Update payment_transactions check constraints for multi-gateway & EXPIRED lifecycle
    op.drop_constraint(
        "chk_payment_transactions_provider",
        "payment_transactions",
        schema="public",
        type_="check",
    )
    op.create_check_constraint(
        "chk_payment_transactions_provider",
        "payment_transactions",
        "gateway_provider IN ('PAYOS', 'MOMO', 'VNPAY', 'MOCK')",
        schema="public",
    )

    op.drop_constraint(
        "chk_payment_transactions_status",
        "payment_transactions",
        schema="public",
        type_="check",
    )
    op.create_check_constraint(
        "chk_payment_transactions_status",
        "payment_transactions",
        "status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED', 'EXPIRED', 'REFUNDED')",
        schema="public",
    )

    # 3. Add multi-gateway checkout, TTL, late payment, and admin reconciliation columns
    op.add_column(
        "payment_transactions",
        sa.Column(
            "payment_method",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'VIETQR'"),
        ),
        schema="public",
    )
    op.add_column(
        "payment_transactions",
        sa.Column(
            "plan_code",
            sa.String(length=32),
            nullable=False,
            server_default=sa.text("'PREMIUM_MONTHLY'"),
        ),
        schema="public",
    )
    op.add_column(
        "payment_transactions",
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        schema="public",
    )
    op.add_column(
        "payment_transactions",
        sa.Column("checkout_url", sa.Text(), nullable=True),
        schema="public",
    )
    op.add_column(
        "payment_transactions",
        sa.Column("qr_code_data", sa.Text(), nullable=True),
        schema="public",
    )
    op.add_column(
        "payment_transactions",
        sa.Column("provider_order_id", sa.String(length=100), nullable=True),
        schema="public",
    )
    op.add_column(
        "payment_transactions",
        sa.Column("provider_txn_id", sa.String(length=100), nullable=True),
        schema="public",
    )
    op.add_column(
        "payment_transactions",
        sa.Column(
            "payment_instructions",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        schema="public",
    )
    op.add_column(
        "payment_transactions",
        sa.Column("failure_reason", sa.String(length=255), nullable=True),
        schema="public",
    )
    op.add_column(
        "payment_transactions",
        sa.Column(
            "late_payment_reconciled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        schema="public",
    )
    op.add_column(
        "payment_transactions",
        sa.Column(
            "manual_reconciled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        schema="public",
    )
    op.add_column(
        "payment_transactions",
        sa.Column("bank_ref_code", sa.String(length=100), nullable=True),
        schema="public",
    )
    op.add_column(
        "payment_transactions",
        sa.Column("reconciliation_reason", sa.Text(), nullable=True),
        schema="public",
    )
    op.add_column(
        "payment_transactions",
        sa.Column(
            "reconciled_by_admin_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey(
                "users.id",
                ondelete="SET NULL",
                name="fk_payment_transactions_reconciled_by",
            ),
            nullable=True,
        ),
        schema="public",
    )
    op.add_column(
        "payment_transactions",
        sa.Column("reconciled_at", sa.DateTime(timezone=True), nullable=True),
        schema="public",
    )

    # Backfill expires_at and infer legacy plan_code before enforcing NOT NULL
    op.execute(
        "UPDATE public.payment_transactions "
        "SET expires_at = created_at + INTERVAL '15 minutes' "
        "WHERE expires_at IS NULL;"
    )
    op.execute(
        "UPDATE public.payment_transactions "
        "SET plan_code = 'PREMIUM_YEARLY' "
        "WHERE transaction_ref LIKE 'FF-PY-%' OR amount_vnd >= 990000;"
    )
    op.alter_column(
        "payment_transactions",
        "expires_at",
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
        schema="public",
    )

    op.create_check_constraint(
        "chk_payment_transactions_method",
        "payment_transactions",
        "payment_method IN ('VIETQR', 'MOMO', 'VNPAY')",
        schema="public",
    )
    op.create_check_constraint(
        "chk_payment_transactions_plan_code",
        "payment_transactions",
        "plan_code IN ('PREMIUM_MONTHLY', 'PREMIUM_YEARLY')",
        schema="public",
    )

    op.create_index(
        "uq_payment_transactions_provider_order",
        "payment_transactions",
        ["gateway_provider", "provider_order_id"],
        unique=True,
        schema="public",
        postgresql_where=sa.text("provider_order_id IS NOT NULL"),
    )
    op.create_index(
        "idx_payment_transactions_pending_expires",
        "payment_transactions",
        ["expires_at"],
        unique=False,
        schema="public",
        postgresql_where=sa.text("status = 'PENDING'"),
    )


def downgrade() -> None:
    op.drop_index(
        "idx_payment_transactions_pending_expires",
        table_name="payment_transactions",
        schema="public",
    )
    op.drop_index(
        "uq_payment_transactions_provider_order",
        table_name="payment_transactions",
        schema="public",
    )
    op.drop_constraint(
        "chk_payment_transactions_plan_code",
        "payment_transactions",
        schema="public",
        type_="check",
    )
    op.drop_constraint(
        "chk_payment_transactions_method",
        "payment_transactions",
        schema="public",
        type_="check",
    )

    for col_name in (
        "reconciled_at",
        "reconciled_by_admin_id",
        "reconciliation_reason",
        "bank_ref_code",
        "manual_reconciled",
        "late_payment_reconciled",
        "failure_reason",
        "payment_instructions",
        "provider_txn_id",
        "provider_order_id",
        "qr_code_data",
        "checkout_url",
        "expires_at",
        "plan_code",
        "payment_method",
    ):
        op.drop_column("payment_transactions", col_name, schema="public")

    op.execute(
        "UPDATE public.payment_transactions SET status = 'CANCELLED' WHERE status = 'EXPIRED';"
    )
    op.execute(
        "UPDATE public.payment_transactions "
        "SET gateway_provider = 'MOCK' "
        "WHERE gateway_provider = 'MOMO';"
    )

    op.drop_constraint(
        "chk_payment_transactions_status",
        "payment_transactions",
        schema="public",
        type_="check",
    )
    op.create_check_constraint(
        "chk_payment_transactions_status",
        "payment_transactions",
        "status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED', 'REFUNDED')",
        schema="public",
    )

    op.drop_constraint(
        "chk_payment_transactions_provider",
        "payment_transactions",
        schema="public",
        type_="check",
    )
    op.create_check_constraint(
        "chk_payment_transactions_provider",
        "payment_transactions",
        "gateway_provider IN ('PAYOS', 'VNPAY', 'MOCK')",
        schema="public",
    )

    op.drop_index("idx_users_premium_expires", table_name="users", schema="public")
    op.drop_column("users", "premium_expires_at", schema="public")
