from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class LearnerMemoryResponseDTO(BaseModel):
    id: UUID
    memory_key: str
    value: dict[str, Any]
    category: str
    epistemic_level: str
    confidence: float
    sample_size: int
    evidence: list[dict[str, Any]]
    status: str
    created_at: datetime
    updated_at: datetime


class UpdateLearnerMemoryRequestDTO(BaseModel):
    action: Literal["confirm", "edit", "reject"]
    value: dict[str, Any] | None = None


class ResetLearnerMemoryRequestDTO(BaseModel):
    confirm: bool = Field(description="Must be true after explicit learner confirmation")


class ConceptMasteryItemDTO(BaseModel):
    id: UUID
    concept_key: str
    concept_name: str
    mastery_score: float = Field(ge=0.0, le=1.0, description="Mastery score on 0..1 scale")
    mastery_pct: float = Field(ge=0.0, le=100.0, description="Mastery score scaled to 0..100")
    status: Literal["MASTERED", "DEVELOPING", "NEEDS_REINFORCEMENT"]
    evidence_count: int = Field(ge=1)
    last_evidence_type: str
    confidence_score: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Self-reported confidence on 0..1 scale when available",
    )
    calibration_gap: float | None = Field(
        default=None,
        description="Self-confidence (0..100) minus mastery_pct (0..100); positive indicates overconfidence",
    )
    is_illusion_of_competence: bool = False
    updated_at: datetime


class ConceptMasteryListResponseDTO(BaseModel):
    items: list[ConceptMasteryItemDTO]
    total: int
    illusion_of_competence_count: int
