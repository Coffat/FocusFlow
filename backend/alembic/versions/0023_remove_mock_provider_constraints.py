"""Remove MOCK / LOCAL_MOCK check constraint values from payment and calendar tables."""

from collections.abc import Sequence

from alembic import op

revision: str = "0023_remove_mock_constraints"
down_revision: str | None = "0022_ai_provider_prices"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DELETE FROM public.calendar_connections WHERE provider = 'LOCAL_MOCK'")
    op.drop_constraint(
        "chk_calendar_connections_provider",
        "calendar_connections",
        schema="public",
        type_="check",
    )
    op.create_check_constraint(
        "chk_calendar_connections_provider",
        "calendar_connections",
        "provider IN ('GOOGLE', 'OUTLOOK')",
        schema="public",
    )

    op.execute("DELETE FROM public.payment_transactions WHERE gateway_provider = 'MOCK'")
    op.drop_constraint(
        "chk_payment_transactions_provider",
        "payment_transactions",
        schema="public",
        type_="check",
    )
    op.create_check_constraint(
        "chk_payment_transactions_provider",
        "payment_transactions",
        "gateway_provider IN ('PAYOS', 'MOMO', 'VNPAY')",
        schema="public",
    )


def downgrade() -> None:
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
        "chk_calendar_connections_provider",
        "calendar_connections",
        schema="public",
        type_="check",
    )
    op.create_check_constraint(
        "chk_calendar_connections_provider",
        "calendar_connections",
        "provider IN ('GOOGLE', 'OUTLOOK', 'LOCAL_MOCK')",
        schema="public",
    )
