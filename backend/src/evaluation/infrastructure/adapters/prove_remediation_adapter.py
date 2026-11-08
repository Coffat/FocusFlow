"""Owner-scoped read of a graded Prove Mode attempt for remediation planning (UC-20)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.evaluation.infrastructure.orm.milestone_proof_orm import MilestoneProofORM
from src.evaluation.public_api import (
    ProveRemediationContextDTO,
    ProveRemediationQueryPort,
    register_prove_remediation_factory,
)


def _weakest_concepts(
    question_scores: list[dict[str, Any]], question_meta: list[dict[str, Any]]
) -> tuple[str, ...]:
    keys_by_q = {
        str(m.get("id")): [str(k) for k in (m.get("concept_keys") or []) if str(k).strip()]
        for m in question_meta
    }
    ratios: dict[str, list[float]] = {}
    for q in question_scores:
        max_points = int(q.get("max_points") or 0)
        if max_points <= 0:
            continue
        ratio = int(q.get("points") or 0) / max_points
        for key in keys_by_q.get(str(q.get("question_id")), []):
            ratios.setdefault(key, []).append(ratio)
    ranked = sorted(ratios, key=lambda k: sum(ratios[k]) / len(ratios[k]))
    return tuple(ranked[:3])


class ProveRemediationAdapter(ProveRemediationQueryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_remediation_context(
        self, *, user_id: UUID, proof_id: UUID
    ) -> ProveRemediationContextDTO | None:
        row = (
            await self._session.execute(
                select(MilestoneProofORM).where(
                    MilestoneProofORM.id == proof_id, MilestoneProofORM.user_id == user_id
                )
            )
        ).scalar_one_or_none()
        if row is None:
            return None
        meta = list(row.question_meta or [])
        scores = list(row.question_scores or [])
        weak_questions = {
            str(q.get("question_id"))
            for q in scores
            if int(q.get("points") or 0) < 0.7 * int(q.get("max_points") or 0)
        }
        focus_points = tuple(
            str(m.get("assessment_focus")).strip()
            for m in meta
            if str(m.get("id")) in weak_questions and str(m.get("assessment_focus") or "").strip()
        )
        return ProveRemediationContextDTO(
            proof_id=row.id,
            milestone_id=row.milestone_id,
            user_id=row.user_id,
            status=row.status,
            score=row.score,
            mistake_categories=tuple(
                dict.fromkeys(
                    str(m.get("category"))
                    for m in (row.mistake_taxonomy_json or [])
                    if m.get("category")
                )
            ),
            weakest_concepts=_weakest_concepts(scores, meta),
            focus_points=focus_points,
            corrective_action=row.corrective_action,
        )


def _factory(session: AsyncSession) -> ProveRemediationQueryPort:
    return ProveRemediationAdapter(session)


register_prove_remediation_factory(_factory)
