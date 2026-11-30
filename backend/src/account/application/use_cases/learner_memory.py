from typing import Literal
from uuid import UUID

from src.account.application.dtos.learner_memory import (
    ConceptMasteryItemDTO,
    ConceptMasteryListResponseDTO,
    LearnerMemoryResponseDTO,
    UpdateLearnerMemoryRequestDTO,
)
from src.account.application.ports.learner_memory_repository_port import (
    LearnerMemoryRepositoryPort,
)
from src.account.domain.models.learner_memory import LearnerMemoryItem
from src.planning.public_api import MilestoneExecutionContextDTO, PlanningExecutionBridgePort
from src.shared_kernel.application.uow import AsyncUnitOfWork

_ILLUSION_CONFIDENCE_THRESHOLD = 0.8  # Equivalent to >= 80% (or >= 4.0 / 5.0) self-confidence
_ILLUSION_MASTERY_THRESHOLD = 0.6  # Equivalent to < 60% mastery


class LearnerMemoryNotFoundError(LookupError):
    pass


def _to_dto(item: LearnerMemoryItem) -> LearnerMemoryResponseDTO:
    return LearnerMemoryResponseDTO(
        id=item.id,
        memory_key=item.memory_key,
        value=item.value,
        category=item.category.value,
        epistemic_level=item.epistemic_level.value,
        confidence=item.confidence,
        sample_size=item.sample_size,
        evidence=list(item.evidence),
        status=item.status.value,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def _mastery_status(score: float) -> Literal["MASTERED", "DEVELOPING", "NEEDS_REINFORCEMENT"]:
    if score >= 0.8:
        return "MASTERED"
    if score >= 0.5:
        return "DEVELOPING"
    return "NEEDS_REINFORCEMENT"


def _normalize_confidence_to_unit(
    value: dict[str, object],
) -> float | None:
    """Extract self-confidence from a memory payload and normalize to 0.0..1.0."""
    raw_conf = value.get("confidence")
    if raw_conf is None:
        raw_conf = value.get("confidence_score")
    if isinstance(raw_conf, (int, float)) and not isinstance(raw_conf, bool):
        num = float(raw_conf)
        if 0.0 <= num <= 1.0:
            return round(num, 4)
        if 1.0 < num <= 5.0:
            return round(num / 5.0, 4)
        if 5.0 < num <= 100.0:
            return round(num / 100.0, 4)

    raw_pct = value.get("confidence_pct")
    if isinstance(raw_pct, (int, float)) and not isinstance(raw_pct, bool):
        pct = max(0.0, min(100.0, float(raw_pct)))
        return round(pct / 100.0, 4)

    return None


_TECHNICAL_ACRONYMS: dict[str, str] = {
    "sql": "SQL",
    "api": "API",
    "rest": "REST",
    "jwt": "JWT",
    "http": "HTTP",
    "https": "HTTPS",
    "json": "JSON",
    "html": "HTML",
    "css": "CSS",
    "io": "IO",
    "asyncio": "AsyncIO",
    "rbac": "RBAC",
    "orm": "ORM",
    "dag": "DAG",
    "cli": "CLI",
    "url": "URL",
    "pdf": "PDF",
    "k8s": "K8s",
    "ci/cd": "CI/CD",
}


def _format_concept_token(token: str) -> str:
    lower = token.lower()
    if lower in _TECHNICAL_ACRONYMS:
        return _TECHNICAL_ACRONYMS[lower]
    if "/" in token:
        return "/".join(
            _TECHNICAL_ACRONYMS.get(part.lower(), part.capitalize()) for part in token.split("/")
        )
    return token.capitalize()


def _derive_concept_name(
    concept_key: str,
    milestones_by_id: dict[UUID, MilestoneExecutionContextDTO],
) -> str:
    if concept_key.startswith("milestone:"):
        raw_id = concept_key.removeprefix("milestone:").strip()
        try:
            milestone_uuid = UUID(raw_id)
        except ValueError:
            milestone_uuid = None
        if milestone_uuid is not None:
            if milestone_uuid in milestones_by_id:
                return milestones_by_id[milestone_uuid].title
            return "Cột mốc đã lưu trữ"
    cleaned = concept_key.replace(":", " ").replace("_", " ").replace("-", " ").strip()
    if not cleaned:
        return concept_key
    tokens = cleaned.split()
    formatted: list[str] = []
    idx = 0
    while idx < len(tokens):
        if (
            idx + 1 < len(tokens)
            and tokens[idx].lower() == "ci"
            and tokens[idx + 1].lower() == "cd"
        ):
            formatted.append("CI/CD")
            idx += 2
            continue
        formatted.append(_format_concept_token(tokens[idx]))
        idx += 1
    return " ".join(formatted)


class ListLearnerMemoryUseCase:
    def __init__(self, repository: LearnerMemoryRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, user_id: UUID) -> list[LearnerMemoryResponseDTO]:
        return [_to_dto(item) for item in await self._repository.list_active(user_id)]


class ListConceptMasteriesUseCase:
    """List learner concept masteries with calibration gap and illusion-of-competence flags."""

    def __init__(
        self,
        repository: LearnerMemoryRepositoryPort,
        planning_bridge: PlanningExecutionBridgePort | None = None,
    ) -> None:
        self._repository = repository
        self._planning_bridge = planning_bridge

    async def execute(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID | None = None,
    ) -> ConceptMasteryListResponseDTO:
        milestones_by_id: dict[UUID, MilestoneExecutionContextDTO] = {}
        allowed_concept_keys: set[str] | None = None

        if roadmap_id is not None:
            if self._planning_bridge is not None:
                roadmaps = await self._planning_bridge.get_user_roadmaps_context(
                    user_id=user_id,
                    roadmap_id=roadmap_id,
                )
                if not roadmaps:
                    return ConceptMasteryListResponseDTO(
                        items=[],
                        total=0,
                        illusion_of_competence_count=0,
                    )
                milestones_by_id = await self._planning_bridge.get_milestones_context([roadmap_id])
                allowed_concept_keys = {f"milestone:{mid}" for mid in milestones_by_id}
        elif self._planning_bridge is not None:
            roadmaps = await self._planning_bridge.get_user_roadmaps_context(user_id=user_id)
            if roadmaps:
                milestones_by_id = await self._planning_bridge.get_milestones_context(
                    [rm.roadmap_id for rm in roadmaps]
                )

        masteries = await self._repository.list_concept_masteries(user_id)
        if roadmap_id is not None:
            roadmap_token = str(roadmap_id)
            if allowed_concept_keys is not None:
                masteries = [
                    m
                    for m in masteries
                    if m.concept_key in allowed_concept_keys or roadmap_token in m.concept_key
                ]
            else:
                masteries = [m for m in masteries if roadmap_token in m.concept_key]

        if not masteries:
            return ConceptMasteryListResponseDTO(
                items=[],
                total=0,
                illusion_of_competence_count=0,
            )

        active_memories = await self._repository.list_active(user_id)
        confidence_by_concept: dict[str, float] = {}
        for mem in active_memories:
            conf = _normalize_confidence_to_unit(mem.value)
            if conf is None:
                continue
            if mem.memory_key.startswith("prove_mode:"):
                target_key = mem.memory_key.removeprefix("prove_mode:")
                confidence_by_concept[target_key] = conf
            elif mem.memory_key.startswith("confidence:"):
                target_key = mem.memory_key.removeprefix("confidence:")
                confidence_by_concept[target_key] = conf
            else:
                explicit_key = mem.value.get("concept_key")
                if isinstance(explicit_key, str) and explicit_key.strip():
                    confidence_by_concept[explicit_key.strip()] = conf

        items: list[ConceptMasteryItemDTO] = []
        illusion_count = 0
        for mastery in masteries:
            score = round(float(mastery.mastery_score), 4)
            mastery_pct = round(score * 100.0, 2)
            conf_score = confidence_by_concept.get(mastery.concept_key)
            if conf_score is not None:
                conf_pct = round(conf_score * 100.0, 2)
                calibration_gap: float | None = round(conf_pct - mastery_pct, 2)
                is_illusion = (
                    conf_score >= _ILLUSION_CONFIDENCE_THRESHOLD
                    and score < _ILLUSION_MASTERY_THRESHOLD
                )
            else:
                calibration_gap = None
                is_illusion = False

            if is_illusion:
                illusion_count += 1

            items.append(
                ConceptMasteryItemDTO(
                    id=mastery.id,
                    concept_key=mastery.concept_key,
                    concept_name=_derive_concept_name(mastery.concept_key, milestones_by_id),
                    mastery_score=score,
                    mastery_pct=mastery_pct,
                    status=_mastery_status(score),
                    evidence_count=mastery.evidence_count,
                    last_evidence_type=mastery.last_evidence_type,
                    confidence_score=conf_score,
                    calibration_gap=calibration_gap,
                    is_illusion_of_competence=is_illusion,
                    updated_at=mastery.updated_at,
                )
            )

        return ConceptMasteryListResponseDTO(
            items=items,
            total=len(items),
            illusion_of_competence_count=illusion_count,
        )


class UpdateLearnerMemoryUseCase:
    def __init__(self, repository: LearnerMemoryRepositoryPort, uow: AsyncUnitOfWork) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(
        self, user_id: UUID, memory_id: UUID, request: UpdateLearnerMemoryRequestDTO
    ) -> LearnerMemoryResponseDTO:
        item = await self._repository.get_owned(memory_id, user_id)
        if item is None:
            raise LearnerMemoryNotFoundError
        if request.action == "confirm":
            updated = item.confirm()
        elif request.action == "reject":
            updated = item.reject()
        else:
            if request.value is None:
                raise ValueError("value is required for edit")
            updated = item.edit(request.value)
        await self._repository.save(updated)
        await self._uow.commit()
        return _to_dto(updated)


class ResetLearnerMemoryUseCase:
    def __init__(self, repository: LearnerMemoryRepositoryPort, uow: AsyncUnitOfWork) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, user_id: UUID, *, confirmed: bool) -> None:
        if not confirmed:
            raise ValueError("explicit confirmation is required")
        await self._repository.reset_profile(user_id)
        await self._uow.commit()
