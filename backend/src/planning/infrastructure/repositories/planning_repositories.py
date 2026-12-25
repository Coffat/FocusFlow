from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.planning.application.ports.planning_repository_ports import (
    GoalRepositoryPort,
    MilestoneRepositoryPort,
    OfficialScheduleRepositoryPort,
    RoadmapRepositoryPort,
    ScheduleProposalRepositoryPort,
)
from src.planning.domain.models.goal import Goal, GoalStatus
from src.planning.domain.models.milestone import Milestone, MilestoneProofStatus, MilestoneStatus
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.models.schedule import (
    OfficialSchedule,
    ScheduleProposal,
    ScheduleProposalStatus,
    ScheduleProposalType,
)
from src.planning.infrastructure.orm.planning_orm import (
    GoalORM,
    MilestoneORM,
    OfficialScheduleORM,
    RoadmapORM,
    ScheduleProposalORM,
)


def _ensure_utc(dt: datetime) -> datetime:
    if dt == datetime.min:
        return datetime.now(UTC)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


class SqlAlchemyGoalRepository(GoalRepositoryPort):
    """Repository for `Goal` aggregate (add/flush only, never commit)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: GoalORM) -> Goal:
        return Goal(
            id=row.id,
            user_id=row.user_id,
            title=row.title,
            raw_description=row.raw_description,
            target_date=row.target_date,
            status=GoalStatus(row.status),
            prior_knowledge_level=getattr(row, "prior_knowledge_level", "BEGINNER") or "BEGINNER",
            clarification_context=getattr(row, "clarification_context", None),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def save(self, goal: Goal) -> Goal:
        row = await self._session.get(GoalORM, goal.id)
        now = _ensure_utc(goal.updated_at)
        created = _ensure_utc(goal.created_at)
        raw_desc = goal.raw_description if goal.raw_description is not None else goal.title

        if row is None:
            row = GoalORM(
                id=goal.id,
                user_id=goal.user_id,
                title=goal.title,
                raw_description=raw_desc,
                target_date=goal.target_date,
                status=goal.status.value,
                prior_knowledge_level=goal.prior_knowledge_level,
                clarification_context=goal.clarification_context,
                created_at=created,
                updated_at=now,
            )
            self._session.add(row)
        else:
            row.title = goal.title
            row.raw_description = raw_desc
            row.target_date = goal.target_date
            row.status = goal.status.value
            row.prior_knowledge_level = goal.prior_knowledge_level
            row.clarification_context = goal.clarification_context
            row.updated_at = now

        await self._session.flush()
        return self._to_domain(row)

    async def get_by_id(self, goal_id: UUID) -> Goal | None:
        row = await self._session.get(GoalORM, goal_id)
        if row is None:
            return None
        return self._to_domain(row)

    async def get_by_id_for_user(self, goal_id: UUID, user_id: UUID) -> Goal | None:
        stmt = select(GoalORM).where(GoalORM.id == goal_id, GoalORM.user_id == user_id)
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        if row is None:
            return None
        return self._to_domain(row)

    async def list_by_user_id(self, user_id: UUID) -> list[Goal]:
        stmt = select(GoalORM).where(GoalORM.user_id == user_id).order_by(GoalORM.created_at.desc())
        rows = list((await self._session.execute(stmt)).scalars().all())
        return [self._to_domain(r) for r in rows]


class SqlAlchemyRoadmapRepository(RoadmapRepositoryPort):
    """Repository for `Roadmap` aggregate (add/flush only, never commit)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: RoadmapORM) -> Roadmap:
        raw_budget = getattr(row, "weekly_reschedule_budget", None)
        raw_used = getattr(row, "weekly_reschedule_used", None)
        return Roadmap(
            id=row.id,
            user_id=row.user_id,
            goal_id=row.goal_id,
            title=row.title,
            description=row.description,
            status=RoadmapStatus(row.status),
            start_date=row.start_date,
            target_date=row.target_date,
            weekly_reschedule_budget=int(raw_budget) if raw_budget is not None else 3,
            weekly_reschedule_used=int(raw_used) if raw_used is not None else 0,
            budget_week_start=getattr(row, "budget_week_start", None),
            last_study_activity_at=getattr(row, "last_study_activity_at", None),
            reset_ritual_count=int(getattr(row, "reset_ritual_count", 0) or 0),
            planning_metadata=dict(getattr(row, "planning_metadata", {}) or {}),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def save(self, roadmap: Roadmap) -> Roadmap:
        row = await self._session.get(RoadmapORM, roadmap.id)
        now = _ensure_utc(roadmap.updated_at)
        created = _ensure_utc(roadmap.created_at)

        if row is None:
            row = RoadmapORM(
                id=roadmap.id,
                user_id=roadmap.user_id,
                goal_id=roadmap.goal_id,
                title=roadmap.title,
                description=roadmap.description,
                status=roadmap.status.value,
                start_date=roadmap.start_date,
                target_date=roadmap.target_date,
                weekly_reschedule_budget=roadmap.weekly_reschedule_budget,
                weekly_reschedule_used=roadmap.weekly_reschedule_used,
                budget_week_start=roadmap.budget_week_start,
                last_study_activity_at=roadmap.last_study_activity_at,
                reset_ritual_count=roadmap.reset_ritual_count,
                planning_metadata=dict(roadmap.planning_metadata),
                created_at=created,
                updated_at=now,
            )
            self._session.add(row)
        else:
            row.title = roadmap.title
            row.description = roadmap.description
            row.status = roadmap.status.value
            row.start_date = roadmap.start_date
            row.target_date = roadmap.target_date
            row.weekly_reschedule_budget = roadmap.weekly_reschedule_budget
            row.weekly_reschedule_used = roadmap.weekly_reschedule_used
            row.budget_week_start = roadmap.budget_week_start
            row.last_study_activity_at = roadmap.last_study_activity_at
            row.reset_ritual_count = roadmap.reset_ritual_count
            row.planning_metadata = dict(roadmap.planning_metadata)
            row.updated_at = now

        await self._session.flush()
        return self._to_domain(row)

    async def get_by_id(self, roadmap_id: UUID) -> Roadmap | None:
        row = await self._session.get(RoadmapORM, roadmap_id)
        if row is None:
            return None
        return self._to_domain(row)

    async def get_by_id_for_user(
        self,
        roadmap_id: UUID,
        user_id: UUID,
        *,
        for_update: bool = False,
    ) -> Roadmap | None:
        stmt = select(RoadmapORM).where(
            RoadmapORM.id == roadmap_id,
            RoadmapORM.user_id == user_id,
        )
        if for_update:
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        if row is None:
            return None
        return self._to_domain(row)

    async def list_by_user_id(
        self,
        user_id: UUID,
        *,
        status: str | None = None,
        for_update: bool = False,
    ) -> list[Roadmap]:
        stmt = select(RoadmapORM).where(RoadmapORM.user_id == user_id)
        if status is not None:
            stmt = stmt.where(RoadmapORM.status == status.strip().upper())
        if for_update:
            # Deterministic ORDER BY id prevents cross-roadmap deadlocks under concurrent Apply/Resume
            stmt = (
                stmt.order_by(RoadmapORM.id.asc())
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        else:
            stmt = stmt.order_by(
                RoadmapORM.target_date.asc().nulls_last(),
                RoadmapORM.created_at.desc(),
            )
        rows = list((await self._session.execute(stmt)).scalars().all())
        return [self._to_domain(r) for r in rows]

    async def count_active_by_user_id(
        self,
        user_id: UUID,
        *,
        exclude_roadmap_id: UUID | None = None,
    ) -> int:
        stmt = select(func.count(RoadmapORM.id)).where(
            RoadmapORM.user_id == user_id,
            RoadmapORM.status == RoadmapStatus.ACTIVE.value,
        )
        if exclude_roadmap_id is not None:
            stmt = stmt.where(RoadmapORM.id != exclude_roadmap_id)
        count = (await self._session.execute(stmt)).scalar_one()
        return int(count or 0)


class SqlAlchemyMilestoneRepository(MilestoneRepositoryPort):
    """Repository for `Milestone` entities (add/flush only, never commit)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: MilestoneORM) -> Milestone:
        raw_phase_order = getattr(row, "phase_order", None)
        return Milestone(
            id=row.id,
            roadmap_id=row.roadmap_id,
            sequence_order=row.sequence_order,
            title=row.title,
            description=row.description,
            phase_name=getattr(row, "phase_name", None),
            phase_order=int(raw_phase_order) if raw_phase_order is not None else None,
            learning_outcomes=tuple(getattr(row, "learning_outcomes", []) or []),
            completion_criteria=getattr(row, "completion_criteria", None),
            estimated_effort_minutes=int(getattr(row, "estimated_effort_minutes", 60) or 60),
            required_concepts=tuple(getattr(row, "required_concepts", []) or []),
            unverified_concepts=tuple(getattr(row, "unverified_concepts", []) or []),
            prerequisite_milestone_ids=tuple(
                UUID(str(item)) for item in (getattr(row, "prerequisite_milestone_ids", []) or [])
            ),
            status=MilestoneStatus(row.status),
            proof_status=MilestoneProofStatus(row.proof_status or "UNVERIFIED"),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def get_by_id(self, milestone_id: UUID) -> Milestone | None:
        row = await self._session.get(MilestoneORM, milestone_id)
        return self._to_domain(row) if row is not None else None

    async def save_proof_status(self, milestone: Milestone) -> None:
        """Persist only the Prove Mode verdict (never touches structure or ordering)."""
        row = await self._session.get(MilestoneORM, milestone.id)
        if row is None:
            raise LookupError("milestone not found")
        row.proof_status = milestone.proof_status.value
        row.updated_at = _ensure_utc(milestone.updated_at)
        await self._session.flush()

    async def save_many(
        self,
        roadmap_id: UUID,
        milestones: Sequence[Milestone],
    ) -> list[Milestone]:
        keep_ids = {m.id for m in milestones}
        existing_stmt = select(MilestoneORM).where(MilestoneORM.roadmap_id == roadmap_id)
        existing_rows = list((await self._session.execute(existing_stmt)).scalars().all())
        existing_map: dict[UUID, MilestoneORM] = {r.id: r for r in existing_rows}

        remove_ids = [r.id for r in existing_rows if r.id not in keep_ids]
        if remove_ids:
            await self._session.execute(delete(MilestoneORM).where(MilestoneORM.id.in_(remove_ids)))
            await self._session.flush()

        saved_rows: list[MilestoneORM] = []
        for idx, m in enumerate(milestones, start=1):
            seq = m.sequence_order if m.sequence_order >= 1 else idx
            now = _ensure_utc(m.updated_at)
            created = _ensure_utc(m.created_at)
            if m.id in existing_map:
                row = existing_map[m.id]
                row.sequence_order = seq
                row.title = m.title
                row.description = m.description
                row.phase_name = m.phase_name
                row.phase_order = m.phase_order
                row.learning_outcomes = list(m.learning_outcomes)
                row.completion_criteria = m.completion_criteria
                row.estimated_effort_minutes = m.estimated_effort_minutes
                row.required_concepts = list(m.required_concepts)
                row.unverified_concepts = list(m.unverified_concepts)
                row.prerequisite_milestone_ids = [
                    str(item) for item in m.prerequisite_milestone_ids
                ]
                row.status = m.status.value
                row.updated_at = now
            else:
                row = MilestoneORM(
                    id=m.id,
                    roadmap_id=roadmap_id,
                    sequence_order=seq,
                    title=m.title,
                    description=m.description,
                    phase_name=m.phase_name,
                    phase_order=m.phase_order,
                    learning_outcomes=list(m.learning_outcomes),
                    completion_criteria=m.completion_criteria,
                    estimated_effort_minutes=m.estimated_effort_minutes,
                    required_concepts=list(m.required_concepts),
                    unverified_concepts=list(m.unverified_concepts),
                    prerequisite_milestone_ids=[str(item) for item in m.prerequisite_milestone_ids],
                    status=m.status.value,
                    created_at=created,
                    updated_at=now,
                )
                self._session.add(row)
            saved_rows.append(row)

        await self._session.flush()
        saved_rows.sort(key=lambda r: r.sequence_order)
        return [self._to_domain(r) for r in saved_rows]

    async def list_by_roadmap_id(self, roadmap_id: UUID) -> list[Milestone]:
        stmt = (
            select(MilestoneORM)
            .where(MilestoneORM.roadmap_id == roadmap_id)
            .order_by(MilestoneORM.sequence_order.asc())
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        return [self._to_domain(r) for r in rows]

    async def approve_all_for_roadmap(
        self,
        roadmap_id: UUID,
        now: datetime,
    ) -> list[Milestone]:
        effective_now = _ensure_utc(now)
        stmt = (
            select(MilestoneORM)
            .where(MilestoneORM.roadmap_id == roadmap_id)
            .order_by(MilestoneORM.sequence_order.asc())
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        for row in rows:
            if row.status == MilestoneStatus.PENDING.value:
                row.status = MilestoneStatus.APPROVED.value
                row.updated_at = effective_now
        await self._session.flush()
        return [self._to_domain(r) for r in rows]


class SqlAlchemyScheduleProposalRepository(ScheduleProposalRepositoryPort):
    """Repository for `ScheduleProposal` aggregate (add/flush only, never commit)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: ScheduleProposalORM) -> ScheduleProposal:
        return ScheduleProposal(
            id=row.id,
            roadmap_id=row.roadmap_id,
            user_id=row.user_id,
            proposal_data=dict(row.proposal_data or {}),
            proposal_type=ScheduleProposalType(row.proposal_type),
            original_proposal_data=dict(row.original_proposal_data or {}),
            user_edit_count=row.user_edit_count,
            pedagogical_warnings=list(row.pedagogical_warnings or []),
            status=ScheduleProposalStatus(row.status),
            applied_at=row.applied_at,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def discard_existing_drafts(
        self,
        roadmap_id: UUID,
        now: datetime,
        *,
        created_before: datetime | None = None,
    ) -> int:
        effective_now = _ensure_utc(now)
        stmt = (
            update(ScheduleProposalORM)
            .where(
                ScheduleProposalORM.roadmap_id == roadmap_id,
                ScheduleProposalORM.status == ScheduleProposalStatus.DRAFT.value,
                # Revision drafts live in their own lane (see discard_revision_drafts).
                ScheduleProposalORM.proposal_type != ScheduleProposalType.REVISION_INSERT.value,
            )
            .values(
                status=ScheduleProposalStatus.DISCARDED.value,
                updated_at=effective_now,
            )
        )
        if created_before is not None:
            stmt = stmt.where(ScheduleProposalORM.created_at < _ensure_utc(created_before))
        res = await self._session.execute(stmt)
        await self._session.flush()
        return int(res.rowcount or 0)  # type: ignore[attr-defined]

    async def save(self, proposal: ScheduleProposal) -> ScheduleProposal:
        row = await self._session.get(ScheduleProposalORM, proposal.id)
        now = _ensure_utc(proposal.updated_at)
        created = _ensure_utc(proposal.created_at)

        if row is None:
            row = ScheduleProposalORM(
                id=proposal.id,
                roadmap_id=proposal.roadmap_id,
                user_id=proposal.user_id,
                proposal_data=dict(proposal.proposal_data),
                proposal_type=proposal.proposal_type.value,
                original_proposal_data=dict(proposal.original_proposal_data),
                user_edit_count=proposal.user_edit_count,
                pedagogical_warnings=list(proposal.pedagogical_warnings),
                status=proposal.status.value,
                applied_at=proposal.applied_at,
                created_at=created,
                updated_at=now,
            )
            self._session.add(row)
        else:
            row.proposal_data = dict(proposal.proposal_data)
            row.proposal_type = proposal.proposal_type.value
            row.original_proposal_data = dict(proposal.original_proposal_data)
            row.user_edit_count = proposal.user_edit_count
            row.pedagogical_warnings = list(proposal.pedagogical_warnings)
            row.status = proposal.status.value
            row.applied_at = proposal.applied_at
            row.updated_at = now

        await self._session.flush()
        return self._to_domain(row)

    async def get_by_id(
        self,
        proposal_id: UUID,
        *,
        for_update: bool = False,
    ) -> ScheduleProposal | None:
        if for_update:
            stmt = (
                select(ScheduleProposalORM)
                .where(ScheduleProposalORM.id == proposal_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            row = (await self._session.execute(stmt)).scalar_one_or_none()
        else:
            row = await self._session.get(ScheduleProposalORM, proposal_id)
        if row is None:
            return None
        return self._to_domain(row)

    async def get_current_draft(self, roadmap_id: UUID) -> ScheduleProposal | None:
        stmt = select(ScheduleProposalORM).where(
            ScheduleProposalORM.roadmap_id == roadmap_id,
            ScheduleProposalORM.status == ScheduleProposalStatus.DRAFT.value,
            ScheduleProposalORM.proposal_type != ScheduleProposalType.REVISION_INSERT.value,
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        if row is None:
            return None
        return self._to_domain(row)

    async def list_revision_drafts(self, roadmap_id: UUID) -> list[ScheduleProposal]:
        stmt = (
            select(ScheduleProposalORM)
            .where(
                ScheduleProposalORM.roadmap_id == roadmap_id,
                ScheduleProposalORM.status == ScheduleProposalStatus.DRAFT.value,
                ScheduleProposalORM.proposal_type == ScheduleProposalType.REVISION_INSERT.value,
            )
            .order_by(ScheduleProposalORM.created_at.desc())
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        return [self._to_domain(row) for row in rows]

    async def discard_revision_drafts(
        self, roadmap_id: UUID, source_ref: str, now: datetime
    ) -> int:
        stmt = (
            update(ScheduleProposalORM)
            .where(
                ScheduleProposalORM.roadmap_id == roadmap_id,
                ScheduleProposalORM.status == ScheduleProposalStatus.DRAFT.value,
                ScheduleProposalORM.proposal_type == ScheduleProposalType.REVISION_INSERT.value,
                ScheduleProposalORM.proposal_data["source_ref"].astext == source_ref,
            )
            .values(status=ScheduleProposalStatus.DISCARDED.value, updated_at=_ensure_utc(now))
        )
        res = await self._session.execute(stmt)
        await self._session.flush()
        return int(res.rowcount or 0)  # type: ignore[attr-defined]

    async def list_by_roadmap_id(self, roadmap_id: UUID) -> list[ScheduleProposal]:
        stmt = (
            select(ScheduleProposalORM)
            .where(
                ScheduleProposalORM.roadmap_id == roadmap_id,
                ScheduleProposalORM.proposal_type != ScheduleProposalType.REVISION_INSERT.value,
            )
            .order_by(
                ScheduleProposalORM.applied_at.desc().nulls_last(),
                ScheduleProposalORM.updated_at.desc(),
                ScheduleProposalORM.created_at.desc(),
            )
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        return [self._to_domain(row) for row in rows]


class SqlAlchemyOfficialScheduleRepository(OfficialScheduleRepositoryPort):
    """Repository for `OfficialSchedule` aggregate (add/flush only, never commit)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: OfficialScheduleORM) -> OfficialSchedule:
        return OfficialSchedule(
            id=row.id,
            roadmap_id=row.roadmap_id,
            total_sessions=row.total_sessions,
            total_planned_minutes=row.total_planned_minutes,
            buffer_minutes_per_week=int(getattr(row, "buffer_minutes_per_week", 60) or 60),
            recovery_window_days=int(getattr(row, "recovery_window_days", 7) or 7),
            daily_workload_cap_minutes=int(getattr(row, "daily_workload_cap_minutes", 180) or 180),
            stability_weight=float(getattr(row, "stability_weight", 0.8) or 0.8),
            activated_at=row.activated_at,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def save(self, schedule: OfficialSchedule) -> OfficialSchedule:
        row = await self._session.get(OfficialScheduleORM, schedule.id)
        if row is None:
            by_roadmap_stmt = select(OfficialScheduleORM).where(
                OfficialScheduleORM.roadmap_id == schedule.roadmap_id
            )
            row = (await self._session.execute(by_roadmap_stmt)).scalar_one_or_none()

        activated = _ensure_utc(schedule.activated_at)
        created = _ensure_utc(schedule.created_at)
        updated = _ensure_utc(schedule.updated_at)

        if row is None:
            row = OfficialScheduleORM(
                id=schedule.id,
                roadmap_id=schedule.roadmap_id,
                total_sessions=schedule.total_sessions,
                total_planned_minutes=schedule.total_planned_minutes,
                buffer_minutes_per_week=schedule.buffer_minutes_per_week,
                recovery_window_days=schedule.recovery_window_days,
                daily_workload_cap_minutes=schedule.daily_workload_cap_minutes,
                stability_weight=schedule.stability_weight,
                activated_at=activated,
                created_at=created,
                updated_at=updated,
            )
            self._session.add(row)
        else:
            row.total_sessions = schedule.total_sessions
            row.total_planned_minutes = schedule.total_planned_minutes
            row.buffer_minutes_per_week = schedule.buffer_minutes_per_week
            row.recovery_window_days = schedule.recovery_window_days
            row.daily_workload_cap_minutes = schedule.daily_workload_cap_minutes
            row.stability_weight = schedule.stability_weight
            row.activated_at = activated
            row.updated_at = updated

        await self._session.flush()
        return self._to_domain(row)

    async def get_by_roadmap_id(
        self,
        roadmap_id: UUID,
        *,
        for_update: bool = False,
    ) -> OfficialSchedule | None:
        stmt = select(OfficialScheduleORM).where(OfficialScheduleORM.roadmap_id == roadmap_id)
        if for_update:
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        if row is None:
            return None
        return self._to_domain(row)


GoalRepository = SqlAlchemyGoalRepository
RoadmapRepository = SqlAlchemyRoadmapRepository
MilestoneRepository = SqlAlchemyMilestoneRepository
ScheduleProposalRepository = SqlAlchemyScheduleProposalRepository
OfficialScheduleRepository = SqlAlchemyOfficialScheduleRepository
