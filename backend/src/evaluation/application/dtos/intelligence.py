from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

ProveRoleLiteral = Literal["CONCEPTUAL", "EXAMPLE", "APPLICATION"]
ProveMistakeLiteral = Literal[
    "MISSING_FOUNDATION",
    "CONCEPT_MISCONCEPTION",
    "PROCESS_ERROR",
    "LACK_OF_PRACTICE",
    "NONE",
]
TakeawayAlignmentLiteral = Literal["ALIGNED", "SUPERFICIAL", "OFF_TOPIC", "CONTRADICTORY"]


class ProveQuestionItemSchema(BaseModel):
    """Single open-ended recall question generated for Prove Mode (UC-20, prompt v3)."""

    id: str = Field(..., min_length=1, max_length=16, description="Mã câu hỏi: q1, q2, hoặc q3.")
    prompt: str = Field(
        ...,
        min_length=5,
        max_length=500,
        description="Nội dung câu hỏi tự luận theo output_language gắn với cột mốc, nhiệm vụ hoặc khái niệm.",
    )
    role: ProveRoleLiteral | None = Field(
        default=None,
        description="q1=CONCEPTUAL (hiểu bản chất), q2=EXAMPLE (ví dụ/lỗi sai), q3=APPLICATION (vận dụng).",
    )
    concept_keys: list[str] = Field(
        default_factory=list,
        max_length=5,
        description="Mã khái niệm mà câu hỏi kiểm tra; CHỈ chọn từ danh sách `concepts` được cung cấp.",
    )
    assessment_focus: str = Field(
        default="",
        max_length=400,
        description=(
            "Ý cốt lõi mà một câu trả lời đúng PHẢI nêu được (dùng cho giám khảo, không hiển thị "
            "cho người học)."
        ),
    )


class TakeawayAlignmentSchema(BaseModel):
    """How well one learner Key Takeaway matches the milestone ground truth."""

    ref: str = Field(..., min_length=1, max_length=16, description="Mã takeaway, ví dụ `t1`.")
    flag: TakeawayAlignmentLiteral


class ProveQuestionsLLMOutput(BaseModel):
    """LLM output for Prove Mode question generation with Blind-Spot Probing (v3)."""

    questions: list[ProveQuestionItemSchema] = Field(
        ...,
        min_length=3,
        max_length=3,
        description="Đúng 3 câu hỏi: q1 (hiểu bản chất), q2 (ví dụ cụ thể/lỗi sai), q3 (vận dụng thực tế).",
    )
    takeaway_alignment: list[TakeawayAlignmentSchema] = Field(
        default_factory=list,
        max_length=30,
        description="Đánh giá độ khớp của từng takeaway (`t1`, `t2`...) với dữ liệu cột mốc.",
    )


class ProveAnswerFeedbackSchema(BaseModel):
    """Per-question evidence returned to the learner."""

    question_id: str = Field(..., min_length=1, max_length=32, description="Mã câu hỏi (q1..q3).")
    evidence: str = Field(
        ...,
        min_length=3,
        max_length=400,
        description="Bằng chứng khách quan trích từ câu trả lời và điểm cần cải thiện nếu có.",
    )
    is_addressed: bool = Field(
        default=False,
        description="True nếu câu trả lời thực sự giải quyết đúng trọng tâm câu hỏi.",
    )


class ProveQuestionGradeSchema(BaseModel):
    """Grader output for ONE answered question. The server clamps points to the role budget."""

    question_id: str = Field(..., min_length=1, max_length=16)
    points: int = Field(
        ...,
        ge=0,
        le=40,
        description="Điểm theo ngân sách vai trò: CONCEPTUAL 0..40, EXAMPLE 0..30, APPLICATION 0..30.",
    )
    is_addressed: bool = Field(
        ..., description="True chỉ khi câu trả lời đúng trọng tâm `assessment_focus`."
    )
    mistake_category: ProveMistakeLiteral = Field(
        default="NONE", description="Nguyên nhân gốc của lỗ hổng (Mistake Intelligence)."
    )
    evidence: str = Field(
        ...,
        min_length=3,
        max_length=400,
        description="Bằng chứng khách quan: câu trả lời đúng/sai ở đâu so với ground truth.",
    )


class ProveGradingLLMOutput(BaseModel):
    """Per-question rubric grades (v3); server owns total, threshold, verdict & calibration."""

    question_grades: list[ProveQuestionGradeSchema] = Field(..., min_length=1, max_length=3)
    corrective_action: str | None = Field(
        default=None,
        max_length=500,
        description="Hành động ôn tập ngắn gọn theo output_language nếu người học còn lỗ hổng.",
    )


class WeeklyReviewLLMOutput(BaseModel):
    """LLM output schema for supportive SRL Weekly Review feedback (UC-21)."""

    strengths_feedback: str = Field(
        ...,
        min_length=5,
        max_length=1000,
        description="Nhận xét điểm tích cực theo giọng khích lệ, chỉ dùng số liệu từ quantitative_summary.",
    )
    bottlenecks_feedback: str = Field(
        ...,
        min_length=5,
        max_length=1000,
        description="Nhận xét điểm nghẽn/khó khăn mang tính xây dựng, không phán xét, đúng số liệu nguồn.",
    )
    action_recommendations: str = Field(
        ...,
        min_length=5,
        max_length=1000,
        description="Từ 1 đến 3 hành động cụ thể, khả thi cho tuần tới.",
    )
    action_items: list[str] = Field(
        default_factory=list,
        max_length=3,
        description="Tối đa 3 hành động ngắn (mỗi mục một câu) bổ sung cho các cam kết đo được.",
    )


class GenerateProofResponseDTO(BaseModel):
    proof_id: UUID
    status: str
    questions: list[dict[str, Any]]


class SubmitProofRequestDTO(BaseModel):
    answers: list[dict[str, Any]] = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)


class ProveQuestionFeedbackDTO(BaseModel):
    question_id: str
    role: str
    points: int
    max_points: int
    answered: bool
    is_addressed: bool
    mistake_category: str | None = None
    evidence: str = ""


class ConceptMasteryChangeDTO(BaseModel):
    concept_key: str
    evidence_score: float = Field(ge=0, le=1)


class MilestoneProofResponseDTO(BaseModel):
    id: UUID
    milestone_id: UUID
    status: str
    score: int
    confidence: float
    corrective_action: str | None
    is_verified: bool = True
    calibration_error: float | None = None
    answer_evidence: list[dict[str, Any]] = Field(default_factory=list)
    attempt_no: int = 1
    question_feedback: list[ProveQuestionFeedbackDTO] = Field(default_factory=list)
    mistake_summary: list[str] = Field(
        default_factory=list, description="Các nhóm lỗi Mistake Intelligence phát hiện được."
    )
    next_attempt_allowed_at: datetime | None = None
    remediation_available: bool = False
    concept_mastery_changes: list[ConceptMasteryChangeDTO] = Field(default_factory=list)


class LatestMilestoneProofResponseDTO(BaseModel):
    id: UUID
    milestone_id: UUID
    status: str
    score: int | None = None
    confidence: float | None = None
    corrective_action: str | None = None
    is_verified: bool = False
    calibration_error: float | None = None
    questions: list[dict[str, Any]] = Field(default_factory=list)
    answer_evidence: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    attempt_no: int = 1
    question_feedback: list[ProveQuestionFeedbackDTO] = Field(default_factory=list)
    mistake_summary: list[str] = Field(default_factory=list)
    next_attempt_allowed_at: datetime | None = None
    remediation_available: bool = False


class MilestoneProofSummaryDTO(BaseModel):
    """Summary row for Prove Mode history list (`GET /api/v1/evaluation/proofs`)."""

    id: UUID
    roadmap_id: UUID | None = None
    milestone_id: UUID
    milestone_title: str | None = None
    status: str
    verified_score: int | None = None
    self_confidence_avg: float | None = None
    calibration_gap: float | None = None
    is_illusion_of_competence: bool = False
    created_at: datetime
    graded_at: datetime | None = None


class GenerateWeeklyReviewRequestDTO(BaseModel):
    roadmap_id: UUID
    period_start: date
    period_end: date
    reflection: dict[str, Any] = Field(default_factory=dict)
    # Learner's own tick for last period's NON-measurable action items: {action_id: done}.
    previous_action_marks: dict[str, bool] = Field(default_factory=dict)


class GenerateMonthlyReviewRequestDTO(BaseModel):
    roadmap_id: UUID
    year: int = Field(ge=2020, le=2100)
    month: int = Field(ge=1, le=12)
    reflection: dict[str, Any] = Field(default_factory=dict)
    previous_action_marks: dict[str, bool] = Field(default_factory=dict)

    def period(self) -> tuple[date, date]:
        start = date(self.year, self.month, 1)
        next_month = date(self.year + (self.month // 12), self.month % 12 + 1, 1)
        return start, date.fromordinal(next_month.toordinal() - 1)


class WeeklyReviewResponseDTO(BaseModel):
    id: UUID
    roadmap_id: UUID
    period_start: date
    period_end: date
    quantitative_summary: dict[str, Any]
    strengths_feedback: str
    bottlenecks_feedback: str
    action_recommendations: str
    user_reflection_payload: dict[str, Any]
    generated_at: datetime
    review_cycle: str = "WEEKLY"
    action_items: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Cam kết đo được cho kỳ tới: {id, text, metric_key?, target_value?, comparator?}.",
    )
    action_followup: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Kết quả thực hiện cam kết kỳ trước: {id, text, status, actual_value?}.",
    )


class DueConceptReviewDTO(BaseModel):
    """A concept whose spaced-repetition review is due (Intelligent Revision, UC-20)."""

    concept_key: str
    concept_name: str = ""
    mastery_level: str
    mastery_score: float
    next_review_at: datetime | None = None
    review_interval_days: int = 0
    mistake_pattern_summary: dict[str, int] = Field(default_factory=dict)
    roadmap_id: UUID | None = None
