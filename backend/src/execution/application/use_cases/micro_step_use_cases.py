"""UC-EXEC-06 / FR-TASK-001: split a long or STALLED task into 2-3 short steps.

The AI only suggests; nothing is stored until the learner confirms, edited or not.
"""

import logging
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from src.account.public_api import QuotaExceededError, QuotaFacadePort, UserQueryPort
from src.evaluation.public_api import ScheduleChangeLogPort
from src.execution.application.dtos.execution_dtos import (
    MicroStepDTO,
    MicroStepSuggestionDTO,
    SplitTaskResultDTO,
)
from src.execution.application.ports.task_repository_port import TaskRepositoryPort
from src.execution.application.prompts import (
    MICRO_STEP_PROMPT_ID,
    MICRO_STEP_THINKING_LEVEL,
    MicroStepsLLMOutput,
    build_execution_prompt_registry,
    build_micro_step_prompt,
)
from src.execution.application.use_cases.task_use_cases import (
    _build_task_views,
    _resolve_user_today,
    _verify_writable_for_task,
)
from src.execution.domain.exceptions.execution_exceptions import (
    MicroStepAIUnavailableError,
    TaskAlreadySplitError,
    TaskNotFoundError,
)
from src.execution.domain.models.task import (
    MANUAL_TASK_MIN_MINUTES,
    MICRO_STEP_MIN_MINUTES,
    Task,
    TaskDependency,
    TaskStatus,
)
from src.execution.domain.services.micro_step_placer import StudySlot, place_in_order
from src.planning.public_api import PlanningExecutionBridgePort
from src.shared_kernel.application.harness.execution_manager import AIExecutionManager
from src.shared_kernel.application.llm_port import LLMProviderPort
from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.domain.base import generate_uuid7

logger = logging.getLogger(__name__)

_AI_TIMEOUT_SECONDS = 30.0
_FALLBACK_HORIZON_DAYS = 90


def _ensure_not_split(task: Task, roadmap_tasks: Sequence[Task]) -> None:
    if any(
        t.parent_task_id == task.id and t.status in (TaskStatus.TODO, TaskStatus.IN_PROGRESS)
        for t in roadmap_tasks
    ):
        raise TaskAlreadySplitError()


def _fit_to_task(steps: Sequence[MicroStepDTO], task_minutes: int) -> tuple[MicroStepDTO, ...]:
    """The model may add up to more than the task holds; shorten its steps instead of failing."""
    kept = list(steps)[: max(1, task_minutes // MICRO_STEP_MIN_MINUTES)]
    if sum(s.estimated_minutes for s in kept) <= task_minutes:
        return tuple(kept)
    each = task_minutes // len(kept)
    return tuple(MicroStepDTO(s.title, s.description, min(s.estimated_minutes, each)) for s in kept)


class SuggestMicroStepsUseCase:
    """Ask the AI for steps. One credit, given back when the AI fails."""

    def __init__(
        self,
        *,
        task_repo: TaskRepositoryPort,
        planning_bridge: PlanningExecutionBridgePort,
        llm_provider: LLMProviderPort,
        quota_facade: QuotaFacadePort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._task_repo = task_repo
        self._bridge = planning_bridge
        self._llm = llm_provider
        self._quota = quota_facade
        self._uow = uow

    async def execute(self, *, user_id: UUID, task_id: UUID) -> MicroStepSuggestionDTO:
        task = await self._task_repo.get_by_id(task_id)
        if task is None:
            raise TaskNotFoundError()
        await _verify_writable_for_task(self._bridge, user_id, task.roadmap_id)
        task.ensure_can_split()
        _ensure_not_split(task, await self._task_repo.list_by_roadmap_ids([task.roadmap_id]))
        milestones = await self._bridge.get_milestones_context([task.roadmap_id])
        # Only reads so far: free the connection before the slow AI call.
        await self._uow.rollback()

        template = build_execution_prompt_registry().latest(MICRO_STEP_PROMPT_ID)
        try:
            result = await AIExecutionManager(
                provider=self._llm,
                quota=self._quota,
                timeout_seconds=_AI_TIMEOUT_SECONDS,
                max_retries=1,
            ).execute(
                user_id=user_id,
                operation_type="TASK_DECOMPOSITION",
                system_prompt=template.system_template,
                user_prompt=build_micro_step_prompt(task, milestones.get(task.milestone_id)),
                response_schema=MicroStepsLLMOutput,
                model_name=str(getattr(self._llm, "model_identifier", "gemini-3.8-flash")),
                thinking_level=MICRO_STEP_THINKING_LEVEL,
                prompt_template=template,
            )
        except QuotaExceededError:
            raise
        except Exception as exc:
            logger.warning(
                "micro_step_suggestion_failed",
                extra={"task_id": str(task_id), "error_type": type(exc).__name__},
            )
            raise MicroStepAIUnavailableError() from exc
        output = MicroStepsLLMOutput.model_validate(result.value)
        steps = _fit_to_task(
            [
                MicroStepDTO(s.title.strip(), s.description.strip(), s.estimated_minutes)
                for s in output.steps
            ],
            task.estimated_minutes,
        )
        left = task.estimated_minutes - sum(s.estimated_minutes for s in steps)
        return MicroStepSuggestionDTO(
            steps=steps,
            rationale=output.rationale.strip(),
            remaining_minutes=left if left >= MANUAL_TASK_MIN_MINUTES else 0,
        )


class SplitTaskUseCase:
    """Store the confirmed steps inside the time the original task already owned."""

    def __init__(
        self,
        *,
        task_repo: TaskRepositoryPort,
        planning_bridge: PlanningExecutionBridgePort,
        schedule_change_log_port: ScheduleChangeLogPort,
        uow: AsyncUnitOfWork,
        user_query_port: UserQueryPort | None = None,
    ) -> None:
        self._task_repo = task_repo
        self._bridge = planning_bridge
        self._change_log_port = schedule_change_log_port
        self._uow = uow
        self._user_query_port = user_query_port

    async def execute(
        self,
        *,
        user_id: UUID,
        task_id: UUID,
        steps: Sequence[MicroStepDTO],
        now: datetime | None = None,
    ) -> SplitTaskResultDTO:
        effective_now = now or datetime.now(UTC)
        async with self._uow:
            task = await self._task_repo.get_by_id_for_update(task_id)
            if task is None:
                raise TaskNotFoundError()
            target_date = await _verify_writable_for_task(self._bridge, user_id, task.roadmap_id)
            _ensure_not_split(task, await self._task_repo.list_by_roadmap_ids([task.roadmap_id]))
            today = await _resolve_user_today(self._user_query_port, user_id, effective_now)

            old_minutes, old_day = task.estimated_minutes, task.scheduled_date
            schedule_id = task.official_schedule_id
            slots = await self._own_slots(user_id, task, today, target_date, effective_now)
            has_rest = task.hand_over_to_steps([s.estimated_minutes for s in steps], effective_now)

            pieces = [s.estimated_minutes for s in steps]
            if has_rest:
                pieces.append(task.estimated_minutes)
            places = place_in_order(pieces, slots)
            # Mode A may hold only a day without hours; the steps then share that day.
            day_only = old_day if not slots and old_day is not None and old_day >= today else None

            if has_rest:
                self._place(task, places[-1], day_only)
            await self._save(task, effective_now)

            children: list[Task] = []
            for step, place in zip(steps, places, strict=False):
                child = Task(
                    id=generate_uuid7(),
                    roadmap_id=task.roadmap_id,
                    milestone_id=task.milestone_id,
                    official_schedule_id=schedule_id,
                    parent_task_id=task.id,
                    concept_id=task.concept_id,
                    title=step.title,
                    description=step.description,
                    estimated_minutes=step.estimated_minutes,
                    learning_resources=[dict(r) for r in task.learning_resources],
                    task_kind=task.task_kind,
                    created_at=effective_now,
                    updated_at=effective_now,
                )
                self._place(child, place, day_only)
                children.append(await self._save(child, effective_now))

            await self._rewire(task, children, has_rest, effective_now)
            await self._change_log_port.log_schedule_change(
                roadmap_id=task.roadmap_id,
                schedule_id=schedule_id,
                task_id=task.id,
                trigger_type="MANUAL_EDIT",
                reason="Chia nhỏ nhiệm vụ thành các bước ngắn",
                affected_tasks_count=len(children) + 1,
                total_shifted_minutes=0,
                diff_payload={
                    "old_estimated_minutes": old_minutes,
                    "remaining_minutes": task.estimated_minutes if has_rest else 0,
                    "step_task_ids": [str(c.id) for c in children],
                },
                now=effective_now,
                counts_toward_budget=False,
            )
            await self._uow.commit()

        all_tasks = await self._task_repo.list_by_roadmap_ids([task.roadmap_id])
        deps = await self._task_repo.list_dependencies_by_roadmap_ids([task.roadmap_id])
        views = _build_task_views(
            [*children, task],
            deps,
            today=today,
            all_roadmap_tasks=all_tasks,
            milestones_context=await self._bridge.get_milestones_context([task.roadmap_id]),
        )
        return SplitTaskResultDTO(steps=tuple(views[:-1]), original_task=views[-1])

    async def _own_slots(
        self, user_id: UUID, task: Task, today: date, target_date: date | None, now: datetime
    ) -> list[StudySlot]:
        """Time still ahead that belongs to this task; a missed session offers none."""
        horizon = max(target_date or today, today + timedelta(days=_FALLBACK_HORIZON_DAYS))
        blocks = await self._bridge.get_week_schedule_blocks(user_id, today, horizon)
        slots = [
            StudySlot(day=b.block_date, start=b.start_time, end=b.end_time)
            for b in blocks
            if b.task_id == task.id and b.status == "PLANNED" and b.start_time >= now
        ]
        if slots or task.scheduled_date is None:
            return slots
        if (
            task.scheduled_start is not None
            and task.scheduled_end is not None
            and task.scheduled_start >= now
        ):
            return [StudySlot(task.scheduled_date, task.scheduled_start, task.scheduled_end)]
        return []

    @staticmethod
    def _place(task: Task, place: StudySlot | None, day_only: date | None) -> None:
        task.scheduled_date = place.day if place is not None else day_only
        task.scheduled_start = place.start if place is not None else None
        task.scheduled_end = place.end if place is not None else None

    async def _save(self, task: Task, now: datetime) -> Task:
        saved = await self._task_repo.save(task)
        await self._bridge.sync_task_lifecycle_to_blocks(
            task_id=saved.id,
            roadmap_id=saved.roadmap_id,
            new_status=saved.status.value,
            scheduled_date=saved.scheduled_date,
            scheduled_start=saved.scheduled_start,
            scheduled_end=saved.scheduled_end,
            estimated_minutes=saved.estimated_minutes,
            now=now,
        )
        return saved

    async def _rewire(
        self, task: Task, children: Sequence[Task], has_rest: bool, now: datetime
    ) -> None:
        """prerequisites -> step 1 -> step 2 ... -> what is left of the task -> later tasks.

        A cancelled prerequisite would block later tasks for good, so its edges move on.
        """
        first, last = children[0].id, children[-1].id
        links: list[tuple[UUID, UUID, bool]] = [
            (a.id, b.id, True) for a, b in zip(children, children[1:], strict=False)
        ]
        for dep in await self._task_repo.list_dependencies_by_roadmap_ids([task.roadmap_id]):
            if dep.successor_id == task.id:
                links.append((dep.predecessor_id, first, dep.is_mandatory))
            elif dep.predecessor_id == task.id and not has_rest:
                links.append((last, dep.successor_id, dep.is_mandatory))
            else:
                continue
            await self._task_repo.delete_dependency(dep.predecessor_id, dep.successor_id)
        if has_rest:
            links.append((last, task.id, True))
        for before, after, mandatory in links:
            await self._task_repo.add_dependency(
                TaskDependency(
                    id=generate_uuid7(),
                    predecessor_id=before,
                    successor_id=after,
                    roadmap_id=task.roadmap_id,
                    is_mandatory=mandatory,
                    created_at=now,
                )
            )
