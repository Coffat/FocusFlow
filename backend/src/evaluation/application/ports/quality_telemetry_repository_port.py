from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID

from src.evaluation.application.dtos.quality_telemetry import EvaluationQualitySignalsDTO


class EvaluationQualityTelemetryRepositoryPort(Protocol):
    """Read-only port for Evaluation-owned quality telemetry (`schedule_change_logs`, `milestone_proofs`)."""

    async def get_evaluation_quality_signals(
        self,
        *,
        user_id: UUID,
        roadmap_ids: Sequence[UUID],
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> EvaluationQualitySignalsDTO: ...

    async def get_system_evaluation_quality_signals(
        self,
        *,
        user_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        roadmap_ids: Sequence[UUID] = (),
        since: datetime | None = None,
    ) -> EvaluationQualitySignalsDTO: ...
