"""Rules and facts of the Post-Failure Reset Ritual (UC-24, FR-ADAPT-003).

The AI suggests how gently to restart and which milestones can wait. Everything it returns is
checked here before the solver runs.
"""

import json
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from src.account.public_api import LearnerMemoryItemSnapshotDTO
from src.execution.public_api import ExistingScheduledTaskDTO, ExistingTaskDependencyDTO
from src.planning.application.dtos.planning_dtos import (
    ResetDisruptionCategory,
    ResetPlanLLMOutput,
    ResetStrategy,
)
from src.planning.application.services.dormancy_reader import DormancyDTO
from src.planning.application.services.schedule_scenario import ScenarioOutcome, ScheduleScenario
from src.planning.domain.exceptions.planning_exceptions import PlanningDomainError
from src.planning.domain.models.milestone import Milestone
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.services.validation_types import (
    parse_iso_date,
    safe_parse_iso_datetime,
)
from src.shared_kernel.application.harness.untrusted_context import (
    UntrustedBlockKind,
    format_untrusted_block,
)

LIGHT_REBOOT_DAYS = 7
# FR-ADAPT-003 allows 15-30 minutes a day; the solver never makes a session shorter than 30.
LIGHT_REBOOT_DAILY_MINUTES = 30
RAMP_UP_DAYS = 14
# A re-scope keeps at least this share of the remaining work, so it stays the same roadmap.
_MIN_KEPT_SHARE = 0.4
_PENDING = ("TODO", "IN_PROGRESS")
DEFERRED_REASON = "Đã chuyển vào danh sách chờ khi khởi động lại lộ trình."


def pending_milestones(
    milestones: Sequence[Milestone], tasks: Sequence[ExistingScheduledTaskDTO]
) -> list[Milestone]:
    with_work = {t.milestone_id for t in tasks if t.status in _PENDING}
    return sorted((m for m in milestones if m.id in with_work), key=lambda m: m.sequence_order)


def ensure_reset_allowed(
    *,
    roadmap: Roadmap,
    dormancy: DormancyDTO,
    milestones: Sequence[Milestone],
    tasks: Sequence[ExistingScheduledTaskDTO],
    strategy: ResetStrategy,
    target_date: date | None,
    today: date,
) -> None:
    """Check everything that can fail before an AI credit is held."""
    if roadmap.status is not RoadmapStatus.ACTIVE:
        raise PlanningDomainError(
            message="Chỉ có thể khởi động lại lộ trình đang học.", code="ROADMAP_NOT_ACTIVE"
        )
    if not dormancy.is_dormant:
        raise PlanningDomainError(
            message=(
                "Lộ trình này chưa bị gián đoạn từ 7 ngày trở lên. "
                "Bạn có thể dời các bài quá hạn hoặc tối ưu lại lịch."
            ),
            code="ROADMAP_NOT_DORMANT",
        )
    pending = pending_milestones(milestones, tasks)
    if not pending:
        raise PlanningDomainError(
            message="Lộ trình không còn bài học nào cần xếp lại.", code="NO_TASKS_TO_REOPTIMIZE"
        )
    if strategy == "RESCOPE" and len(pending) < 2:
        raise PlanningDomainError(
            message="Lộ trình chỉ còn một chặng nên không thể bớt phạm vi. Hãy chọn tuần học nhẹ.",
            code="NO_MILESTONE_TO_DEFER",
        )
    if target_date is not None and target_date <= today:
        raise PlanningDomainError(
            message="Ngày mục tiêu mới phải sau hôm nay.", code="RESET_TARGET_DATE_IN_PAST"
        )


def choose_deferred_milestones(
    *,
    suggested_orders: Sequence[int],
    milestones: Sequence[Milestone],
    tasks: Sequence[ExistingScheduledTaskDTO],
    dependencies: Sequence[ExistingTaskDependencyDTO],
) -> tuple[list[Milestone], bool]:
    """Keep only suggestions that leave a workable roadmap; the flag says the AI's pick changed.

    A milestone stays when kept work still needs it, or when too little would remain. If nothing
    of the suggestion survives, the last milestone that can wait is deferred instead.
    """
    pending = pending_milestones(milestones, tasks)
    suggested = [m for m in pending if m.sequence_order in set(suggested_orders)]
    chosen = _deferrable(suggested, pending, tasks, dependencies)
    if not chosen:
        for candidate in reversed(pending):
            chosen = _deferrable([candidate], pending, tasks, dependencies)
            if chosen:
                break
    if not chosen:
        raise PlanningDomainError(
            message=(
                "Các chặng còn lại phụ thuộc nhau nên không thể bớt chặng nào. "
                "Hãy chọn tuần học nhẹ."
            ),
            code="NO_MILESTONE_TO_DEFER",
        )
    changed = {m.sequence_order for m in chosen} != set(suggested_orders)
    return chosen, changed


def _deferrable(
    candidates: Sequence[Milestone],
    pending: Sequence[Milestone],
    tasks: Sequence[ExistingScheduledTaskDTO],
    dependencies: Sequence[ExistingTaskDependencyDTO],
) -> list[Milestone]:
    pending_tasks = [t for t in tasks if t.status in _PENDING]
    milestone_of = {t.task_id: t.milestone_id for t in pending_tasks}
    minutes: dict[UUID, int] = {}
    for t in pending_tasks:
        minutes[t.milestone_id] = minutes.get(t.milestone_id, 0) + t.estimated_minutes
    needs: dict[UUID, set[UUID]] = {m.id: set(m.prerequisite_milestone_ids) for m in pending}
    for dep in dependencies:
        before, after = milestone_of.get(dep.predecessor_id), milestone_of.get(dep.successor_id)
        if dep.is_mandatory and before is not None and after is not None and before != after:
            needs.setdefault(after, set()).add(before)
    chosen = {m.id for m in candidates}
    total = sum(minutes.values())
    while chosen:
        needed = {
            prerequisite
            for m in pending
            if m.id not in chosen
            for prerequisite in needs.get(m.id, ())
        }
        if chosen & needed:
            chosen -= needed
            continue
        if total - sum(minutes.get(mid, 0) for mid in chosen) >= total * _MIN_KEPT_SHARE:
            break
        # Too little would remain: keep the earliest of them, which the others may build on.
        chosen.discard(next(m.id for m in pending if m.id in chosen))
    return [m for m in pending if m.id in chosen]


def build_reset_prompt(
    *,
    roadmap: Roadmap,
    milestones: Sequence[Milestone],
    tasks: Sequence[ExistingScheduledTaskDTO],
    dormancy: DormancyDTO,
    memories: Sequence[LearnerMemoryItemSnapshotDTO],
    preferred_session_minutes: int,
    strategy: ResetStrategy,
    disruption_category: ResetDisruptionCategory,
    target_date: date | None,
    today: date,
) -> str:
    pending = [t for t in tasks if t.status in _PENDING]
    deadline = target_date or roadmap.target_date
    order_of = {m.id: m.sequence_order for m in milestones}
    facts = {
        "strategy": strategy,
        "disruption_category": disruption_category,
        "idle_days": dormancy.idle_days,
        "completed_count": sum(1 for t in tasks if t.status == "COMPLETED"),
        "pending_count": len(pending),
        "pending_minutes": sum(t.estimated_minutes for t in pending),
        "days_until_target": (deadline - today).days if deadline else None,
        "usual_session_minutes": preferred_session_minutes,
        "pending_milestones": [
            {
                "order": m.sequence_order,
                "pending_minutes": sum(
                    t.estimated_minutes for t in pending if t.milestone_id == m.id
                ),
                "needs_orders": sorted(
                    order_of[p] for p in m.prerequisite_milestone_ids if p in order_of
                ),
            }
            for m in pending_milestones(milestones, tasks)
        ],
    }
    titles = "\n".join(
        f"- Chặng {m.sequence_order}: {m.title}" for m in pending_milestones(milestones, tasks)
    )
    parts = [
        "RESET_DORMANT_ROADMAP",
        format_untrusted_block(UntrustedBlockKind.GOAL_TITLE, roadmap.title),
        f"[RESET_FACTS]\n{json.dumps(facts, ensure_ascii=False)}",
        "Các chặng còn lại:",
        format_untrusted_block(UntrustedBlockKind.USER_INPUT, titles, multiline=True),
    ]
    if memories:
        known = "\n".join(f"- {m.memory_key}: {m.memory_value}" for m in memories)
        parts += [
            "Điều hệ thống đã ghi nhớ về người học:",
            format_untrusted_block(UntrustedBlockKind.LEARNER_REFLECTION, known, multiline=True),
        ]
    return "\n".join(parts)


def build_reset_scenario(
    *,
    plan: ResetPlanLLMOutput,
    strategy: ResetStrategy,
    disruption_category: ResetDisruptionCategory,
    target_date: date | None,
    deferred: Sequence[Milestone],
    deferral_changed: bool,
    tasks: Sequence[ExistingScheduledTaskDTO],
    idle_days: int,
    today: date,
) -> ScheduleScenario:
    deferred_ids = {m.id for m in deferred}
    light = strategy == "LIGHT_REBOOT"
    return ScheduleScenario(
        summary_key="reset",
        summarize=lambda outcome: _summarize(
            outcome,
            plan=plan,
            strategy=strategy,
            disruption_category=disruption_category,
            target_date=target_date,
            deferred=deferred,
            deferral_changed=deferral_changed,
            idle_days=idle_days,
        ),
        target_date=target_date,
        limit_minutes=LIGHT_REBOOT_DAILY_MINUTES if light else None,
        limit_until=today + timedelta(days=LIGHT_REBOOT_DAYS - 1) if light else None,
        load_percent=plan.ramp_up_load_percent,
        load_until=today + timedelta(days=RAMP_UP_DAYS - 1),
        session_minutes=plan.session_minutes,
        deferred_task_ids=frozenset(
            t.task_id for t in tasks if t.status in _PENDING and t.milestone_id in deferred_ids
        ),
        deferred_reason=DEFERRED_REASON,
    )


def _summarize(
    outcome: ScenarioOutcome,
    *,
    plan: ResetPlanLLMOutput,
    strategy: ResetStrategy,
    disruption_category: ResetDisruptionCategory,
    target_date: date | None,
    deferred: Sequence[Milestone],
    deferral_changed: bool,
    idle_days: int,
) -> dict[str, Any]:
    """Facts for the learner, computed from the finished plan and never taken from the AI."""
    blocks: list[tuple[date, Mapping[str, Any]]] = [
        (d, b) for b in outcome.schedule_blocks if (d := parse_iso_date(b.get("block_date")))
    ]
    week_end = outcome.today + timedelta(days=LIGHT_REBOOT_DAYS - 1)
    first_week = sum(
        int(b.get("scheduled_duration_minutes") or 0) for d, b in blocks if d <= week_end
    )
    starts = [s for _, b in blocks if (s := safe_parse_iso_datetime(b.get("scheduled_start")))]
    next_start = min(starts, default=None)
    projected_end = max((d for d, _ in blocks), default=None)
    title, rationale = plan.plan_title, plan.rationale
    # The AI writes before the solver runs, so its words are replaced when the plan had to differ.
    if outcome.unscheduled_count > 0:
        title = "Chưa đủ giờ để học hết trước hạn"
        rationale = (
            f"Còn {outcome.unscheduled_count} bài chưa có chỗ trước ngày mục tiêu. Bạn có thể lùi "
            "ngày mục tiêu hoặc bớt một vài chặng rồi thử lại."
        )
    elif strategy == "LIGHT_REBOOT" and first_week == 0:
        title = "Bắt đầu lại từ tuần sau"
        rationale = (
            "Tuần này chưa có buổi học 30 phút nào vừa với giờ rảnh của bạn hoặc với bài học kế "
            "tiếp. Buổi đầu tiên được xếp vào ngày gần nhất có đủ chỗ."
        )
    elif deferral_changed:
        title = "Tập trung vào phần quan trọng trước"
        rationale = (
            "Các chặng dưới đây có thể để sau mà không ảnh hưởng đến phần còn lại. "
            "Bạn có thể xếp chúng lại vào lịch bất cứ lúc nào từ danh sách chờ."
        )
    elif outcome.load_relaxed:
        title = "Khởi động lại theo nhịp quen thuộc"
        rationale = (
            "Học nhẹ hơn trong hai tuần tới không đủ chỗ trước ngày mục tiêu, nên lịch được xếp "
            "theo mức học thường ngày của bạn."
        )
    return {
        "strategy": strategy,
        "disruption_category": disruption_category,
        "plan_title": title,
        "rationale": rationale,
        "idle_days": idle_days,
        "light_daily_minutes": (LIGHT_REBOOT_DAILY_MINUTES if strategy == "LIGHT_REBOOT" else None),
        "light_days": LIGHT_REBOOT_DAYS if strategy == "LIGHT_REBOOT" else None,
        "first_week_minutes": first_week,
        "deferred_milestones": [{"id": str(m.id), "title": m.title} for m in deferred],
        "target_date": target_date.isoformat() if target_date else None,
        "projected_end_date": projected_end.isoformat() if projected_end else None,
        "unscheduled_count": outcome.unscheduled_count,
        "next_session_start": (
            next_start.astimezone(ZoneInfo(outcome.timezone)).isoformat() if next_start else None
        ),
    }
