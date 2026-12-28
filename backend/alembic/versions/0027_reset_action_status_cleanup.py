"""Track reset rituals as their own AI action and drop statuses that no flow produces.

`payment_transactions.REFUNDED` and `milestone_proofs.DRAFT/SUBMITTED` were never written by the
application. Those rows are not rewritten: if one exists, the narrower CHECK fails and rolls back.

Resets logged as OVERDUE_RECOVERY before this revision are relabelled when a POST_FAILURE_RESET
proposal was saved during the life of the quota reservation the log points to. A failed reset left
no proposal, so it cannot be told apart and keeps its old label.

Revision ID: 0027_reset_action_status_cleanup
Revises: 0026_pdpl_compliance
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0027_reset_action_status_cleanup"
down_revision: str | None = "0026_pdpl_compliance"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ACTIONS_BEFORE = (
    "'ROADMAP_GENERATION', 'SCHEDULE_PROPOSAL', 'AI_REVIEW_WEEKLY', "
    "'AI_REVIEW_MILESTONE', 'MILESTONE_BREAKDOWN', 'CHAT_ASSISTANT', "
    "'KNOWLEDGE_INGESTION', 'WHAT_IF_SIMULATION', 'OVERDUE_RECOVERY', "
    "'CONTINUOUS_LEARNING', 'GOAL_CLARIFICATION'"
)

_RELABEL_PAST_RESETS = """
WITH resets AS (
    SELECT r.id
    FROM ai_quota_reservations r
    WHERE r.operation_type = 'OVERDUE_RECOVERY'
      AND r.status = 'COMMITTED'
      AND EXISTS (
          SELECT 1 FROM schedule_proposals p
          WHERE p.user_id = r.user_id
            AND p.proposal_type = 'POST_FAILURE_RESET'
            AND p.created_at BETWEEN r.created_at AND r.resolved_at + interval '5 seconds'
      )
      AND NOT EXISTS (
          SELECT 1 FROM schedule_proposals p
          WHERE p.user_id = r.user_id
            AND p.proposal_type = 'AI_RECOVERY'
            AND p.created_at BETWEEN r.created_at AND r.resolved_at + interval '5 seconds'
      )
), relabelled AS (
    UPDATE ai_quota_reservations r SET operation_type = 'RESET_RITUAL'
    FROM resets WHERE r.id = resets.id
)
UPDATE ai_usage_logs l SET action_type = 'RESET_RITUAL'
FROM resets
WHERE l.action_type = 'OVERDUE_RECOVERY'
  AND l.audit_metadata ->> 'reservation_id' = resets.id::text
"""


def _replace_check(table: str, name: str, condition: str) -> None:
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, condition)


def upgrade() -> None:
    _replace_check(
        "ai_usage_logs",
        "chk_ai_usage_logs_action",
        f"action_type IN ({_ACTIONS_BEFORE}, 'RESET_RITUAL')",
    )
    op.execute(_RELABEL_PAST_RESETS)
    _replace_check(
        "payment_transactions",
        "chk_payment_transactions_status",
        "status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED', 'EXPIRED')",
    )
    _replace_check(
        "payment_transactions",
        "chk_payment_transactions_paid_at",
        "(status = 'PAID' AND paid_at IS NOT NULL) OR (status <> 'PAID' AND paid_at IS NULL)",
    )
    _replace_check(
        "milestone_proofs",
        "chk_milestone_proofs_status",
        "status IN ('READY', 'PASSED', 'NEEDS_REVIEW')",
    )
    op.alter_column("milestone_proofs", "status", server_default="READY")


def downgrade() -> None:
    op.alter_column("milestone_proofs", "status", server_default="DRAFT")
    _replace_check(
        "milestone_proofs",
        "chk_milestone_proofs_status",
        "status IN ('DRAFT', 'READY', 'SUBMITTED', 'PASSED', 'NEEDS_REVIEW')",
    )
    _replace_check(
        "payment_transactions",
        "chk_payment_transactions_paid_at",
        "(status IN ('PAID', 'REFUNDED') AND paid_at IS NOT NULL) "
        "OR (status NOT IN ('PAID', 'REFUNDED') AND paid_at IS NULL)",
    )
    _replace_check(
        "payment_transactions",
        "chk_payment_transactions_status",
        "status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED', 'EXPIRED', 'REFUNDED')",
    )
    op.execute(
        "UPDATE ai_usage_logs SET action_type = 'OVERDUE_RECOVERY' "
        "WHERE action_type = 'RESET_RITUAL'"
    )
    op.execute(
        "UPDATE ai_quota_reservations SET operation_type = 'OVERDUE_RECOVERY' "
        "WHERE operation_type = 'RESET_RITUAL'"
    )
    _replace_check(
        "ai_usage_logs", "chk_ai_usage_logs_action", f"action_type IN ({_ACTIONS_BEFORE})"
    )
