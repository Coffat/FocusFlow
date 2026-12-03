"""SQLAlchemy adapter exposing a milestone's tasks + Key Takeaways to Prove Mode (UC-20)."""

from __future__ import annotations

from collections import defaultdict
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.execution.infrastructure.orm.session_orm import StudyNoteORM
from src.execution.infrastructure.orm.task_orm import TaskORM
from src.execution.public_api import (
    MilestoneEvidenceDTO,
    MilestoneEvidenceQueryPort,
    MilestoneTaskEvidenceDTO,
    TakeawayEvidenceDTO,
    register_milestone_evidence_factory,
)

_TAKEAWAY_NOTE_TYPE = "TAKEAWAY"


class MilestoneEvidenceAdapter(MilestoneEvidenceQueryPort):
    """Tasks carry no user_id (ownership flows through the roadmap): callers MUST verify milestone
    ownership via planning first. Takeaways are additionally filtered by `user_id`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_milestone_evidence(
        self,
        *,
        user_id: UUID,
        milestone_id: UUID,
        max_takeaways_per_task: int = 2,
    ) -> MilestoneEvidenceDTO:
        task_rows = list(
            (
                await self._session.execute(
                    select(TaskORM)
                    .where(TaskORM.milestone_id == milestone_id)
                    .order_by(TaskORM.scheduled_date.asc().nulls_last(), TaskORM.created_at.asc())
                )
            )
            .scalars()
            .all()
        )
        if not task_rows:
            return MilestoneEvidenceDTO(milestone_id=milestone_id)

        task_ids = [row.id for row in task_rows]
        note_rows = (
            (
                await self._session.execute(
                    select(StudyNoteORM)
                    .where(
                        StudyNoteORM.user_id == user_id,
                        StudyNoteORM.note_type == _TAKEAWAY_NOTE_TYPE,
                        StudyNoteORM.task_id.in_(task_ids),
                    )
                    .order_by(StudyNoteORM.created_at.desc())
                )
            )
            .scalars()
            .all()
        )
        limit = max(1, int(max_takeaways_per_task))
        takeaways_by_task: dict[UUID, list[TakeawayEvidenceDTO]] = defaultdict(list)
        for note in note_rows:
            if note.task_id is None or not (note.content or "").strip():
                continue
            bucket = takeaways_by_task[note.task_id]
            if len(bucket) >= limit:
                continue
            bucket.append(
                TakeawayEvidenceDTO(
                    note_id=note.id,
                    content=note.content.strip(),
                    self_confidence=note.self_confidence,
                    alignment_flag=note.alignment_flag,
                    created_at=note.created_at,
                )
            )

        return MilestoneEvidenceDTO(
            milestone_id=milestone_id,
            tasks=tuple(
                MilestoneTaskEvidenceDTO(
                    task_id=row.id,
                    title=row.title,
                    status=row.status,
                    task_kind=row.task_kind,
                    takeaways=tuple(takeaways_by_task.get(row.id, ())),
                )
                for row in task_rows
            ),
        )


def _milestone_evidence_factory_impl(session: AsyncSession) -> MilestoneEvidenceQueryPort:
    return MilestoneEvidenceAdapter(session)


register_milestone_evidence_factory(_milestone_evidence_factory_impl)
