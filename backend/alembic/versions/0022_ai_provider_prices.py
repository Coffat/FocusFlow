"""Optional admin price overrides; unknown models remain saveable and UNPRICED."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0022_ai_provider_prices"
down_revision: str | None = "0021_ai_provider_configs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = ("input_price_per_million", "cached_input_price_per_million", "output_price_per_million")
_CHECK = (
    "("
    + " AND ".join(f"{c} IS NULL" for c in _COLUMNS)
    + ") OR ("
    + " AND ".join(f"{c} IS NOT NULL AND {c} >= 0 AND {c} <= 1000000" for c in _COLUMNS)
    + ")"
)


def upgrade() -> None:
    for column in _COLUMNS:
        op.add_column("ai_provider_configs", sa.Column(column, sa.Numeric(18, 8), nullable=True))
    op.create_check_constraint("chk_ai_config_prices", "ai_provider_configs", _CHECK)


def downgrade() -> None:
    op.drop_constraint("chk_ai_config_prices", "ai_provider_configs", type_="check")
    for column in reversed(_COLUMNS):
        op.drop_column("ai_provider_configs", column)
