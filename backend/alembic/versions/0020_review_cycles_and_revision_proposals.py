"""Structured review action items, MONTHLY cycle and REVISION_INSERT proposals (0020).

- `ai_reviews`: structured `action_items` / `action_followup` so next period can measure whether
  the learner acted on the advice; new `MONTHLY` review cycle with its own partial unique index.
- `schedule_proposals`: new `REVISION_INSERT` proposal type (incremental, learner-applied). The
  "one DRAFT per roadmap" index now excludes revision drafts so a remedial suggestion never
  replaces (or is replaced by) a full re-optimization draft the learner is reviewing; revision
  drafts are unique per `(roadmap_id, proposal_data->>'source_ref')` instead.
- `tasks`: `task_kind` distinguishes remedial REVISION tasks from LEARNING tasks.

Revision ID: 0020_review_cycles_revision
Revises: 0019_prove_mode_v2_mastery
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0020_review_cycles_revision"
down_revision: str | None = "0019_prove_mode_v2_mastery"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OLD_PROPOSAL_TYPES = (
    "'INITIAL_SCHEDULE', 'AI_RECOVERY', 'POST_FAILURE_RESET', "
    "'SCHEDULE_ONLY_REOPTIMIZE', 'WHAT_IF_SIMULATION'"
)
_NEW_PROPOSAL_TYPES = _OLD_PROPOSAL_TYPES + ", 'REVISION_INSERT'"

_OLD_PERIOD_ORDER = (
    "(review_cycle = 'MILESTONE' AND milestone_id IS NOT NULL AND period_start IS NULL "
    "AND period_end IS NULL) OR (review_cycle = 'WEEKLY' AND milestone_id IS NULL "
    "AND period_start IS NOT NULL AND period_end IS NOT NULL AND period_end >= period_start)"
)
_NEW_PERIOD_ORDER = (
    "(review_cycle = 'MILESTONE' AND milestone_id IS NOT NULL AND period_start IS NULL "
    "AND period_end IS NULL) OR (review_cycle IN ('WEEKLY', 'MONTHLY') AND milestone_id IS NULL "
    "AND period_start IS NOT NULL AND period_end IS NOT NULL AND period_end >= period_start)"
)


def upgrade() -> None:
    # --- ai_reviews -------------------------------------------------------------------
    for column in ("action_items", "action_followup"):
        op.add_column(
            "ai_reviews",
            sa.Column(
                column, postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")
            ),
        )
        op.create_check_constraint(
            f"chk_ai_reviews_{column}_array", "ai_reviews", f"jsonb_typeof({column}) = 'array'"
        )
    op.drop_constraint("chk_ai_reviews_cycle", "ai_reviews", type_="check")
    op.create_check_constraint(
        "chk_ai_reviews_cycle", "ai_reviews", "review_cycle IN ('WEEKLY', 'MONTHLY', 'MILESTONE')"
    )
    op.drop_constraint("chk_ai_reviews_period_order", "ai_reviews", type_="check")
    op.create_check_constraint("chk_ai_reviews_period_order", "ai_reviews", _NEW_PERIOD_ORDER)
    op.create_index(
        "uq_ai_reviews_monthly",
        "ai_reviews",
        ["roadmap_id", "period_start", "period_end"],
        unique=True,
        postgresql_where=sa.text("review_cycle = 'MONTHLY'"),
    )

    # --- schedule_proposals -----------------------------------------------------------
    op.drop_constraint("chk_schedule_proposals_type", "schedule_proposals", type_="check")
    op.create_check_constraint(
        "chk_schedule_proposals_type",
        "schedule_proposals",
        f"proposal_type IN ({_NEW_PROPOSAL_TYPES})",
    )
    op.drop_index("uq_schedule_proposals_roadmap_draft", table_name="schedule_proposals")
    op.create_index(
        "uq_schedule_proposals_roadmap_draft",
        "schedule_proposals",
        ["roadmap_id"],
        unique=True,
        postgresql_where=sa.text("status = 'DRAFT' AND proposal_type <> 'REVISION_INSERT'"),
    )
    op.create_index(
        "uq_schedule_proposals_revision_draft",
        "schedule_proposals",
        ["roadmap_id", sa.text("(proposal_data ->> 'source_ref')")],
        unique=True,
        postgresql_where=sa.text("status = 'DRAFT' AND proposal_type = 'REVISION_INSERT'"),
    )

    # --- tasks ------------------------------------------------------------------------
    op.add_column(
        "tasks",
        sa.Column(
            "task_kind", sa.String(length=16), nullable=False, server_default=sa.text("'LEARNING'")
        ),
    )
    op.create_check_constraint(
        "chk_tasks_task_kind", "tasks", "task_kind IN ('LEARNING', 'REVISION')"
    )


def downgrade() -> None:
    op.drop_constraint("chk_tasks_task_kind", "tasks", type_="check")
    op.drop_column("tasks", "task_kind")

    op.execute("DELETE FROM schedule_proposals WHERE proposal_type = 'REVISION_INSERT'")
    op.drop_index("uq_schedule_proposals_revision_draft", table_name="schedule_proposals")
    op.drop_index("uq_schedule_proposals_roadmap_draft", table_name="schedule_proposals")
    op.create_index(
        "uq_schedule_proposals_roadmap_draft",
        "schedule_proposals",
        ["roadmap_id"],
        unique=True,
        postgresql_where=sa.text("status = 'DRAFT'"),
    )
    op.drop_constraint("chk_schedule_proposals_type", "schedule_proposals", type_="check")
    op.create_check_constraint(
        "chk_schedule_proposals_type",
        "schedule_proposals",
        f"proposal_type IN ({_OLD_PROPOSAL_TYPES})",
    )

    op.drop_index("uq_ai_reviews_monthly", table_name="ai_reviews")
    op.execute("DELETE FROM ai_reviews WHERE review_cycle = 'MONTHLY'")
    op.drop_constraint("chk_ai_reviews_period_order", "ai_reviews", type_="check")
    op.create_check_constraint("chk_ai_reviews_period_order", "ai_reviews", _OLD_PERIOD_ORDER)
    op.drop_constraint("chk_ai_reviews_cycle", "ai_reviews", type_="check")
    op.create_check_constraint(
        "chk_ai_reviews_cycle", "ai_reviews", "review_cycle IN ('WEEKLY', 'MILESTONE')"
    )
    for column in ("action_followup", "action_items"):
        op.drop_constraint(f"chk_ai_reviews_{column}_array", "ai_reviews", type_="check")
        op.drop_column("ai_reviews", column)
