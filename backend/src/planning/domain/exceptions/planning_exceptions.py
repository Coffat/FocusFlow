from typing import Any
from uuid import UUID

from src.shared_kernel.domain.exceptions import DomainError


class PlanningDomainError(DomainError):
    """Base domain error for the Planning Bounded Context."""

    def __init__(self, message: str, code: str = "PLANNING_DOMAIN_ERROR") -> None:
        super().__init__(message=message, code=code)


class InvalidRoadmapStateTransitionError(PlanningDomainError):
    """Raised when a roadmap state transition violates SRS state machine rules."""

    def __init__(
        self,
        current_status: str,
        target_status: str,
        message: str | None = None,
    ) -> None:
        msg = message or "Không thể chuyển trạng thái lộ trình học tập ở thời điểm hiện tại."
        super().__init__(message=msg, code="INVALID_ROADMAP_STATE_TRANSITION")
        self.current_status = current_status
        self.target_status = target_status


class ActiveRoadmapLimitExceededError(PlanningDomainError):
    """Raised when activating a roadmap exceeds OS-02 tier limits (Free: 3, Premium: 15)."""

    def __init__(
        self,
        tier: str,
        current_active_count: int,
        max_allowed: int,
        message: str | None = None,
    ) -> None:
        tier_label = "Miễn phí" if str(tier or "").strip().upper() == "FREE" else str(tier)
        msg = message or (
            f"Gói {tier_label} chỉ cho phép tối đa {max_allowed} lộ trình đang học cùng lúc "
            f"(hiện đang có {current_active_count})."
        )
        super().__init__(message=msg, code="ACTIVE_ROADMAP_LIMIT_EXCEEDED")
        self.tier = tier
        self.current_active_count = current_active_count
        self.max_allowed = max_allowed


class UnapprovedMilestonesError(PlanningDomainError):
    """Raised when generating a Level-2 ScheduleProposal before Milestones are APPROVED (UC-07/UC-08)."""

    def __init__(
        self,
        message: str = "Cần xác nhận ít nhất một cột mốc trước khi lập lịch học chi tiết.",
    ) -> None:
        super().__init__(message=message, code="UNAPPROVED_MILESTONES")


class InvalidMilestoneSequenceError(PlanningDomainError):
    """Raised when milestones violate sequence order or count bounds (3..7 for AI)."""

    def __init__(
        self,
        message: str = "Danh sách cột mốc chưa hợp lệ về thứ tự hoặc số lượng.",
    ) -> None:
        super().__init__(message=message, code="INVALID_MILESTONE_SEQUENCE")


class ProposalValidationGateError(PlanningDomainError):
    """Raised when a ScheduleProposal fails Tier 1 or Tier 2 deterministic validation (UC-12 / ADR-009)."""

    def __init__(
        self,
        message: str = "Đề xuất lịch học chưa đáp ứng các ràng buộc thời gian và thứ tự học tập.",
        code: str = "AI_SCHEMA_VALIDATION_ERROR",
        violations: list[dict[str, object]] | None = None,
    ) -> None:
        super().__init__(message=message, code=code)
        self.violations = violations or []


class SoftOverflowConfirmationRequiredError(PlanningDomainError):
    """Raised on Apply or Domino Shift when Mode B has a <= 30m soft overflow on the last task of day without confirmation (BUSR-04)."""

    def __init__(
        self,
        overflow_minutes: int = 0,
        warnings: list[dict[str, Any]] | None = None,
        message: str | None = None,
    ) -> None:
        msg = message or (
            f"Lịch học có buổi cuối ngày vượt nhẹ {overflow_minutes} phút so với khung giờ rảnh. "
            "Vui lòng xác nhận nếu bạn đồng ý áp dụng lịch này."
        )
        super().__init__(message=msg, code="SOFT_OVERFLOW_CONFIRMATION_REQUIRED")
        self.overflow_minutes = overflow_minutes
        self.warnings: list[dict[str, Any]] = list(warnings or [])


class ActiveStudySessionBlocksPauseError(PlanningDomainError):
    """Raised when attempting to pause a roadmap while an IN_PROGRESS study session is active (UC-22)."""

    def __init__(
        self,
        message: str = (
            "Không thể tạm dừng lộ trình khi đang có phiên học diễn ra. "
            "Vui lòng hoàn thành hoặc kết thúc phiên học hiện tại trước khi tạm dừng."
        ),
    ) -> None:
        super().__init__(message=message, code="ACTIVE_STUDY_SESSION_BLOCKS_PAUSE")


class FreshCalendarConflictDetectedError(PlanningDomainError):
    """Raised on Apply when a fresh Google Calendar FreeBusy or active roadmap conflict is detected (AC-09)."""

    def __init__(
        self,
        conflicts: list[dict[str, object]] | None = None,
        message: str | None = None,
    ) -> None:
        msg = message or (
            "Phát hiện xung đột mới với lịch bận trên Google Calendar hoặc lộ trình khác đang học. "
            "Vui lòng bấm 'Tối ưu lại lịch' trước khi áp dụng."
        )
        super().__init__(message=msg, code="FRESH_CALENDAR_CONFLICT_DETECTED")
        self.conflicts = conflicts or []


class JudgeReviewConfirmationRequiredError(PlanningDomainError):
    """Raised on Apply when Tier 3 Pedagogical Judge marked proposal as NEEDS_REVIEW/REVIEW_PENDING without confirmation."""

    def __init__(
        self,
        judge_status: str = "NEEDS_REVIEW",
        advisory_warnings: list[str] | None = None,
        message: str | None = None,
    ) -> None:
        msg = message or (
            "Đề xuất lịch học có một số lưu ý cần bạn xem qua và xác nhận trước khi áp dụng."
        )
        super().__init__(message=msg, code="JUDGE_REVIEW_CONFIRMATION_REQUIRED")
        self.judge_status = judge_status
        self.advisory_warnings = advisory_warnings or []


class PartialScheduleConfirmationRequiredError(PlanningDomainError):
    def __init__(self) -> None:
        super().__init__(
            message=(
                "Lịch chỉ xếp được một phần lộ trình trước ngày mục tiêu. "
                "Hãy xác nhận giữ phần bài học còn lại để học sau."
            ),
            code="PARTIAL_SCHEDULE_CONFIRMATION_REQUIRED",
        )


class PlanInfeasibleError(PlanningDomainError):
    def __init__(self, schedulable_ratio: float) -> None:
        super().__init__(
            message=(
                "Mục tiêu hiện chưa khả thi với ngày đích và quỹ thời gian rảnh đã chọn. "
                "Vui lòng gia hạn ngày mục tiêu, tăng thời gian rảnh hoặc thu hẹp phạm vi."
            ),
            code="PLAN_INFEASIBLE",
        )
        self.schedulable_ratio = schedulable_ratio


class GoalNotFoundError(PlanningDomainError):
    """Raised when a goal is not found or does not belong to the current user (IDOR protection)."""

    def __init__(self, message: str | UUID = "Không tìm thấy mục tiêu học tập.") -> None:
        msg = "Không tìm thấy mục tiêu học tập." if isinstance(message, UUID) else message
        super().__init__(message=msg, code="GOAL_NOT_FOUND")


class InvalidClarificationSessionError(PlanningDomainError):
    """Raised when a clarification session/round/question does not match server state."""

    def __init__(
        self,
        message: str = "Phiên làm rõ mục tiêu không hợp lệ hoặc đã kết thúc.",
    ) -> None:
        super().__init__(message=message, code="INVALID_CLARIFICATION_SESSION")


class RoadmapNotFoundError(PlanningDomainError):
    """Raised when a roadmap is not found or does not belong to the current user (IDOR protection)."""

    def __init__(self, message: str | UUID = "Không tìm thấy lộ trình học tập.") -> None:
        msg = "Không tìm thấy lộ trình học tập." if isinstance(message, UUID) else message
        super().__init__(message=msg, code="ROADMAP_NOT_FOUND")


class ScheduleProposalNotFoundError(PlanningDomainError):
    """Raised when a schedule proposal is not found or does not belong to the current user."""

    def __init__(self, message: str | UUID = "Không tìm thấy bản đề xuất lịch học.") -> None:
        msg = "Không tìm thấy bản đề xuất lịch học." if isinstance(message, UUID) else message
        super().__init__(message=msg, code="SCHEDULE_PROPOSAL_NOT_FOUND")


class UnauthorizedToolCallError(PlanningDomainError):
    """Raised when an AI stage attempts to invoke a tool not permitted for that stage."""

    def __init__(
        self,
        tool_name: str,
        stage: str,
        message: str | None = None,
    ) -> None:
        msg = message or "Thao tác tra cứu dữ liệu của AI không được phép ở bước này."
        super().__init__(message=msg, code="UNAUTHORIZED_TOOL_CALL")
        self.tool_name = tool_name
        self.stage = stage


class ToolInputValidationError(PlanningDomainError):
    """Raised when tool arguments fail deterministic validation."""

    def __init__(
        self,
        tool_name: str,
        message: str | None = None,
        *,
        reason: str | None = None,
    ) -> None:
        msg = reason or message or "Tham số tra cứu học liệu không hợp lệ."
        super().__init__(message=msg, code="TOOL_INPUT_VALIDATION_ERROR")
        self.tool_name = tool_name
        self.reason = msg


class ToolCallLimitExceededError(PlanningDomainError):
    """Raised when tool invocations exceed max_tool_calls in a single stage."""

    def __init__(
        self,
        stage: str = "",
        max_calls: int = 4,
        message: str | None = None,
    ) -> None:
        msg = message or "AI đã vượt quá số lượt tra cứu học liệu cho phép trong một bước."
        super().__init__(message=msg, code="TOOL_CALL_LIMIT_EXCEEDED")
        self.stage = stage
        self.max_calls = max_calls


class AIExecutionError(PlanningDomainError):
    """Raised when an external AI service fails or is unavailable."""

    def __init__(
        self,
        message: str = "Hệ thống AI hiện đang bận hoặc gặp sự cố kết nối. Vui lòng bấm 'Thử lại' sau giây lát.",
    ) -> None:
        super().__init__(message=message, code="AI_EXECUTION_ERROR")


class ScopeApprovalRequiredError(PlanningDomainError):
    """Raised when a FIT_CAPACITY scope proposal requires explicit learner confirmation of the current version."""

    def __init__(
        self,
        *,
        preliminary_feasibility: dict[str, object] | None = None,
        scope_proposal_version: int | None = None,
        scope_proposal_hash: str | None = None,
        message: str | None = None,
    ) -> None:
        msg = message or (
            "Lộ trình vượt quá quỹ thời gian hiện tại và cần bạn xác nhận phương án thu gọn phạm vi "
            "phù hợp với quỹ thời gian trước khi tiếp tục."
        )
        super().__init__(message=msg, code="SCOPE_APPROVAL_REQUIRED")
        self.preliminary_feasibility = dict(preliminary_feasibility or {})
        self.scope_proposal_version = scope_proposal_version
        self.scope_proposal_hash = scope_proposal_hash


class InsufficientCapacityError(PlanningDomainError):
    """Raised when preliminary milestone feasibility is PRELIMINARY_UNSCHEDULABLE."""

    def __init__(
        self,
        *,
        preliminary_feasibility: dict[str, object] | None = None,
        hard_packable_capacity_minutes: int = 0,
        message: str | None = None,
    ) -> None:
        msg = message or (
            "Quỹ thời gian rảnh hiện tại chưa đủ để xếp dù chỉ cột mốc nền tảng đầu tiên. "
            "Vui lòng gia hạn ngày mục tiêu hoặc tăng thời gian học hàng tuần."
        )
        super().__init__(message=msg, code="PRELIMINARY_UNSCHEDULABLE")
        self.preliminary_feasibility = dict(preliminary_feasibility or {})
        self.hard_packable_capacity_minutes = hard_packable_capacity_minutes


class IdempotencyInProgressError(PlanningDomainError):
    """Raised when a concurrent request with the same Idempotency-Key is still in flight."""

    def __init__(
        self,
        message: str = "Yêu cầu trước đó của bạn vẫn đang được xử lý. Vui lòng chờ trong giây lát.",
    ) -> None:
        super().__init__(message=message, code="IDEMPOTENCY_REQUEST_IN_PROGRESS")


class ProposalSupersededError(PlanningDomainError):
    """Raised when re-applying an APPLIED proposal that was superseded or mismatched idempotency."""

    def __init__(
        self,
        message: str = "Đề xuất lịch học này đã được thay thế bởi phiên bản mới hơn.",
        code: str = "PROPOSAL_SUPERSEDED",
    ) -> None:
        super().__init__(message=message, code=code)


class UnappliedDraftExistsError(PlanningDomainError):
    """Raised when a simulation would discard a draft the learner has not decided on yet."""

    def __init__(self) -> None:
        super().__init__(
            message=(
                "Bạn đang có một bản nháp lịch học chưa áp dụng. "
                "Thử kịch bản mới sẽ thay thế bản nháp đó."
            ),
            code="UNAPPLIED_DRAFT_EXISTS",
        )


class RoadmapReadOnlyError(PlanningDomainError):
    """Raised when attempting to mutate tasks of a COMPLETED or ARCHIVED roadmap."""

    def __init__(
        self,
        message: str = "Lộ trình đã hoàn thành hoặc đã lưu trữ nên không thể chỉnh sửa.",
    ) -> None:
        super().__init__(message=message, code="ROADMAP_READ_ONLY")


class RescheduleBudgetExhaustedError(PlanningDomainError):
    """Raised when weekly overdue reschedule budget for a roadmap is exhausted (FR-ADAPT-001)."""

    def __init__(
        self,
        message: str = (
            "Số lượt dời lịch quá hạn trong tuần đã hết. "
            "Bạn có thể chọn bài học tối thiểu hoặc chia nhỏ bài học để tiếp tục."
        ),
    ) -> None:
        super().__init__(message=message, code="RESCHEDULE_BUDGET_EXHAUSTED")


class RevisionNotPossibleError(PlanningDomainError):
    """A remedial REVISION block cannot be proposed/applied right now (Prove Mode v2, UC-20).

    Codes: REVISION_SOURCE_REQUIRED, PROOF_NOT_REMEDIABLE, MILESTONE_NOT_IN_ROADMAP,
    CONCEPT_NOT_IN_ROADMAP, NO_OFFICIAL_SCHEDULE, NO_REVISION_SLOT_AVAILABLE, REVISION_SLOT_TAKEN.
    """

    def __init__(self, message: str, code: str) -> None:
        super().__init__(message=message, code=code)
