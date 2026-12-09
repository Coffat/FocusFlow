"""Remedial / spaced-review REVISION blocks via learner-applied ScheduleProposal (Prove Mode v2).

* ``ProposeRevisionBlockUseCase`` builds a deterministic ``REVISION_INSERT`` DRAFT from a graded
  Prove Mode attempt (``proof_id``) or a concept whose spaced review is due (``concept_key``).
  Nothing is written to the official schedule here (BUSR-02: only the learner's Apply does that).
* ``IncrementalRevisionApplier`` is the Apply strategy for ``REVISION_INSERT``: it re-validates that
  the slot is still free, then ADDS one REVISION task + protected block. Unlike full-schedule
  proposals it never cancels or rewrites existing tasks/blocks.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from src.account.public_api import LearnerMemoryQueryPort, UserQueryPort
from src.evaluation.public_api import ProveRemediationQueryPort
from src.execution.public_api import ExecutionScheduleSyncPort, ProposedTaskSyncItemDTO
from src.planning.application.dtos.planning_dtos import (
    ApplyScheduleProposalResultDTO,
    ScheduleProposalViewDTO,
)
from src.planning.application.ports.planning_repository_ports import (
    MilestoneRepositoryPort,
    OfficialScheduleRepositoryPort,
    RoadmapRepositoryPort,
    ScheduleProposalRepositoryPort,
)
from src.planning.application.ports.schedule_block_repository_port import (
    ScheduleBlockRepositoryPort,
)
from src.planning.application.services.revision_scheduling import (
    REVISION_BLOCK_MINUTES,
    RevisionSlotPlanner,
    build_revision_content,
)
from src.planning.domain.exceptions.planning_exceptions import (
    RevisionNotPossibleError,
    RoadmapNotFoundError,
)
from src.planning.domain.models.milestone import Milestone
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.models.schedule import (
    ScheduleProposal,
    ScheduleProposalStatus,
    ScheduleProposalType,
)
from src.planning.domain.models.schedule_block import ScheduleBlock
from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.domain.base import generate_uuid7

APPLY_MODE_INCREMENTAL = "INCREMENTAL"
_REMEDIABLE_PROOF_STATUSES = frozenset({"NEEDS_REVIEW"})


@dataclass(frozen=True, slots=True)
class _RevisionSource:
    source_ref: str
    milestone: Milestone
    title: str
    description: str
    payload: dict[str, object]


def _zone(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or "Asia/Ho_Chi_Minh")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


class ProposeRevisionBlockUseCase:
    def __init__(
        self,
        *,
        roadmap_repo: RoadmapRepositoryPort,
        milestone_repo: MilestoneRepositoryPort,
        proposal_repo: ScheduleProposalRepositoryPort,
        schedule_repo: OfficialScheduleRepositoryPort,
        slot_planner: RevisionSlotPlanner,
        uow: AsyncUnitOfWork,
        remediation_port: ProveRemediationQueryPort | None = None,
        learner_memory_port: LearnerMemoryQueryPort | None = None,
        user_query_port: UserQueryPort | None = None,
    ) -> None:
        self._roadmaps = roadmap_repo
        self._milestones = milestone_repo
        self._proposals = proposal_repo
        self._schedules = schedule_repo
        self._slots = slot_planner
        self._uow = uow
        self._remediation = remediation_port
        self._memory = learner_memory_port
        self._users = user_query_port

    async def execute(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        proof_id: UUID | None = None,
        concept_key: str | None = None,
        now: datetime | None = None,
    ) -> ScheduleProposalViewDTO:
        effective_now = now or datetime.now(UTC)
        roadmap = await self._roadmaps.get_by_id_for_user(roadmap_id, user_id)
        if roadmap is None:
            raise RoadmapNotFoundError()
        if (proof_id is None) == (concept_key is None):
            raise RevisionNotPossibleError(
                "Cần chọn đúng một nguồn ôn tập: bài kiểm chứng kiến thức hoặc khái niệm đến hạn ôn.",
                "REVISION_SOURCE_REQUIRED",
            )
        schedule = await self._schedules.get_by_roadmap_id(roadmap_id)
        if schedule is None:
            raise RevisionNotPossibleError(
                "Lộ trình chưa có lịch học đang áp dụng để thêm buổi ôn tập.",
                "NO_OFFICIAL_SCHEDULE",
            )

        source = (
            await self._from_proof(user_id, roadmap, proof_id)
            if proof_id is not None
            else await self._from_concept(user_id, roadmap, str(concept_key))
        )

        timezone = "Asia/Ho_Chi_Minh"
        if self._users is not None:
            snapshot = await self._users.get_user_by_id(user_id)
            if snapshot is not None and snapshot.timezone:
                timezone = snapshot.timezone
        active = await self._roadmaps.list_by_user_id(user_id, status=RoadmapStatus.ACTIVE.value)
        if all(r.id != roadmap.id for r in active):
            active = [*active, roadmap]
        slot = await self._slots.find_slot(
            user_id=user_id,
            active_roadmaps=active,
            timezone=timezone,
            earliest_date=effective_now.astimezone(_zone(timezone)).date(),
            now=effective_now,
        )
        if slot is None:
            raise RevisionNotPossibleError(
                "Không còn khung giờ rảnh trong 14 ngày tới cho buổi ôn 20 phút. "
                "Hãy mở rộng giờ rảnh hoặc giảm tải lịch hiện tại.",
                "NO_REVISION_SLOT_AVAILABLE",
            )

        task_id = generate_uuid7()
        proposal_data: dict[str, object] = {
            "apply_mode": APPLY_MODE_INCREMENTAL,
            "source_ref": source.source_ref,
            "source": source.payload,
            "tasks": [
                {
                    "task_id": str(task_id),
                    "milestone_id": str(source.milestone.id),
                    "title": source.title,
                    "description": source.description,
                    "estimated_minutes": REVISION_BLOCK_MINUTES,
                    "task_kind": "REVISION",
                    "scheduled_date": slot.block_date.isoformat(),
                    "scheduled_start": slot.start_time.isoformat(),
                    "scheduled_end": slot.end_time.isoformat(),
                }
            ],
            "schedule_blocks": [
                {
                    "task_id": str(task_id),
                    "sequence_in_task": 1,
                    "block_type": "REVISION",
                    "block_date": slot.block_date.isoformat(),
                    "scheduled_start": slot.start_time.isoformat(),
                    "scheduled_end": slot.end_time.isoformat(),
                    "scheduled_duration_minutes": REVISION_BLOCK_MINUTES,
                }
            ],
            "dependencies": [],
        }
        # One revision draft per source: a newer suggestion replaces the older one.
        await self._proposals.discard_revision_drafts(roadmap.id, source.source_ref, effective_now)
        proposal = await self._proposals.save(
            ScheduleProposal(
                roadmap_id=roadmap.id,
                user_id=user_id,
                proposal_data=proposal_data,
                original_proposal_data=dict(proposal_data),
                proposal_type=ScheduleProposalType.REVISION_INSERT,
                status=ScheduleProposalStatus.DRAFT,
                created_at=effective_now,
                updated_at=effective_now,
            )
        )
        await self._uow.commit()
        return ScheduleProposalViewDTO(
            proposal=proposal,
            is_valid=True,
            diff_summary={
                "added_tasks": 1,
                "added_minutes": REVISION_BLOCK_MINUTES,
                "removed_tasks": 0,
            },
        )

    async def _milestone_in_roadmap(self, roadmap: Roadmap, milestone_id: UUID) -> Milestone:
        milestone = await self._milestones.get_by_id(milestone_id)
        if milestone is None or milestone.roadmap_id != roadmap.id:
            raise RevisionNotPossibleError(
                "Cột mốc không thuộc lộ trình này.", "MILESTONE_NOT_IN_ROADMAP"
            )
        return milestone

    async def _from_proof(
        self, user_id: UUID, roadmap: Roadmap, proof_id: UUID | None
    ) -> _RevisionSource:
        assert proof_id is not None
        ctx = (
            await self._remediation.get_remediation_context(user_id=user_id, proof_id=proof_id)
            if self._remediation is not None
            else None
        )
        if ctx is None:
            raise RoadmapNotFoundError()  # foreign / unknown proof -> 404 (IDOR)
        if ctx.status not in _REMEDIABLE_PROOF_STATUSES:
            raise RevisionNotPossibleError(
                "Chỉ tạo buổi ôn bù cho bài đánh giá chưa đạt.", "PROOF_NOT_REMEDIABLE"
            )
        milestone = await self._milestone_in_roadmap(roadmap, ctx.milestone_id)
        content = build_revision_content(
            subject=milestone.title,
            mistake_categories=ctx.mistake_categories,
            weakest_concepts=ctx.weakest_concepts,
            focus_points=ctx.focus_points,
            corrective_action=ctx.corrective_action,
        )
        return _RevisionSource(
            source_ref=f"proof:{proof_id}",
            milestone=milestone,
            title=content.title,
            description=content.description,
            payload={
                "kind": "PROVE_REMEDIATION",
                "proof_id": str(proof_id),
                "mistake_categories": list(ctx.mistake_categories),
                "weakest_concepts": list(ctx.weakest_concepts),
            },
        )

    async def _from_concept(
        self, user_id: UUID, roadmap: Roadmap, concept_key: str
    ) -> _RevisionSource:
        key = concept_key.strip()
        mastery = None
        if self._memory is not None:
            found = await self._memory.list_concept_masteries(user_id, [key])
            mastery = found[0] if found else None
        if mastery is None:
            raise RevisionNotPossibleError(
                "Khái niệm chưa có dữ liệu thành thạo để ôn ngắt quãng.", "CONCEPT_NOT_IN_ROADMAP"
            )
        milestones = await self._milestones.list_by_roadmap_id(roadmap.id)
        milestone = next(
            (
                m
                for m in milestones
                if key == f"milestone:{m.id}"
                or key in m.required_concepts
                or key in m.unverified_concepts
            ),
            None,
        )
        if milestone is None:
            raise RevisionNotPossibleError(
                "Khái niệm này không thuộc lộ trình đã chọn.", "CONCEPT_NOT_IN_ROADMAP"
            )
        due = mastery.next_review_at.date().isoformat() if mastery.next_review_at else "now"
        content = build_revision_content(
            subject=mastery.concept_name or milestone.title,
            mistake_categories=tuple(mastery.mistake_pattern_summary),
            weakest_concepts=(key,) if not key.startswith("milestone:") else (),
            spaced_review=True,
        )
        return _RevisionSource(
            source_ref=f"concept:{key}:{due}",
            milestone=milestone,
            title=content.title,
            description=content.description,
            payload={
                "kind": "SPACED_REVIEW",
                "concept_key": key,
                "mastery_level": mastery.mastery_level,
            },
        )


class IncrementalRevisionApplier:
    """Apply strategy for REVISION_INSERT proposals (add-only, slot re-validated)."""

    def __init__(
        self,
        *,
        schedule_repo: OfficialScheduleRepositoryPort,
        proposal_repo: ScheduleProposalRepositoryPort,
        block_repo: ScheduleBlockRepositoryPort,
        execution_sync_port: ExecutionScheduleSyncPort,
        slot_planner: RevisionSlotPlanner | None,
        roadmap_repo: RoadmapRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query_port: UserQueryPort | None = None,
    ) -> None:
        self._schedules = schedule_repo
        self._proposals = proposal_repo
        self._blocks = block_repo
        self._sync = execution_sync_port
        self._slots = slot_planner
        self._roadmaps = roadmap_repo
        self._uow = uow
        self._users = user_query_port

    async def apply(
        self,
        *,
        user_id: UUID,
        roadmap: Roadmap,
        proposal: ScheduleProposal,
        now: datetime,
    ) -> ApplyScheduleProposalResultDTO:
        schedule = await self._schedules.get_by_roadmap_id(roadmap.id)
        if schedule is None:
            raise RevisionNotPossibleError(
                "Lộ trình chưa có lịch học đang áp dụng để thêm buổi ôn tập.",
                "NO_OFFICIAL_SCHEDULE",
            )
        if proposal.status == ScheduleProposalStatus.APPLIED:
            # Idempotent re-apply (double click / retry): nothing more to insert.
            return ApplyScheduleProposalResultDTO(
                roadmap=roadmap,
                official_schedule=schedule,
                proposal=proposal,
                preserved_completed_tasks_count=0,
                replaced_tasks_count=0,
                inserted_tasks_count=0,
                affected_tasks_count=0,
                total_shifted_minutes=0,
                trigger_type="REVISION_INSERT",
            )
        raw_tasks = proposal.proposal_data.get("tasks") or []
        raw_blocks = proposal.proposal_data.get("schedule_blocks") or []
        if not isinstance(raw_tasks, list) or not isinstance(raw_blocks, list) or not raw_blocks:
            raise RevisionNotPossibleError("Đề xuất ôn tập không hợp lệ.", "REVISION_SLOT_TAKEN")
        block_raw = raw_blocks[0]
        start = datetime.fromisoformat(str(block_raw["scheduled_start"]))
        end = datetime.fromisoformat(str(block_raw["scheduled_end"]))
        block_date = datetime.fromisoformat(str(block_raw["block_date"])).date()
        duration = int(block_raw.get("scheduled_duration_minutes") or REVISION_BLOCK_MINUTES)

        await self._ensure_slot_still_free(
            user_id=user_id,
            roadmap=roadmap,
            start=start,
            block_date=block_date,
            duration=duration,
            now=now,
        )

        tasks = [
            ProposedTaskSyncItemDTO(
                task_id=UUID(str(t["task_id"])),
                milestone_id=UUID(str(t["milestone_id"])),
                title=str(t["title"]),
                description=str(t.get("description") or "") or None,
                estimated_minutes=int(t.get("estimated_minutes") or REVISION_BLOCK_MINUTES),
                scheduled_date=block_date,
                scheduled_start=start,
                scheduled_end=end,
                task_kind="REVISION",
            )
            for t in raw_tasks
            if isinstance(t, dict)
        ]
        inserted = await self._sync.insert_tasks(
            roadmap_id=roadmap.id, official_schedule_id=schedule.id, tasks=tasks, now=now
        )
        await self._blocks.save(
            ScheduleBlock(
                roadmap_id=roadmap.id,
                official_schedule_id=schedule.id,
                task_id=UUID(str(block_raw["task_id"])),
                sequence_in_task=1,
                block_type="REVISION",
                block_date=block_date,
                start_time=start,
                end_time=end,
                scheduled_duration_minutes=duration,
                # Learner-applied remedial work survives full re-plans and Domino pinning.
                is_protected=True,
                status="PLANNED",
                sync_status="PENDING_SYNC",
                placement_rationale="Buổi ôn tập tăng cường do bạn chọn thêm vào lịch học.",
                created_at=now,
                updated_at=now,
            )
        )
        proposal.mark_applied(now)
        await self._proposals.save(proposal)
        await self._uow.commit()
        return ApplyScheduleProposalResultDTO(
            roadmap=roadmap,
            official_schedule=schedule,
            proposal=proposal,
            preserved_completed_tasks_count=0,
            replaced_tasks_count=0,
            inserted_tasks_count=inserted,
            affected_tasks_count=inserted,
            total_shifted_minutes=0,
            trigger_type="REVISION_INSERT",
        )

    async def _ensure_slot_still_free(
        self,
        *,
        user_id: UUID,
        roadmap: Roadmap,
        start: datetime,
        block_date: date,
        duration: int,
        now: datetime,
    ) -> None:
        if self._slots is None:
            return
        timezone = "Asia/Ho_Chi_Minh"
        if self._users is not None:
            snapshot = await self._users.get_user_by_id(user_id)
            if snapshot is not None and snapshot.timezone:
                timezone = snapshot.timezone
        tz = _zone(timezone)
        local_start = start.astimezone(tz)
        active = await self._roadmaps.list_by_user_id(user_id, status=RoadmapStatus.ACTIVE.value)
        if all(r.id != roadmap.id for r in active):
            active = [*active, roadmap]
        slot = await self._slots.find_slot(
            user_id=user_id,
            active_roadmaps=active,
            timezone=timezone,
            earliest_date=local_start.date(),
            now=now,
            duration_minutes=duration,
            horizon_days=0,
            earliest_minute=local_start.hour * 60 + local_start.minute,
        )
        if slot is None or slot.start_time != start:
            raise RevisionNotPossibleError(
                "Khung giờ của buổi ôn tập không còn trống. Hãy tạo lại đề xuất.",
                "REVISION_SLOT_TAKEN",
            )
