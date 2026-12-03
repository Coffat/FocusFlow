"""Shared Prove Mode v3 fixtures for integration tests (per-question grading, completed tasks)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from uuid6 import uuid7

from src.evaluation.application.dtos.intelligence import ProveGradingLLMOutput
from src.execution.infrastructure.orm.task_orm import TaskORM


def grade_payload(
    q1: int,
    q2: int,
    q3: int,
    *,
    corrective_action: str | None = None,
    evidence: tuple[str, str, str] = ("Đánh giá câu 1.", "Đánh giá câu 2.", "Đánh giá câu 3."),
) -> dict[str, Any]:
    """Per-question grader payload; total score = q1 + q2 + q3 when all three are answered."""
    return ProveGradingLLMOutput.model_validate(
        {
            "question_grades": [
                {
                    "question_id": qid,
                    "points": pts,
                    "is_addressed": pts > 0,
                    "mistake_category": "NONE" if pts > 0 else "LACK_OF_PRACTICE",
                    "evidence": ev,
                }
                for qid, pts, ev in zip(("q1", "q2", "q3"), (q1, q2, q3), evidence, strict=True)
            ],
            "corrective_action": corrective_action,
        }
    ).model_dump()


def completed_task(
    roadmap_id: UUID, milestone_id: UUID, title: str = "Hoàn thành bài học"
) -> TaskORM:
    """A COMPLETED task so the milestone satisfies the Prove Mode precondition (UC-20)."""
    now = datetime.now(UTC)
    return TaskORM(
        id=uuid7(),
        roadmap_id=roadmap_id,
        milestone_id=milestone_id,
        title=title,
        estimated_minutes=30,
        scheduled_date=date.today(),
        status="COMPLETED",
        completed_at=now,
        created_at=now,
        updated_at=now,
    )


async def add_completed_task(session: AsyncSession, roadmap_id: UUID, milestone_id: UUID) -> None:
    session.add(completed_task(roadmap_id, milestone_id))
    await session.flush()
