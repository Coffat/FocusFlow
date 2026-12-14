"""Explicit pure-domain input vectors and independent expected outcomes for CFG witnesses."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from src.account.domain.exceptions.billing import (
    InvalidPaymentPlanError,
    InvalidPaymentStateTransitionError,
    PaymentAmountMismatchError,
)
from src.account.domain.models.availability import AvailabilityMode, AvailabilityProfile
from src.account.domain.services.hybrid_availability_rule_engine import HybridAvailabilityRuleEngine
from src.account.domain.services.payment_policy import (
    compute_extended_premium_expiry,
    validate_payment_amount,
    validate_settlement_transition,
)
from src.execution.domain.exceptions.execution_exceptions import (
    ExecutionDomainError,
    InvalidTaskDurationError,
    InvalidTaskStateError,
)
from src.execution.domain.models.study_session import DailyCheckin, SessionMode, StudySession
from src.execution.domain.models.task import Task, TaskStatus
from src.planning.domain.exceptions.planning_exceptions import PlanningDomainError
from src.planning.domain.models.schedule import ScheduleProposal, ScheduleProposalStatus
from src.shared_kernel.domain.base import generate_uuid7

NOW = datetime(2026, 12, 13, 12, tzinfo=UTC)


@dataclass(frozen=True)
class BasisCase:
    id: str
    symbol: str
    inputs: tuple[object, ...]
    expected: object = None
    error: type[Exception] | None = None


def cases() -> list[BasisCase]:
    rows: list[BasisCase] = []

    def add(
        symbol: str,
        inputs: tuple[object, ...],
        expected: object = None,
        error: type[Exception] | None = None,
    ) -> None:
        rows.append(BasisCase(f"WB-PATH-{len(rows) + 1:03}", symbol, inputs, expected, error))

    for inputs, expected in [
        (("STANDARD", 0, True, False), "PARTIAL_COMPLETED"),
        (("STANDARD", 30, False, False), "PARTIAL_COMPLETED"),
        (("STANDARD", 29, False, True), "CANCELLED"),
        (("MVS", 10, False, True), "PARTIAL_COMPLETED"),
        (("MVS", 9, False, True), "CANCELLED"),
        (("MVS", 10, False, False), "CANCELLED"),
    ]:
        add("StudySession.evaluate_early_stop_status", inputs, expected)
    for inputs, expected, error in [
        ((10, None), 10, None),
        ((10, 15), 15, None),
        ((10, 16), None, ExecutionDomainError),
        ((10, -1), None, ExecutionDomainError),
    ]:
        add("StudySession._resolve_actual_minutes", inputs, expected, error)
    for inputs, error in [
        ((0, 3), ExecutionDomainError),
        ((3, 6), ExecutionDomainError),
        ((1, 5), None),
    ]:
        add("DailyCheckin.__post_init__", inputs, None, error)
    for inputs, expected in [
        (("TODO", -1), True),
        (("TODO", 0), False),
        (("COMPLETED", -1), False),
        (("TODO", None), False),
    ]:
        add("Task.is_overdue", inputs, expected)
    for count in (2, 3, 4):
        add("Task.is_stalled", (count,), count >= 3)
    for minutes in (14, 15, 240, 241):
        add(
            "Task._validate_duration",
            (minutes,),
            None,
            InvalidTaskDurationError if minutes in (14, 241) else None,
        )
    for inputs, error in [
        ((None, None), None),
        ((0, None), ExecutionDomainError),
        ((0, 0), ExecutionDomainError),
        ((0, 60), None),
    ]:
        add("Task._validate_time_bounds", inputs, None, error)
    for method, valid, invalid, result in [
        ("mark_in_progress", "TODO", "COMPLETED", "IN_PROGRESS"),
        ("complete", "TODO", "CANCELLED", "COMPLETED"),
        ("reopen", "COMPLETED", "TODO", "TODO"),
        ("return_to_backlog", "IN_PROGRESS", "COMPLETED", "TODO"),
        ("cancel", "TODO", "COMPLETED", "CANCELLED"),
    ]:
        add(f"Task.{method}", (valid,), result)
        add(f"Task.{method}", (invalid,), None, InvalidTaskStateError)
    for method, result in [("mark_applied", "APPLIED"), ("mark_discarded", "DISCARDED")]:
        add(f"ScheduleProposal.{method}", ("DRAFT",), result)
        add(f"ScheduleProposal.{method}", ("APPLIED",), None, PlanningDomainError)
    add("compute_extended_premium_expiry", (None, "INVALID"), None, InvalidPaymentPlanError)
    for offset in (None, -1, 0, 1):
        add(
            "compute_extended_premium_expiry",
            (offset, "PREMIUM_MONTHLY"),
            (max(offset or 0, 0) + 30),
        )
    for inputs, expected, error in [
        (("PAID", True, False, False), (True, False), None),
        (("PENDING", True, False, False), (False, False), None),
        (("EXPIRED", True, True, False), (False, False), None),
        (("EXPIRED", True, False, False), (False, True), None),
        (("EXPIRED", False, False, False), None, InvalidPaymentStateTransitionError),
        (("CANCELLED", True, True, True), (False, False), None),
        (("FAILED", True, False, True), (False, True), None),
        (("CANCELLED", True, False, False), None, InvalidPaymentStateTransitionError),
        (("UNKNOWN", True, False, False), None, InvalidPaymentStateTransitionError),
    ]:
        add("validate_settlement_transition", inputs, expected, error)
    for inputs, error in [
        ((0, 1, "VND"), PaymentAmountMismatchError),
        ((1, 0, "VND"), PaymentAmountMismatchError),
        ((1, 1, "USD"), PaymentAmountMismatchError),
        ((99_000, 98_999, "VND"), PaymentAmountMismatchError),
        ((99_000, 99_000, "VND"), None),
    ]:
        add("validate_payment_amount", inputs, None, error)
    for day, minutes, valid in [
        ("missing", 0, True),
        ("missing", 30, False),
        ("monday", 120, True),
        ("monday", 121, False),
    ]:
        add("HybridAvailabilityRuleEngine.validate_daily_ceiling", (day, minutes), valid)
    for day, allocated, expected in [("missing", 0, 0), ("monday", 30, 90), ("monday", 130, 0)]:
        add(
            "HybridAvailabilityRuleEngine.calculate_remaining_capacity",
            (day, allocated, "MODE_A"),
            expected,
        )
    for day, expected in [("missing", 0), ("monday", 120)]:
        add(
            "HybridAvailabilityRuleEngine.calculate_remaining_capacity",
            (day, 0, "MODE_B"),
            expected,
        )
    return rows


def execute(case: BasisCase) -> object:
    """Arrange fresh aggregates, invoke the target and project its observable output."""
    values = case.inputs
    symbol = case.symbol
    if symbol == "StudySession.evaluate_early_stop_status":
        mode, minutes, completed, takeaway = values
        session = StudySession(
            session_mode=SessionMode(str(mode)),
            planned_minutes=60,
            actual_minutes=int(str(minutes)),
        )
        return session.evaluate_early_stop_status(
            has_completed_task=bool(completed), has_valid_takeaway=bool(takeaway)
        ).value
    if symbol == "StudySession._resolve_actual_minutes":
        elapsed, reported = values
        session = StudySession(started_at=NOW)
        return session._resolve_actual_minutes(
            NOW + timedelta(minutes=int(str(elapsed))),
            None if reported is None else int(str(reported)),
        )
    if symbol == "DailyCheckin.__post_init__":
        DailyCheckin(perceived_difficulty=int(str(values[0])), focus_level=int(str(values[1])))
        return None
    if symbol == "Task.is_overdue":
        status, offset = values
        task = Task(
            title="QA Task",
            status=TaskStatus(str(status)),
            scheduled_date=None
            if offset is None
            else date(2026, 12, 13) + timedelta(days=int(str(offset))),
        )
        return task.is_overdue(date(2026, 12, 13))
    if symbol == "Task.is_stalled":
        return Task(title="QA Task", reschedule_count=int(str(values[0]))).is_stalled()
    if symbol == "Task._validate_duration":
        return Task._validate_duration(int(str(values[0])))
    if symbol == "Task._validate_time_bounds":
        start, end = (None if v is None else NOW + timedelta(minutes=int(str(v))) for v in values)
        return Task._validate_time_bounds(start, end)
    if symbol.startswith("Task."):
        task = Task(title="QA Task", status=TaskStatus(str(values[0])), reschedule_count=2)
        getattr(task, symbol.split(".")[1])(NOW)
        if symbol == "Task.complete":
            assert task.completed_at == NOW and task.reschedule_count == 0
        if symbol in ("Task.cancel", "Task.return_to_backlog"):
            assert (
                task.scheduled_date is None
                and task.scheduled_start is None
                and task.scheduled_end is None
            )
        return task.status.value
    if symbol.startswith("ScheduleProposal."):
        proposal = ScheduleProposal(
            roadmap_id=generate_uuid7(),
            user_id=generate_uuid7(),
            status=ScheduleProposalStatus(str(values[0])),
        )
        getattr(proposal, symbol.split(".")[1])(NOW)
        return proposal.status.value
    if symbol == "compute_extended_premium_expiry":
        offset, plan = values
        expiry = compute_extended_premium_expiry(
            None if offset is None else NOW + timedelta(days=int(str(offset))), str(plan), NOW
        )
        return (expiry - NOW).days
    if symbol == "validate_settlement_transition":
        status, late, manual, recovery = values
        return validate_settlement_transition(
            str(status),
            allow_late_expired=bool(late),
            manual_reconcile=bool(manual),
            allow_terminal_recovery=bool(recovery),
        )
    if symbol == "validate_payment_amount":
        return validate_payment_amount(int(str(values[0])), int(str(values[1])), str(values[2]))
    profile = AvailabilityProfile.create_default(generate_uuid7())
    if symbol.endswith("validate_daily_ceiling"):
        return HybridAvailabilityRuleEngine.validate_daily_ceiling(
            profile, str(values[0]), int(str(values[1]))
        ).is_valid
    if symbol.endswith("calculate_remaining_capacity"):
        profile.mode = AvailabilityMode(str(values[2]))
        result = HybridAvailabilityRuleEngine.calculate_remaining_capacity(
            profile, str(values[0]), allocated_minutes=int(str(values[1]))
        )
        return result if isinstance(result, int) else sum(slot.duration_minutes for slot in result)
    raise AssertionError(f"Unknown witness target: {symbol}")
