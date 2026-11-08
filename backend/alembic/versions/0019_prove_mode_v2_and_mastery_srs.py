"""Prove Mode v2 grading evidence and spaced-repetition mastery (0019).

Adds per-question grading evidence, Mistake Intelligence and retake governance to
`milestone_proofs`, and a Leitner-style revision schedule to `learner_concept_masteries`
(SRS UC-20: Skill Mastery Tracking, Mistake Intelligence, Intelligent Revision).

Revision ID: 0019_prove_mode_v2_mastery
Revises: 0018_user_notification_prefs
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0019_prove_mode_v2_mastery"
down_revision: str | None = "0018_user_notification_prefs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PROOF_JSON_ARRAYS: tuple[str, ...] = (
    "question_meta",
    "question_scores",
    "answer_evidence",
    "mistake_taxonomy_json",
    "takeaway_alignment",
)

MASTERY_LEVELS = "('NOVICE', 'DEVELOPING', 'PROFICIENT', 'MASTERED')"


def _jsonb_array(name: str) -> sa.Column[object]:
    return sa.Column(
        name, postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")
    )


def upgrade() -> None:
    # --- milestone_proofs -------------------------------------------------------------
    op.add_column(
        "milestone_proofs",
        sa.Column("attempt_no", sa.Integer(), nullable=False, server_default=sa.text("1")),
    )
    for column in _PROOF_JSON_ARRAYS:
        op.add_column("milestone_proofs", _jsonb_array(column))
    op.add_column(
        "milestone_proofs",
        sa.Column(
            "grounding_snapshot",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        "milestone_proofs",
        sa.Column("next_attempt_allowed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "milestone_proofs",
        sa.Column("graded_at", sa.DateTime(timezone=True), nullable=True),
    )
    # Back-fill: every already graded proof was graded when it was submitted.
    op.execute("UPDATE milestone_proofs SET graded_at = submitted_at WHERE score IS NOT NULL")
    op.create_check_constraint(
        "chk_milestone_proofs_attempt_no", "milestone_proofs", "attempt_no >= 1"
    )
    for column in _PROOF_JSON_ARRAYS:
        op.create_check_constraint(
            f"chk_milestone_proofs_{column}_array",
            "milestone_proofs",
            f"jsonb_typeof({column}) = 'array'",
        )
    op.create_check_constraint(
        "chk_milestone_proofs_grounding_object",
        "milestone_proofs",
        "jsonb_typeof(grounding_snapshot) = 'object'",
    )
    op.create_index(
        "idx_milestone_proofs_milestone_graded",
        "milestone_proofs",
        ["milestone_id", "graded_at"],
    )

    # --- learner_concept_masteries ----------------------------------------------------
    op.add_column(
        "learner_concept_masteries",
        sa.Column(
            "mastery_level",
            sa.String(length=16),
            nullable=False,
            server_default=sa.text("'NOVICE'"),
        ),
    )
    op.add_column(
        "learner_concept_masteries",
        sa.Column("next_review_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "learner_concept_masteries",
        sa.Column(
            "review_interval_days", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
    )
    op.add_column(
        "learner_concept_masteries",
        sa.Column("consecutive_passes", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "learner_concept_masteries",
        sa.Column(
            "mistake_pattern_summary",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        "learner_concept_masteries",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
    )
    # Back-fill levels from the existing score so dashboards are meaningful immediately.
    op.execute(
        """
        UPDATE learner_concept_masteries SET mastery_level = CASE
            WHEN mastery_score >= 0.90 THEN 'MASTERED'
            WHEN mastery_score >= 0.75 THEN 'PROFICIENT'
            WHEN mastery_score >= 0.50 THEN 'DEVELOPING'
            ELSE 'NOVICE' END
        """
    )
    op.create_check_constraint(
        "chk_learner_mastery_level",
        "learner_concept_masteries",
        f"mastery_level IN {MASTERY_LEVELS}",
    )
    op.create_check_constraint(
        "chk_learner_mastery_review_interval",
        "learner_concept_masteries",
        "review_interval_days >= 0 AND consecutive_passes >= 0",
    )
    op.create_check_constraint(
        "chk_learner_mastery_mistakes_object",
        "learner_concept_masteries",
        "jsonb_typeof(mistake_pattern_summary) = 'object'",
    )
    op.create_index(
        "idx_learner_mastery_due_review",
        "learner_concept_masteries",
        ["user_id", "next_review_at"],
        postgresql_where=sa.text("next_review_at IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("idx_learner_mastery_due_review", table_name="learner_concept_masteries")
    for name in (
        "chk_learner_mastery_mistakes_object",
        "chk_learner_mastery_review_interval",
        "chk_learner_mastery_level",
    ):
        op.drop_constraint(name, "learner_concept_masteries", type_="check")
    for column in (
        "created_at",
        "mistake_pattern_summary",
        "consecutive_passes",
        "review_interval_days",
        "next_review_at",
        "mastery_level",
    ):
        op.drop_column("learner_concept_masteries", column)

    op.drop_index("idx_milestone_proofs_milestone_graded", table_name="milestone_proofs")
    op.drop_constraint("chk_milestone_proofs_grounding_object", "milestone_proofs", type_="check")
    for column in reversed(_PROOF_JSON_ARRAYS):
        op.drop_constraint(
            f"chk_milestone_proofs_{column}_array", "milestone_proofs", type_="check"
        )
    op.drop_constraint("chk_milestone_proofs_attempt_no", "milestone_proofs", type_="check")
    for column in ("graded_at", "next_attempt_allowed_at", "grounding_snapshot"):
        op.drop_column("milestone_proofs", column)
    for column in reversed(_PROOF_JSON_ARRAYS):
        op.drop_column("milestone_proofs", column)
    op.drop_column("milestone_proofs", "attempt_no")
