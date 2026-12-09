from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from src.account.domain.services.mastery_policy import EvidenceType, MasteryLevel
from src.shared_kernel.domain.base import generate_uuid7, utc_now


class MemoryEpistemicLevel(StrEnum):
    EXPLICIT = "EXPLICIT"
    OBSERVED = "OBSERVED"
    INFERRED = "INFERRED"


class MemoryStatus(StrEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"


class MemoryCategory(StrEnum):
    PREFERENCE = "PREFERENCE"
    BEHAVIOR = "BEHAVIOR"
    KNOWLEDGE = "KNOWLEDGE"
    INTERACTION = "INTERACTION"


class InvalidLearnerMemoryError(ValueError):
    pass


@dataclass(frozen=True)
class LearnerMemoryItem:
    user_id: UUID
    memory_key: str
    value: dict[str, Any]
    category: MemoryCategory
    epistemic_level: MemoryEpistemicLevel
    confidence: float
    sample_size: int
    evidence: tuple[dict[str, Any], ...]
    observation_started_at: datetime | None = None
    observation_ended_at: datetime | None = None
    status: MemoryStatus = MemoryStatus.PENDING
    id: UUID = field(default_factory=generate_uuid7)
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        if not self.memory_key.strip():
            raise InvalidLearnerMemoryError("Mã ghi nhớ không được để trống.")
        if not 0 <= self.confidence <= 1:
            raise InvalidLearnerMemoryError("Độ tin cậy phải nằm trong khoảng từ 0 đến 1.")
        if self.sample_size < 0:
            raise InvalidLearnerMemoryError("Số lượng mẫu quan sát không được âm.")
        if self.epistemic_level is MemoryEpistemicLevel.EXPLICIT:
            if self.status is not MemoryStatus.CONFIRMED or self.confidence != 1:
                raise InvalidLearnerMemoryError(
                    "Ghi nhớ trực tiếp phải ở trạng thái đã xác nhận với độ tin cậy bằng 1."
                )
        if self.epistemic_level is MemoryEpistemicLevel.INFERRED:
            if self.sample_size < 3 or self.confidence < 0.7:
                raise InvalidLearnerMemoryError(
                    "Ghi nhớ suy luận yêu cầu ít nhất 3 mẫu quan sát và độ tin cậy từ 0.7 trở lên."
                )
            if self.observation_started_at is None or self.observation_ended_at is None:
                raise InvalidLearnerMemoryError(
                    "Ghi nhớ suy luận cần có khoảng thời gian quan sát."
                )
            if len(self.evidence) < 7:
                raise InvalidLearnerMemoryError(
                    "Ghi nhớ suy luận cần có ít nhất 7 bằng chứng quan sát."
                )

    def confirm(self) -> "LearnerMemoryItem":
        return replace(self, status=MemoryStatus.CONFIRMED, updated_at=utc_now())

    def reject(self) -> "LearnerMemoryItem":
        return replace(self, status=MemoryStatus.REJECTED, updated_at=utc_now())

    def edit(self, value: dict[str, Any]) -> "LearnerMemoryItem":
        if not value:
            raise InvalidLearnerMemoryError("Giá trị ghi nhớ không được để trống.")
        return replace(
            self,
            value=value,
            epistemic_level=MemoryEpistemicLevel.EXPLICIT,
            confidence=1,
            status=MemoryStatus.CONFIRMED,
            updated_at=utc_now(),
        )


@dataclass(frozen=True)
class LearnerConceptMastery:
    user_id: UUID
    concept_key: str
    mastery_score: float
    evidence_count: int
    last_evidence_type: str
    id: UUID = field(default_factory=generate_uuid7)
    updated_at: datetime = field(default_factory=utc_now)
    mastery_level: str = MasteryLevel.NOVICE.value
    next_review_at: datetime | None = None
    review_interval_days: int = 0
    consecutive_passes: int = 0
    mistake_pattern_summary: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not 0 <= self.mastery_score <= 1:
            raise ValueError("Điểm mức độ thành thạo phải nằm trong khoảng từ 0 đến 1.")
        if self.evidence_count < 1:
            raise ValueError("Mức độ thành thạo cần có ít nhất một bằng chứng.")
        if self.last_evidence_type not in EvidenceType.__members__:
            raise ValueError(
                "Hoàn thành nhiệm vụ không phải là bằng chứng đánh giá mức độ thành thạo."
            )
        if self.mastery_level not in MasteryLevel.__members__:
            raise ValueError("Mức độ thành thạo không hợp lệ.")

    def is_due_for_review(self, now: datetime) -> bool:
        return self.next_review_at is not None and self.next_review_at <= now
