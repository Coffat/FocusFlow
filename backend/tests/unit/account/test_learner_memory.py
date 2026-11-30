import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from src.account.application.use_cases.learner_memory import _derive_concept_name
from src.account.domain.models.learner_memory import (
    InvalidLearnerMemoryError,
    LearnerConceptMastery,
    LearnerMemoryItem,
    MemoryCategory,
    MemoryEpistemicLevel,
    MemoryStatus,
)
from src.planning.public_api import MilestoneExecutionContextDTO


def test_explicit_memory_is_always_confirmed() -> None:
    item = LearnerMemoryItem(
        user_id=uuid4(),
        memory_key="preferred.session_length",
        value={"minutes": 45},
        category=MemoryCategory.PREFERENCE,
        epistemic_level=MemoryEpistemicLevel.EXPLICIT,
        confidence=1,
        sample_size=1,
        evidence=(),
        status=MemoryStatus.CONFIRMED,
    )
    assert item.status is MemoryStatus.CONFIRMED


def test_inferred_memory_requires_threshold_and_seven_evidence_records() -> None:
    now = datetime.now(UTC)
    with pytest.raises(InvalidLearnerMemoryError):
        LearnerMemoryItem(
            user_id=uuid4(),
            memory_key="focus.peak",
            value={"period": "EVENING"},
            category=MemoryCategory.BEHAVIOR,
            epistemic_level=MemoryEpistemicLevel.INFERRED,
            confidence=0.69,
            sample_size=2,
            evidence=({},),
            observation_started_at=now - timedelta(days=7),
            observation_ended_at=now,
        )


def test_mastery_rejects_plain_task_completion() -> None:
    with pytest.raises(ValueError, match="not mastery evidence"):
        LearnerConceptMastery(
            user_id=uuid4(),
            concept_key="dag",
            mastery_score=0.5,
            evidence_count=1,
            last_evidence_type="TASK_COMPLETED",
        )
    with pytest.raises(ValueError, match="not mastery evidence"):
        LearnerConceptMastery(
            user_id=uuid4(),
            concept_key="dag",
            mastery_score=0.5,
            evidence_count=1,
            last_evidence_type="EVIDENCED_TAKEAWAY",
        )

    valid = LearnerConceptMastery(
        user_id=uuid4(),
        concept_key="dag",
        mastery_score=0.85,
        evidence_count=2,
        last_evidence_type="PROVE_MODE",
    )
    assert valid.last_evidence_type == "PROVE_MODE"


def test_derive_concept_name_archived_milestone_uuid_fallback_and_resolved_title() -> None:
    existing_mid = uuid4()
    archived_mid = uuid4()
    roadmap_id = uuid4()
    milestones_by_id = {
        existing_mid: MilestoneExecutionContextDTO(
            milestone_id=existing_mid,
            roadmap_id=roadmap_id,
            sequence_order=1,
            title="Thiết kế REST API với FastAPI",
        )
    }

    assert (
        _derive_concept_name(f"milestone:{existing_mid}", milestones_by_id)
        == "Thiết kế REST API với FastAPI"
    )
    assert (
        _derive_concept_name(f"milestone:{archived_mid}", milestones_by_id) == "Cột mốc đã lưu trữ"
    )


@pytest.mark.parametrize(
    ("concept_key", "expected"),
    [
        ("sql_indexing_basics", "SQL Indexing Basics"),
        ("rest_api_jwt_auth", "REST API JWT Auth"),
        ("http_https_json_payloads", "HTTP HTTPS JSON Payloads"),
        ("html-css-layout", "HTML CSS Layout"),
        ("python:asyncio_io_model", "Python AsyncIO IO Model"),
        ("rbac_orm_dag_cli_url_pdf", "RBAC ORM DAG CLI URL PDF"),
        ("k8s_ci/cd_pipeline", "K8s CI/CD Pipeline"),
        ("ci_cd_automation", "CI/CD Automation"),
    ],
)
def test_derive_concept_name_preserves_technical_acronyms(concept_key: str, expected: str) -> None:
    assert _derive_concept_name(concept_key, {}) == expected


def test_account_tasks_cold_start_registers_users_table_in_base_metadata() -> None:
    backend_dir = Path(__file__).resolve().parents[3]
    probe = (
        "import src.account.presentation.tasks; "
        "from src.shared_kernel.infrastructure.database.session import Base; "
        "tables = set(Base.metadata.tables.keys()); "
        "assert 'users' in tables, f'Missing users table: {sorted(tables)}'; "
        "assert 'learner_memory_items' in tables, f'Missing learner_memory_items: {sorted(tables)}'; "
        "assert 'learner_concept_masteries' in tables, f'Missing learner_concept_masteries: {sorted(tables)}'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(backend_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Cold-start metadata check failed:\n{proc.stderr}\n{proc.stdout}"
