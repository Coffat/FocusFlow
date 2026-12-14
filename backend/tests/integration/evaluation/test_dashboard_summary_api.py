from uuid import UUID

from fastapi.testclient import TestClient

from src.evaluation.presentation.deps import get_current_evaluation_learner_id
from src.main import app


def test_dashboard_summary_endpoint_authenticated() -> None:
    test_user_id = UUID("00000000-0000-0000-0000-000000000001")
    app.dependency_overrides[get_current_evaluation_learner_id] = lambda: test_user_id

    try:
        client = TestClient(app)
        response = client.get("/api/v1/evaluation/dashboard-summary")

        assert response.status_code == 200
        data = response.json()

        assert "kpi" in data
        assert "monthly_hours" in data["kpi"]
        assert "streak_days" in data["kpi"]
        assert "active_roadmaps" in data
        assert "today_queue" in data
        assert "schedule_blocks" in data
        assert "ai_insight" in data
        assert "adaptation_status" in data
        assert "study_distribution" in data
    finally:
        app.dependency_overrides.pop(get_current_evaluation_learner_id, None)
