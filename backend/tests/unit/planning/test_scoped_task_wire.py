from uuid import uuid4

from src.planning.application.dtos.planning_dtos import TaskProposalLLMOutput
from src.planning.application.services.milestone_scoped_decomposer import (
    _bind_scoped_tasks,
    _scoped_response_schema,
)


def test_wire_omits_only_known_parent_and_preserves_quality_fields() -> None:
    full = TaskProposalLLMOutput.model_json_schema()["$defs"]["TaskItemLLMOutput"]
    wire = _scoped_response_schema()["$defs"]["TaskItemLLMOutput"]
    assert wire["properties"].keys() == full["properties"].keys() - {"milestone_id"}
    assert set(wire["required"]) == set(full["required"]) - {"milestone_id"}
    assert (
        "milestone_id"
        in TaskProposalLLMOutput.model_json_schema()["$defs"]["TaskItemLLMOutput"]["required"]
    )


def test_bind_before_validation_without_mutating_provider_response() -> None:
    mid = uuid4()
    task = dict(
        task_id="T1",
        title="Test",
        covered_outcome_ids=["M1-O1"],
        estimated_minutes=45,
        learning_objective="Compare",
        completion_criteria="Identify two differences",
    )
    raw = {"tasks": [task], "dependencies": []}
    proposal = TaskProposalLLMOutput.model_validate(_bind_scoped_tasks(raw, mid))
    assert proposal.tasks[0].milestone_id == str(mid)
    assert proposal.tasks[0].completion_criteria == task["completion_criteria"]
    assert "milestone_id" not in task
    # Never silently correct an explicitly conflicting ID before the coverage gate.
    other = str(uuid4())
    assert (
        _bind_scoped_tasks({"tasks": [dict(task, milestone_id=other)]}, mid)["tasks"][0][
            "milestone_id"
        ]
        == other
    )


def test_timed_exam_window_applies_only_to_short_study_days() -> None:
    from src.planning.application.services.milestone_scoped_decomposer import (
        _timed_practice_window,
    )
    from src.planning.domain.models.milestone import Milestone

    exam = Milestone(title="Writing", learning_outcomes=("Thi thử Writing 60 phút",))
    regular = Milestone(title="Grammar")
    assert _timed_practice_window([regular], 75) is None
    assert _timed_practice_window([exam], 0) is None
    assert _timed_practice_window([exam], 75) == 75
    assert _timed_practice_window([exam], 30) is None
    assert _timed_practice_window([exam], 120) is None


def test_timed_practice_prompt_keeps_approved_effort_without_goal_context() -> None:
    import json
    from datetime import date

    from src.planning.application.services.milestone_scoped_decomposer import (
        MilestoneScopedTaskDecomposer,
    )
    from src.planning.domain.models.milestone import Milestone
    from src.planning.domain.models.roadmap import Roadmap
    from src.planning.domain.services.validation_types import AvailabilityConfigurationDTO

    exam = Milestone(title="Mock test", estimated_effort_minutes=510)
    prompt = MilestoneScopedTaskDecomposer._build_milestone_prompt(
        milestone=exam,
        all_milestones=[exam],
        goal=None,
        roadmap=Roadmap(title="Writing"),
        availability=AvailabilityConfigurationDTO(),
        learner_profile=None,
        existing_tasks=(),
        prefetched_resources=(),
        harness_suffix="",
        start_date=date(2026, 12, 14),
        reference_date=date(2026, 12, 14),
        practice_window=75,
    )
    budget = json.loads(prompt.split("precomputed_schedule_budget: ")[1].splitlines()[0])
    assert budget["total_milestone_effort_minutes"] == 510
    assert budget["recommended_minutes_per_task"] <= 75
    assert budget["recommended_task_count_range"]["max_tasks"] >= 7
    assert "giữ đủ thời lượng thi" in prompt
