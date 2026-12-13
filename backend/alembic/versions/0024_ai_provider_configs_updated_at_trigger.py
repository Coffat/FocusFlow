"""Add BEFORE UPDATE updated_at trigger for ai_provider_configs (DEF-T01).

Migration 0021 created ``ai_provider_configs.updated_at`` without the
``fn_set_updated_at`` trigger that every other table with an ``updated_at``
column has (0002, 0006, 0014, 0015), so raw SQL updates left the column stale.

Revision ID: 0024_ai_provider_cfg_trigger
Revises: 0023_remove_mock_constraints
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0024_ai_provider_cfg_trigger"
down_revision: str | None = "0023_remove_mock_constraints"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLE = "ai_provider_configs"


def upgrade() -> None:
    op.execute(f"DROP TRIGGER IF EXISTS trg_{_TABLE}_updated_at ON public.{_TABLE};")
    op.execute(
        f"CREATE TRIGGER trg_{_TABLE}_updated_at "
        f"BEFORE UPDATE ON public.{_TABLE} "
        "FOR EACH ROW EXECUTE FUNCTION public.fn_set_updated_at();"
    )


def downgrade() -> None:
    op.execute(f"DROP TRIGGER IF EXISTS trg_{_TABLE}_updated_at ON public.{_TABLE};")
