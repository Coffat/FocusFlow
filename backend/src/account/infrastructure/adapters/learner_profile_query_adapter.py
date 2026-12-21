import json
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from uuid6 import uuid7

from src.account.domain.services.learner_memory_scope import (
    memory_in_scope,
    resolve_memory_scope,
)
from src.account.domain.services.mastery_policy import (
    EvidenceType,
    MasteryEvidence,
    MasteryLevel,
    MasteryPolicy,
    MasteryState,
)
from src.account.infrastructure.orm.learner_memory_orm import (
    LearnerConceptMasteryORM,
    LearnerMemoryItemORM,
)
from src.account.infrastructure.orm.user_orm import LearnerProfileORM, UserORM
from src.account.public_api import (
    ConceptMasterySnapshotDTO,
    LearnerMemoryItemSnapshotDTO,
    LearnerMemoryQueryPort,
    LearnerMemoryScope,
    LearnerProfileDTO,
    LearnerProfileQueryPort,
)


def _format_readable_concept_name(concept_key: str) -> str:
    """Format non-milestone concept keys into human-readable labels."""
    cleaned = concept_key.strip()
    if cleaned.lower().startswith("concept:"):
        cleaned = cleaned[len("concept:") :].strip()
    if not cleaned:
        return ""
    words = cleaned.replace("_", " ").replace("-", " ").split()
    return " ".join(words) if words else cleaned


_MASTERY_POLICY = MasteryPolicy()


def _legacy_mastery_status(score: float) -> str:
    """Backward-compatible coarse status kept for existing API consumers."""
    if score >= 0.8:
        return "MASTERED"
    return "DEVELOPING" if score >= 0.5 else "NEEDS_REINFORCEMENT"


def _to_mastery_snapshot(
    row: LearnerConceptMasteryORM, *, concept_name: str
) -> ConceptMasterySnapshotDTO:
    score = float(row.mastery_score)
    return ConceptMasterySnapshotDTO(
        user_id=row.user_id,
        concept_id=row.concept_key,
        mastery_score=score,
        status=_legacy_mastery_status(score),
        evidence_count=int(row.evidence_count),
        concept_name=concept_name,
        last_evidence_type=str(row.last_evidence_type or ""),
        mastery_level=str(row.mastery_level or MasteryLevel.NOVICE.value),
        next_review_at=row.next_review_at,
        review_interval_days=int(row.review_interval_days or 0),
        mistake_pattern_summary={
            str(k): int(v) for k, v in dict(row.mistake_pattern_summary or {}).items()
        },
    )


def _mastery_state_from_row(row: LearnerConceptMasteryORM) -> MasteryState:
    return MasteryState(
        score=float(row.mastery_score),
        evidence_count=int(row.evidence_count),
        level=MasteryLevel(row.mastery_level or MasteryLevel.NOVICE.value),
        consecutive_passes=int(row.consecutive_passes or 0),
        review_interval_days=int(row.review_interval_days or 0),
        next_review_at=row.next_review_at,
        mistake_pattern_summary=dict(row.mistake_pattern_summary or {}),
    )


class LearnerProfileQueryAdapter(LearnerProfileQueryPort, LearnerMemoryQueryPort):
    """Cross-context adapter for Zimmerman SRL Learner Profile, Memory & Mastery (ADR-010).

    Returns persisted profile or cold-start defaults (opt_session_minutes=25,
    estimation_bias_beta=1.0, peak_productivity_slots={}) when no record exists.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_learner_profile(self, user_id: UUID) -> LearnerProfileDTO:
        stmt = select(LearnerProfileORM).where(LearnerProfileORM.user_id == user_id)
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        if row is None:
            return LearnerProfileDTO(
                user_id=user_id,
                opt_session_minutes=25,
                estimation_bias_beta=1.0,
                peak_productivity_slots={},
                is_cold_start=True,
            )

        raw_slots = row.peak_productivity_slots
        if isinstance(raw_slots, dict):
            slots_dict: dict[str, Any] = dict(raw_slots)
        elif isinstance(raw_slots, list):
            slots_dict = {"preferred_periods": list(raw_slots)}
        else:
            slots_dict = {}

        return LearnerProfileDTO(
            user_id=row.user_id,
            opt_session_minutes=int(row.optimal_focus_duration_mins),
            estimation_bias_beta=float(row.estimation_bias_factor),
            peak_productivity_slots=slots_dict,
            is_cold_start=bool(row.is_cold_start),
        )

    async def _is_memory_processing_allowed(self, user_id: UUID) -> bool:
        """PDPL: respect per-user opt-out (`learner_memory_enabled`) and `processing_restricted`."""
        stmt = select(UserORM.learner_memory_enabled, UserORM.processing_restricted).where(
            UserORM.id == user_id
        )
        row = (await self._session.execute(stmt)).one_or_none()
        if row is None:
            return True
        memory_enabled, restricted = row
        return bool(memory_enabled) and not bool(restricted)

    async def list_active_memory_items(
        self,
        user_id: UUID,
        limit: int = 20,
        *,
        scope: LearnerMemoryScope | None = None,
    ) -> list[LearnerMemoryItemSnapshotDTO]:
        if not await self._is_memory_processing_allowed(user_id):
            return []
        stmt = (
            select(LearnerMemoryItemORM)
            .where(
                LearnerMemoryItemORM.user_id == user_id,
                LearnerMemoryItemORM.status != "REJECTED",
            )
            .order_by(
                LearnerMemoryItemORM.confidence.desc(),
                LearnerMemoryItemORM.updated_at.desc(),
            )
        )
        if scope is None:
            stmt = stmt.limit(max(1, limit))
        rows = list((await self._session.execute(stmt)).scalars().all())
        if scope is not None:
            # Filter before applying the limit so other goals' memories cannot crowd out this goal's.
            rows = [
                row
                for row in rows
                if memory_in_scope(
                    resolve_memory_scope(
                        row.memory_key, row.value if isinstance(row.value, dict) else None
                    ),
                    goal_id=scope.goal_id,
                    roadmap_ids=scope.roadmap_ids,
                    milestone_ids=scope.milestone_ids,
                )
            ][: max(1, limit)]
        items: list[LearnerMemoryItemSnapshotDTO] = []
        for row in rows:
            val = row.value
            if isinstance(val, dict):
                parts: list[str] = []
                base_summary = str(val.get("summary") or val.get("value") or "").strip()
                if base_summary:
                    parts.append(base_summary)
                bottleneck_raw = val.get("bottleneck")
                if bottleneck_raw:
                    bottleneck_str = str(bottleneck_raw).strip()
                    if bottleneck_str:
                        parts.append(f"Điểm nghẽn: {bottleneck_str}")
                corrective_raw = val.get("corrective_action")
                if corrective_raw:
                    corrective_str = str(corrective_raw).strip()
                    if corrective_str:
                        parts.append(f"Cần củng cố: {corrective_str}")
                recs_raw = val.get("action_recommendations")
                if recs_raw:
                    if isinstance(recs_raw, (list, tuple)):
                        rec_text = "; ".join(str(r).strip() for r in recs_raw[:4] if str(r).strip())
                    else:
                        rec_text = str(recs_raw).strip()
                    if rec_text:
                        parts.append(f"Khuyến nghị: {rec_text}")
                val_str = " | ".join(parts) if parts else json.dumps(val, ensure_ascii=False)
                source_wf = str(val.get("source_workflow") or row.epistemic_level)
            else:
                val_str = str(val)
                source_wf = row.epistemic_level
            items.append(
                LearnerMemoryItemSnapshotDTO(
                    id=row.id,
                    user_id=row.user_id,
                    category=row.category,
                    memory_key=row.memory_key,
                    memory_value=val_str,
                    confidence=float(row.confidence),
                    source_workflow=source_wf,
                    status=row.status,
                )
            )
        return items

    async def list_concept_masteries(
        self,
        user_id: UUID,
        concept_ids: list[str] | None = None,
    ) -> list[ConceptMasterySnapshotDTO]:
        stmt = select(LearnerConceptMasteryORM).where(LearnerConceptMasteryORM.user_id == user_id)
        if concept_ids:
            stmt = stmt.where(LearnerConceptMasteryORM.concept_key.in_(concept_ids))
        stmt = stmt.order_by(LearnerConceptMasteryORM.updated_at.desc())
        rows = list((await self._session.execute(stmt)).scalars().all())
        if not rows:
            return []

        milestone_mem_keys = [
            f"prove_mode:{row.concept_key}"
            for row in rows
            if row.concept_key.startswith("milestone:")
        ]
        milestone_titles_by_ckey: dict[str, str] = {}
        if milestone_mem_keys:
            mem_stmt = select(LearnerMemoryItemORM).where(
                LearnerMemoryItemORM.user_id == user_id,
                LearnerMemoryItemORM.memory_key.in_(milestone_mem_keys),
            )
            mem_rows = list((await self._session.execute(mem_stmt)).scalars().all())
            for mem_row in mem_rows:
                if isinstance(mem_row.value, dict):
                    ms_title = str(mem_row.value.get("milestone_title") or "").strip()
                    if ms_title:
                        target_ckey = mem_row.memory_key.removeprefix("prove_mode:")
                        milestone_titles_by_ckey[target_ckey] = ms_title

        results: list[ConceptMasterySnapshotDTO] = []
        for row in rows:
            if row.concept_key.startswith("milestone:"):
                concept_name = milestone_titles_by_ckey.get(row.concept_key, "")
            else:
                concept_name = _format_readable_concept_name(row.concept_key)
            results.append(_to_mastery_snapshot(row, concept_name=concept_name))
        return results

    async def list_due_concept_reviews(
        self,
        user_id: UUID,
        *,
        now: datetime,
        limit: int = 20,
    ) -> list[ConceptMasterySnapshotDTO]:
        stmt = (
            select(LearnerConceptMasteryORM)
            .where(
                LearnerConceptMasteryORM.user_id == user_id,
                LearnerConceptMasteryORM.next_review_at.is_not(None),
                LearnerConceptMasteryORM.next_review_at <= now,
            )
            .order_by(LearnerConceptMasteryORM.next_review_at.asc())
            .limit(max(1, min(int(limit), 100)))
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        keys = [row.concept_key for row in rows]
        named = {dto.concept_id: dto for dto in await self.list_concept_masteries(user_id, keys)}
        return [named[row.concept_key] for row in rows if row.concept_key in named]

    async def list_system_concept_masteries(
        self,
        *,
        user_id: UUID | None = None,
        since: datetime | None = None,
    ) -> list[ConceptMasterySnapshotDTO]:
        """Read-only system-wide (or user-scoped) concept mastery snapshots for Admin Telemetry (UC-28)."""
        stmt = select(LearnerConceptMasteryORM)
        if user_id is not None:
            stmt = stmt.where(LearnerConceptMasteryORM.user_id == user_id)
        if since is not None:
            stmt = stmt.where(LearnerConceptMasteryORM.updated_at >= since)
        stmt = stmt.order_by(LearnerConceptMasteryORM.updated_at.desc())
        rows = list((await self._session.execute(stmt)).scalars().all())
        if not rows:
            return []

        results: list[ConceptMasterySnapshotDTO] = []
        for row in rows:
            concept_name = (
                ""
                if row.concept_key.startswith("milestone:")
                else _format_readable_concept_name(row.concept_key)
            )
            results.append(_to_mastery_snapshot(row, concept_name=concept_name))
        return results

    async def upsert_memory_and_mastery_feedback(
        self,
        user_id: UUID,
        *,
        memories: list[dict[str, Any]] | None = None,
        masteries: list[dict[str, Any]] | None = None,
    ) -> None:
        if not await self._is_memory_processing_allowed(user_id):
            return
        now = datetime.now(UTC)
        for mem in memories or []:
            key = str(mem.get("memory_key") or "").strip()[:160]
            if not key:
                continue
            existing = (
                await self._session.execute(
                    select(LearnerMemoryItemORM).where(
                        LearnerMemoryItemORM.user_id == user_id,
                        LearnerMemoryItemORM.memory_key == key,
                    )
                )
            ).scalar_one_or_none()
            if existing is not None and existing.status == "REJECTED":
                continue

            raw_cat = str(mem.get("category") or "BEHAVIOR").upper()
            category = (
                raw_cat
                if raw_cat in {"PREFERENCE", "BEHAVIOR", "KNOWLEDGE", "INTERACTION"}
                else "BEHAVIOR"
            )
            raw_ep = str(mem.get("epistemic_level") or "OBSERVED").upper()
            epistemic_level = (
                raw_ep if raw_ep in {"EXPLICIT", "OBSERVED", "INFERRED"} else "OBSERVED"
            )
            default_conf = 1.0 if epistemic_level == "EXPLICIT" else 0.75
            conf = max(0.0, min(1.0, float(mem.get("confidence", default_conf))))
            default_status = "CONFIRMED" if epistemic_level == "EXPLICIT" else "PENDING"
            status = str(mem.get("status") or default_status).upper()
            if epistemic_level == "EXPLICIT":
                conf = 1.0
                status = "CONFIRMED"
            val_payload = mem.get("value")
            if not isinstance(val_payload, dict):
                val_payload = {
                    "summary": str(mem.get("memory_value") or val_payload or ""),
                    "source_workflow": str(mem.get("source_workflow") or "EVALUATION"),
                }
            ev_list = list(mem.get("evidence") or [])
            if existing is None:
                row = LearnerMemoryItemORM(
                    id=uuid7(),
                    user_id=user_id,
                    memory_key=key,
                    value=val_payload,
                    category=category,
                    epistemic_level=epistemic_level,
                    confidence=conf,
                    sample_size=max(1, int(mem.get("sample_size", 1))),
                    evidence=ev_list,
                    observation_started_at=now,
                    observation_ended_at=now,
                    status=status,
                    created_at=now,
                    updated_at=now,
                )
                self._session.add(row)
            else:
                if existing.epistemic_level == "EXPLICIT" and epistemic_level in {
                    "OBSERVED",
                    "INFERRED",
                }:
                    continue
                existing.category = category
                existing.epistemic_level = epistemic_level
                existing.status = status
                existing.confidence = conf
                existing.value = val_payload
                existing.sample_size = int(existing.sample_size) + 1
                existing.evidence = [*list(existing.evidence or []), *ev_list][-20:]
                existing.observation_ended_at = now
                existing.updated_at = now

        for mast in masteries or []:
            concept_key = str(mast.get("concept_key") or mast.get("concept_id") or "").strip()[:160]
            if not concept_key:
                continue
            raw_ev_type = str(
                mast.get("last_evidence_type") or EvidenceType.PROVE_MODE.value
            ).upper()
            ev_type = (
                EvidenceType(raw_ev_type)
                if raw_ev_type in EvidenceType.__members__
                else EvidenceType.PROVE_MODE
            )
            raw_passed = mast.get("passed")
            evidence = MasteryEvidence(
                score=max(0.0, min(1.0, float(mast.get("mastery_score", 0.5)))),
                evidence_type=ev_type,
                passed=bool(raw_passed) if raw_passed is not None else None,
                mistake_categories=tuple(str(c) for c in (mast.get("mistake_categories") or ())),
            )
            existing_m = (
                await self._session.execute(
                    select(LearnerConceptMasteryORM).where(
                        LearnerConceptMasteryORM.user_id == user_id,
                        LearnerConceptMasteryORM.concept_key == concept_key,
                    )
                )
            ).scalar_one_or_none()
            previous = _mastery_state_from_row(existing_m) if existing_m is not None else None
            state = _MASTERY_POLICY.apply(previous, evidence, now=now)
            if existing_m is None:
                existing_m = LearnerConceptMasteryORM(
                    id=uuid7(),
                    user_id=user_id,
                    concept_key=concept_key,
                    created_at=now,
                )
                self._session.add(existing_m)
            existing_m.mastery_score = Decimal(f"{state.score:.4f}")
            existing_m.evidence_count = state.evidence_count
            existing_m.last_evidence_type = ev_type.value
            existing_m.mastery_level = state.level.value
            existing_m.consecutive_passes = state.consecutive_passes
            existing_m.review_interval_days = state.review_interval_days
            existing_m.next_review_at = state.next_review_at
            existing_m.mistake_pattern_summary = dict(state.mistake_pattern_summary)
            existing_m.updated_at = now

        await self._session.flush()

    async def get_by_user_id(self, user_id: UUID) -> LearnerProfileDTO:
        """Alias for get_learner_profile."""
        return await self.get_learner_profile(user_id)

    async def get_profile(self, user_id: UUID) -> LearnerProfileDTO:
        """Alias for get_learner_profile."""
        return await self.get_learner_profile(user_id)


SqlAlchemyLearnerProfileQueryAdapter = LearnerProfileQueryAdapter
