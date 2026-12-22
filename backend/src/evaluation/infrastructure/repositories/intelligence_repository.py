from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from uuid6 import uuid7

from src.account.public_api import create_user_query_port
from src.evaluation.application.ports.intelligence_repository_port import (
    DuplicateWeeklyReviewConflictError,
    EvaluationIntelligenceRepositoryPort,
)
from src.evaluation.domain.models.intelligence import MilestoneProof, WeeklyReview
from src.evaluation.infrastructure.orm.ai_review_orm import AIReviewORM
from src.evaluation.infrastructure.orm.milestone_proof_orm import MilestoneProofORM
from src.planning.public_api import create_planning_execution_bridge

_ALLOWED_CYCLES = frozenset({"WEEKLY", "MONTHLY"})


def _safe_cycle(cycle: str) -> str:
    if cycle not in _ALLOWED_CYCLES:
        raise ValueError(f"Unsupported review cycle: {cycle}")
    return cycle


class SqlAlchemyEvaluationIntelligenceRepository(EvaluationIntelligenceRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_proof(
        self,
        *,
        milestone_id: UUID,
        user_id: UUID,
        questions: list[dict[str, Any]],
        attempt_no: int = 1,
        question_meta: list[dict[str, Any]] | None = None,
        takeaway_alignment: list[dict[str, Any]] | None = None,
        grounding_snapshot: dict[str, Any] | None = None,
    ) -> MilestoneProof:
        proof = MilestoneProofORM(
            milestone_id=milestone_id,
            user_id=user_id,
            status="READY",
            questions=questions,
            attempt_no=max(1, int(attempt_no)),
            question_meta=list(question_meta or []),
            takeaway_alignment=list(takeaway_alignment or []),
            grounding_snapshot=dict(grounding_snapshot or {}),
        )
        self._session.add(proof)
        await self._session.flush()
        return self._to_milestone_proof(proof)

    @staticmethod
    def _to_milestone_proof(row: MilestoneProofORM) -> MilestoneProof:
        return MilestoneProof(
            id=row.id,
            milestone_id=row.milestone_id,
            user_id=row.user_id,
            status=row.status,
            questions=row.questions,
            answers=row.answers,
            score=row.score,
            confidence=float(row.confidence) if row.confidence is not None else None,
            corrective_action=row.corrective_action,
            created_at=row.created_at,
            submitted_at=row.submitted_at,
            attempt_no=row.attempt_no or 1,
            question_meta=list(row.question_meta or []),
            question_scores=list(row.question_scores or []),
            answer_evidence=list(row.answer_evidence or []),
            mistake_taxonomy=list(row.mistake_taxonomy_json or []),
            takeaway_alignment=list(row.takeaway_alignment or []),
            grounding_snapshot=dict(row.grounding_snapshot or {}),
            next_attempt_allowed_at=row.next_attempt_allowed_at,
            graded_at=row.graded_at,
        )

    async def list_milestone_attempts(
        self, milestone_id: UUID, user_id: UUID
    ) -> list[MilestoneProof]:
        result = await self._session.execute(
            select(MilestoneProofORM)
            .where(
                MilestoneProofORM.milestone_id == milestone_id,
                MilestoneProofORM.user_id == user_id,
            )
            .order_by(MilestoneProofORM.created_at.asc())
        )
        return [self._to_milestone_proof(row) for row in result.scalars().all()]

    async def get_owned_proof(self, proof_id: UUID, user_id: UUID) -> MilestoneProof | None:
        result = await self._session.execute(
            select(MilestoneProofORM).where(
                MilestoneProofORM.id == proof_id,
                MilestoneProofORM.user_id == user_id,
            )
        )
        row = result.scalar_one_or_none()
        if row is None:
            return None
        return self._to_milestone_proof(row)

    async def get_latest_milestone_proof(
        self, milestone_id: UUID, user_id: UUID
    ) -> MilestoneProof | None:
        result = await self._session.execute(
            select(MilestoneProofORM)
            .where(
                MilestoneProofORM.milestone_id == milestone_id,
                MilestoneProofORM.user_id == user_id,
            )
            .order_by(MilestoneProofORM.created_at.desc())
            .limit(1)
        )
        row = result.scalar_one_or_none()
        if row is None:
            return None
        return self._to_milestone_proof(row)

    async def list_milestone_proofs(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        limit: int = 20,
    ) -> list[MilestoneProof]:
        safe_limit = max(1, min(int(limit), 100))
        stmt = select(MilestoneProofORM).where(MilestoneProofORM.user_id == user_id)
        if roadmap_id is not None:
            milestones = await create_planning_execution_bridge(
                self._session
            ).get_milestones_context([roadmap_id])
            if not milestones:
                return []
            stmt = stmt.where(MilestoneProofORM.milestone_id.in_(list(milestones.keys())))
        stmt = stmt.order_by(MilestoneProofORM.created_at.desc()).limit(safe_limit)
        rows = list((await self._session.execute(stmt)).scalars().all())
        return [self._to_milestone_proof(row) for row in rows]

    async def save_proof(self, proof: MilestoneProof) -> None:
        row = await self._session.get(MilestoneProofORM, proof.id)
        if row is None:
            raise LookupError("proof not found")
        row.status = proof.status
        row.answers = proof.answers
        row.score = proof.score
        row.confidence = Decimal(str(proof.confidence)) if proof.confidence is not None else None
        row.corrective_action = proof.corrective_action
        row.submitted_at = proof.submitted_at
        row.question_scores = list(proof.question_scores)
        row.answer_evidence = list(proof.answer_evidence)
        row.mistake_taxonomy_json = list(proof.mistake_taxonomy)
        row.takeaway_alignment = list(proof.takeaway_alignment)
        row.next_attempt_allowed_at = proof.next_attempt_allowed_at
        row.graded_at = proof.graded_at
        await self._session.flush()

    async def _resolve_zone(self, user_id: UUID, user_timezone: str | None) -> ZoneInfo:
        name = (user_timezone or "").strip() or None
        if not name:
            snapshot = await create_user_query_port(self._session).get_user_by_id(user_id)
            name = snapshot.timezone if snapshot is not None else None
        try:
            return ZoneInfo(name or "Asia/Ho_Chi_Minh")
        except (ZoneInfoNotFoundError, ValueError):
            return ZoneInfo("UTC")

    async def get_proof_metrics(
        self,
        user_id: UUID,
        *,
        milestone_ids: list[UUID],
        period_start: date,
        period_end: date,
        user_timezone: str | None = None,
    ) -> dict[str, Any]:
        """Graded proofs of the given milestones whose local grading timestamp falls inside the period."""
        if not milestone_ids:
            return {
                "proofs_count": 0,
                "proofs_passed_count": 0,
                "avg_proof_score": None,
                "avg_proof_confidence": None,
            }
        tz = await self._resolve_zone(user_id, user_timezone)
        start_dt = datetime.combine(period_start, time.min, tzinfo=tz).astimezone(UTC)
        end_dt = datetime.combine(period_end + timedelta(days=1), time.min, tzinfo=tz).astimezone(
            UTC
        )
        graded_ts = func.coalesce(MilestoneProofORM.graded_at, MilestoneProofORM.submitted_at)
        stmt = select(
            func.count(MilestoneProofORM.id),
            func.count(MilestoneProofORM.id).filter(MilestoneProofORM.status == "PASSED"),
            func.avg(MilestoneProofORM.score),
            func.avg(MilestoneProofORM.confidence),
        ).where(
            MilestoneProofORM.user_id == user_id,
            MilestoneProofORM.milestone_id.in_(milestone_ids),
            MilestoneProofORM.score.is_not(None),
            graded_ts >= start_dt,
            graded_ts < end_dt,
        )
        row = (await self._session.execute(stmt)).one()
        return {
            "proofs_count": int(row[0] or 0),
            "proofs_passed_count": int(row[1] or 0),
            "avg_proof_score": round(float(row[2]), 1) if row[2] is not None else None,
            "avg_proof_confidence": round(float(row[3]), 4) if row[3] is not None else None,
        }

    async def get_previous_review(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID,
        cycle: str,
        before: date,
    ) -> WeeklyReview | None:
        """Most recent review of `cycle` whose period ended before `before` (follow-up source)."""
        result = await self._session.execute(
            select(AIReviewORM)
            .where(
                AIReviewORM.user_id == user_id,
                AIReviewORM.roadmap_id == roadmap_id,
                AIReviewORM.review_cycle == cycle,
                AIReviewORM.period_end < before,
            )
            .order_by(AIReviewORM.period_end.desc())
            .limit(1)
        )
        row = result.scalar_one_or_none()
        return self._to_weekly_review(row) if row is not None else None

    async def list_reviews_in_range(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID,
        cycle: str,
        start: date,
        end: date,
    ) -> list[WeeklyReview]:
        """Reviews of `cycle` whose period lies fully inside [start, end], oldest first."""
        result = await self._session.execute(
            select(AIReviewORM)
            .where(
                AIReviewORM.user_id == user_id,
                AIReviewORM.roadmap_id == roadmap_id,
                AIReviewORM.review_cycle == cycle,
                AIReviewORM.period_start >= start,
                AIReviewORM.period_end <= end,
            )
            .order_by(AIReviewORM.period_start.asc())
        )
        return [self._to_weekly_review(row) for row in result.scalars().all()]

    async def get_user_proof_metrics(self, user_id: UUID) -> dict[str, Any]:
        stmt = select(
            func.count(MilestoneProofORM.id),
            func.avg(MilestoneProofORM.score),
            func.avg(MilestoneProofORM.confidence),
        ).where(
            MilestoneProofORM.user_id == user_id,
            MilestoneProofORM.submitted_at.is_not(None),
        )
        row = (await self._session.execute(stmt)).one()
        count = int(row[0] or 0)
        avg_score = round(float(row[1]), 1) if row[1] is not None else None
        avg_conf = round(float(row[2]), 4) if row[2] is not None else None
        return {
            "proofs_count": count,
            "avg_proof_score": avg_score,
            "avg_proof_confidence": avg_conf,
        }

    @staticmethod
    def _to_weekly_review(row: AIReviewORM) -> WeeklyReview:
        assert row.period_start is not None and row.period_end is not None
        return WeeklyReview(
            id=row.id,
            roadmap_id=row.roadmap_id,
            user_id=row.user_id,
            period_start=row.period_start,
            period_end=row.period_end,
            quantitative_summary=row.quantitative_summary,
            strengths_feedback=row.strengths_feedback,
            bottlenecks_feedback=row.bottlenecks_feedback,
            action_recommendations=row.action_recommendations,
            user_reflection_payload=row.user_reflection_payload,
            generated_at=row.generated_at,
            review_cycle=row.review_cycle,
            action_items=list(row.action_items or []),
            action_followup=list(row.action_followup or []),
            model_used=row.model_used,
        )

    async def get_weekly_review_for_period(
        self,
        roadmap_id: UUID,
        period_start: date,
        period_end: date,
        cycle: str = "WEEKLY",
    ) -> WeeklyReview | None:
        result = await self._session.execute(
            select(AIReviewORM)
            .where(
                AIReviewORM.roadmap_id == roadmap_id,
                AIReviewORM.review_cycle == cycle,
                AIReviewORM.period_start == period_start,
                AIReviewORM.period_end == period_end,
            )
            .order_by(AIReviewORM.generated_at.desc())
            .limit(1)
        )
        row = result.scalar_one_or_none()
        if row is None or row.period_start is None or row.period_end is None:
            return None
        return self._to_weekly_review(row)

    async def create_weekly_review(
        self,
        *,
        roadmap_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        reflection: dict[str, Any],
        quantitative_summary: dict[str, Any] | None = None,
        strengths_feedback: str | None = None,
        bottlenecks_feedback: str | None = None,
        action_recommendations: str | None = None,
        model_used: str = "deterministic-fallback",
        cycle: str = "WEEKLY",
    ) -> WeeklyReview:
        summary_payload = (
            dict(quantitative_summary)
            if quantitative_summary is not None
            else {
                "source": "deterministic_features",
                "period_days": (period_end - period_start).days + 1,
            }
        )
        default_strengths = (
            strengths_feedback or "Duy trì nhịp học đều và tiếp tục ghi lại takeaway có bằng chứng."
        )
        default_bottlenecks = (
            bottlenecks_feedback
            or "Chưa đủ dữ liệu phiên học hoặc nhiệm vụ trong kỳ để xác định nút thắt định lượng."
        )
        default_actions = (
            action_recommendations
            or "Ưu tiên một phiên kiểm tra kiến thức cho khái niệm cần củng cố nhất."
        )
        bind = self._session.get_bind() if hasattr(self._session, "get_bind") else None
        dialect_name = getattr(getattr(bind, "dialect", None), "name", None)
        if dialect_name == "postgresql":
            review_id = uuid7()
            now = datetime.now(UTC)
            stmt = (
                pg_insert(AIReviewORM)
                .values(
                    id=review_id,
                    roadmap_id=roadmap_id,
                    user_id=user_id,
                    review_cycle=cycle,
                    period_start=period_start,
                    period_end=period_end,
                    quantitative_summary=summary_payload,
                    strengths_feedback=default_strengths,
                    bottlenecks_feedback=default_bottlenecks,
                    action_recommendations=default_actions,
                    user_reflection_payload=reflection,
                    model_used=model_used[:100],
                    generated_at=now,
                    created_at=now,
                    updated_at=now,
                )
                .on_conflict_do_nothing(
                    index_elements=["roadmap_id", "period_start", "period_end"],
                    index_where=text(f"review_cycle = '{_safe_cycle(cycle)}'"),
                )
                .returning(AIReviewORM.id)
            )
            inserted_id = (await self._session.execute(stmt)).scalar_one_or_none()
            if inserted_id is None:
                existing = await self.get_weekly_review_for_period(
                    roadmap_id, period_start, period_end, cycle
                )
                raise DuplicateWeeklyReviewConflictError(existing_review=existing)
            row = await self._session.get(AIReviewORM, inserted_id)
            if row is None:
                existing = await self.get_weekly_review_for_period(
                    roadmap_id, period_start, period_end, cycle
                )
                if existing is not None:
                    raise DuplicateWeeklyReviewConflictError(existing_review=existing)
                raise RuntimeError("Inserted weekly review could not be reloaded")
            return self._to_weekly_review(row)

        review = AIReviewORM(
            roadmap_id=roadmap_id,
            user_id=user_id,
            review_cycle=cycle,
            period_start=period_start,
            period_end=period_end,
            quantitative_summary=summary_payload,
            strengths_feedback=default_strengths,
            bottlenecks_feedback=default_bottlenecks,
            action_recommendations=default_actions,
            user_reflection_payload=reflection,
            model_used=model_used[:100],
        )
        try:
            async with self._session.begin_nested():
                self._session.add(review)
                await self._session.flush()
        except IntegrityError as exc:
            existing = await self.get_weekly_review_for_period(
                roadmap_id, period_start, period_end, cycle=review.review_cycle
            )
            raise DuplicateWeeklyReviewConflictError(existing_review=existing) from exc
        return self._to_weekly_review(review)

    async def save_weekly_review(
        self,
        review: WeeklyReview,
        *,
        model_used: str = "deterministic-fallback",
    ) -> None:
        row = await self._session.get(AIReviewORM, review.id)
        if row is None:
            return
        row.strengths_feedback = review.strengths_feedback
        row.bottlenecks_feedback = review.bottlenecks_feedback
        row.action_recommendations = review.action_recommendations
        row.quantitative_summary = dict(review.quantitative_summary)
        row.action_items = list(review.action_items)
        row.action_followup = list(review.action_followup)
        row.model_used = model_used[:100]
        await self._session.flush()

    async def latest_weekly_review(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        cycle: str = "WEEKLY",
    ) -> WeeklyReview | None:
        conditions = [
            AIReviewORM.user_id == user_id,
            AIReviewORM.review_cycle == cycle,
        ]
        if roadmap_id is not None:
            conditions.append(AIReviewORM.roadmap_id == roadmap_id)
        result = await self._session.execute(
            select(AIReviewORM)
            .where(*conditions)
            .order_by(AIReviewORM.generated_at.desc())
            .limit(1)
        )
        row = result.scalar_one_or_none()
        if row is None or row.period_start is None or row.period_end is None:
            return None
        return self._to_weekly_review(row)

    async def list_weekly_reviews(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        limit: int = 12,
        cycle: str = "WEEKLY",
    ) -> list[WeeklyReview]:
        safe_limit = max(1, min(int(limit), 50))
        conditions = [
            AIReviewORM.user_id == user_id,
            AIReviewORM.review_cycle == cycle,
            AIReviewORM.period_start.is_not(None),
            AIReviewORM.period_end.is_not(None),
        ]
        if roadmap_id is not None:
            conditions.append(AIReviewORM.roadmap_id == roadmap_id)
        result = await self._session.execute(
            select(AIReviewORM)
            .where(*conditions)
            .order_by(AIReviewORM.generated_at.desc())
            .limit(safe_limit)
        )
        rows = list(result.scalars().all())
        return [
            self._to_weekly_review(row)
            for row in rows
            if row.period_start is not None and row.period_end is not None
        ]
