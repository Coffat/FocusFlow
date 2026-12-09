"""Domain exceptions for Prove Mode assessment lifecycle."""

from __future__ import annotations

from datetime import datetime


class ProofAlreadyGradedError(Exception):
    """Raised when attempting to grade a MilestoneProof that is already graded."""

    code: str = "PROOF_ALREADY_GRADED"

    def __init__(
        self,
        message: str = (
            "Bài kiểm tra kiến thức này đã được chấm điểm trước đó. "
            "Vui lòng tạo bộ câu hỏi mới nếu bạn muốn làm lại."
        ),
    ) -> None:
        super().__init__(message)
        self.message = message


class ProveGradingUnavailableError(RuntimeError):
    """Raised when AI grading fails due to a technical, provider, or schema error."""

    code: str = "AI_GRADING_UNAVAILABLE"

    def __init__(
        self,
        message: str = (
            "Hệ thống chấm điểm AI tạm thời gián đoạn. "
            "Câu trả lời của bạn vẫn được giữ nguyên, vui lòng bấm thử chấm lại."
        ),
        *,
        reason_code: str = "PROVE_GRADER_UNAVAILABLE",
    ) -> None:
        super().__init__(message)
        self.message = message
        self.reason_code = reason_code


class ProveAttemptBlockedError(Exception):
    """Raised when a new Prove Mode attempt is not allowed yet (UC-20 retake governance)."""

    _MESSAGES: dict[str, str] = {
        "MILESTONE_HAS_NO_TASKS": "Cột mốc chưa có nhiệm vụ nào trong lịch học để kiểm tra kiến thức.",
        "MILESTONE_TASKS_INCOMPLETE": (
            "Hãy hoàn thành tất cả nhiệm vụ của cột mốc (kể cả buổi ôn tập bù) trước khi làm bài kiểm tra kiến thức."
        ),
        "ALREADY_PROVEN": "Cột mốc này đã được kiểm chứng đạt.",
        "PROVE_COOLDOWN_ACTIVE": (
            "Bạn cần ôn tập trước khi thử lại. Bài kiểm tra kiến thức sẽ mở lại sau thời gian chờ."
        ),
    }

    def __init__(
        self,
        reason_code: str,
        *,
        retry_at: datetime | None = None,
        incomplete_task_titles: tuple[str, ...] = (),
    ) -> None:
        self.reason_code = reason_code
        self.code = reason_code
        self.retry_at = retry_at
        self.incomplete_task_titles = incomplete_task_titles
        self.message = self._MESSAGES.get(
            reason_code, "Chưa thể bắt đầu kiểm tra kiến thức lúc này."
        )
        super().__init__(self.message)
