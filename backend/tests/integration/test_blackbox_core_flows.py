"""Hộp đen qua hợp đồng HTTP cho nghiệp vụ lõi: thời gian rảnh, nhiệm vụ, phiên học.

Dữ liệu vào và kết quả mong đợi lấy từ SRS (FR-AVAIL-001/002, FR-TASK-001,
FR-SESSION-001/002/003, OS-01, OS-06), không lấy từ mã xử lý. Mỗi ca chỉ quan sát
mã HTTP và nội dung phản hồi. CSDL chỉ được chạm tới khi dựng tiền điều kiện.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import delete, update
from uuid6 import uuid7

from src.account.infrastructure.orm.user_orm import AIQuotaORM, LearnerProfileORM, UserORM
from src.account.presentation.deps import get_current_learner_id
from src.execution.infrastructure.orm.session_orm import StudySessionORM
from src.main import app
from src.planning.infrastructure.orm.planning_orm import MilestoneORM, RoadmapORM
from src.shared_kernel.infrastructure.database.session import async_session_factory

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
VALID_TAKEAWAY = "Hôm nay tôi hiểu cách chia nhỏ bài toán lớn thành từng bước rõ ràng"


@dataclass(frozen=True)
class Learner:
    client: AsyncClient
    roadmap_id: str
    milestone_id: str

    async def create_task(self, minutes: int = 60) -> Response:
        return await self.client.post(
            "/api/v1/tasks",
            json={
                "roadmap_id": self.roadmap_id,
                "milestone_id": self.milestone_id,
                "title": "Bài luyện tập",
                "estimated_minutes": minutes,
            },
        )

    async def start_session(self, mode: str, planned: int, elapsed: int) -> tuple[str, str]:
        """Mở phiên qua API rồi lùi mốc bắt đầu để mô phỏng số phút đã trôi qua."""
        task_id = (await self.create_task()).json()["id"]
        started = await self.client.post(
            "/api/v1/sessions/start",
            json={"task_ids": [task_id], "session_mode": mode, "planned_minutes": planned},
        )
        assert started.status_code == 201, started.text
        session_id = started.json()["id"]
        async with async_session_factory() as db:
            await db.execute(
                update(StudySessionORM)
                .where(StudySessionORM.id == UUID(session_id))
                .values(started_at=datetime.now(UTC) - timedelta(minutes=elapsed, seconds=5))
            )
            await db.commit()
        return session_id, task_id

    async def finalize(self, session_id: str, **body: object) -> Response:
        return await self.client.post(f"/api/v1/sessions/{session_id}/finalize", json=body)


@pytest.fixture
async def learner() -> AsyncGenerator[Learner]:
    user_id, now = uuid7(), datetime.now(UTC)
    async with async_session_factory() as db:
        db.add(
            UserORM(
                id=user_id,
                email=f"blackbox_{user_id.hex}@example.com",
                password_hash="not-a-real-hash",
                full_name="Black-box Learner",
                timezone="Asia/Ho_Chi_Minh",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
            )
        )
        await db.flush()
        db.add(
            AIQuotaORM(
                id=uuid7(),
                user_id=user_id,
                free_credits_remaining=10,
                paid_credits_remaining=0,
                used_calls=0,
                reserved_calls=0,
                tokens_consumed=0,
                cycle_start=now,
                cycle_end=now + timedelta(days=30),
            )
        )
        db.add(
            LearnerProfileORM(
                id=uuid7(),
                user_id=user_id,
                opt_session_minutes=45,
                estimation_bias_beta=1.0,
                is_cold_start=False,
            )
        )
        await db.commit()

    app.dependency_overrides[get_current_learner_id] = lambda: user_id
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            today = date.today()
            created = await client.post(
                "/api/v1/roadmaps",
                json={
                    "title": "Lộ trình hộp đen",
                    "start_date": today.isoformat(),
                    "target_date": (today + timedelta(days=30)).isoformat(),
                },
            )
            assert created.status_code == 201, created.text
            roadmap_id, milestone_id = UUID(created.json()["id"]), uuid7()
            async with async_session_factory() as db:
                await db.execute(
                    update(RoadmapORM).where(RoadmapORM.id == roadmap_id).values(status="ACTIVE")
                )
                db.add(
                    MilestoneORM(
                        id=milestone_id,
                        roadmap_id=roadmap_id,
                        sequence_order=1,
                        title="Chặng 1",
                        status="APPROVED",
                    )
                )
                await db.commit()
            yield Learner(client, str(roadmap_id), str(milestone_id))
    finally:
        app.dependency_overrides.pop(get_current_learner_id, None)
        async with async_session_factory() as db:
            await db.execute(delete(UserORM).where(UserORM.id == user_id))
            await db.commit()


# --- UC-03: thời gian rảnh -------------------------------------------------------------


def _mode_a(quotas: dict[str, float]) -> dict[str, object]:
    return {
        "mode": "MODE_A",
        "weekly_schedule": {
            d: {"enabled": d in quotas, "quota_hours": quotas.get(d, 0.0)} for d in DAYS
        },
    }


def _mode_b(slots: dict[str, list[tuple[str, str, int]]]) -> dict[str, object]:
    return {
        "mode": "MODE_B",
        "weekly_schedule": {
            d: {
                "enabled": d in slots,
                "quota_hours": 0.0,
                "time_slots": [
                    {"start": s, "end": e, "end_day_offset": o} for s, e, o in slots.get(d, [])
                ],
            }
            for d in DAYS
        },
    }


BASE_SLOT = {"sunday": [("08:00", "10:00", 0)]}


@pytest.mark.parametrize(
    ("body", "accepted"),
    [
        pytest.param(_mode_a({"monday": 0.49, "tuesday": 2}), False, id="BB-AVL-01"),
        pytest.param(_mode_a({"monday": 0.5, "tuesday": 2}), True, id="BB-AVL-02"),
        pytest.param(_mode_a({"monday": 14, "tuesday": 2}), True, id="BB-AVL-03"),
        pytest.param(_mode_a({"monday": 14.01, "tuesday": 2}), False, id="BB-AVL-04"),
        pytest.param(_mode_a({"monday": 0.99}), False, id="BB-AVL-05"),
        pytest.param(_mode_a({"monday": 1.0}), True, id="BB-AVL-06"),
        pytest.param(
            _mode_b(BASE_SLOT | {"monday": [("19:00", "19:29", 0)]}), False, id="BB-AVL-07"
        ),
        pytest.param(
            _mode_b(BASE_SLOT | {"monday": [("19:00", "19:30", 0)]}), True, id="BB-AVL-08"
        ),
        pytest.param(
            _mode_b({"monday": [("19:00", "20:00", 0), ("20:00", "21:00", 0)]}),
            True,
            id="BB-AVL-09",
        ),
        pytest.param(
            _mode_b({"monday": [("19:00", "20:00", 0), ("19:59", "21:00", 0)]}),
            False,
            id="BB-AVL-10",
        ),
        pytest.param(_mode_b({"monday": [("22:30", "00:30", 1)]}), True, id="BB-AVL-11"),
        pytest.param(_mode_b({"monday": [("22:30", "00:30", 0)]}), False, id="BB-AVL-12"),
    ],
)
async def test_availability(learner: Learner, body: dict[str, object], accepted: bool) -> None:
    res = await learner.client.put("/api/v1/availabilities/me", json=body)
    assert res.status_code == (200 if accepted else 422), res.text


# --- UC-11: nhiệm vụ -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("minutes", "accepted"),
    [
        pytest.param(14, False, id="BB-TASK-01"),
        pytest.param(15, True, id="BB-TASK-02"),
        pytest.param(240, True, id="BB-TASK-03"),
        pytest.param(241, False, id="BB-TASK-04"),
    ],
)
async def test_manual_task_duration(learner: Learner, minutes: int, accepted: bool) -> None:
    res = await learner.create_task(minutes)
    assert res.status_code == (201 if accepted else 422), res.text


@pytest.mark.parametrize(
    ("setup", "event", "status_code", "target"),
    [
        pytest.param([], "complete", 200, "COMPLETED", id="BB-TASK-05"),
        pytest.param(["complete"], "reopen", 200, "TODO", id="BB-TASK-06"),
        pytest.param([], "cancel", 200, "CANCELLED", id="BB-TASK-07"),
        pytest.param([], "reopen", 409, None, id="BB-TASK-08"),
        pytest.param(["complete"], "cancel", 409, None, id="BB-TASK-09"),
        pytest.param(["cancel"], "complete", 409, None, id="BB-TASK-10"),
    ],
)
async def test_task_transitions(
    learner: Learner, setup: list[str], event: str, status_code: int, target: str | None
) -> None:
    task_id = (await learner.create_task()).json()["id"]
    await learner.create_task()  # giữ lộ trình ACTIVE khi nhiệm vụ đang xét hoàn thành

    async def fire(name: str) -> Response:
        if name == "cancel":
            return await learner.client.delete(f"/api/v1/tasks/{task_id}")
        return await learner.client.post(f"/api/v1/tasks/{task_id}/{name}", json={})

    for name in setup:
        assert (await fire(name)).status_code == 200
    res = await fire(event)
    assert res.status_code == status_code, res.text
    if target is not None:
        assert res.json()["status"] == target


# --- UC-14, UC-15: phiên học -----------------------------------------------------------


@pytest.mark.parametrize(
    ("mode", "planned", "elapsed", "task_done", "takeaway", "expected"),
    [
        pytest.param("STANDARD", 60, 5, True, True, "PARTIAL_COMPLETED", id="BB-SES-01"),
        pytest.param("STANDARD", 60, 30, False, True, "PARTIAL_COMPLETED", id="BB-SES-02"),
        pytest.param("STANDARD", 60, 29, False, True, "CANCELLED", id="BB-SES-03"),
        pytest.param("MVS", 15, 10, False, True, "PARTIAL_COMPLETED", id="BB-SES-04"),
        pytest.param("MVS", 15, 9, False, True, "CANCELLED", id="BB-SES-05"),
        pytest.param("MVS", 15, 10, False, False, None, id="BB-SES-06"),
    ],
)
async def test_early_stop_decision_table(
    learner: Learner,
    mode: str,
    planned: int,
    elapsed: int,
    task_done: bool,
    takeaway: bool,
    expected: str | None,
) -> None:
    session_id, task_id = await learner.start_session(mode, planned, elapsed)
    body: dict[str, object] = {"early_stop": True, "actual_minutes": elapsed}
    if task_done:
        body["completed_task_ids"] = [task_id]
    if takeaway:
        body |= {"takeaway": VALID_TAKEAWAY, "self_confidence": 3}
    res = await learner.finalize(session_id, **body)
    if expected is None:  # không có ghi chú thì chưa kết thúc được phiên
        assert res.status_code == 422, res.text
        active = await learner.client.get("/api/v1/sessions/active")
        assert active.json()["id"] == session_id
        return
    assert res.status_code == 200, res.text
    assert res.json()["status"] == expected
    assert res.json()["actual_minutes"] == elapsed


@pytest.mark.parametrize(
    ("takeaway", "confidence", "accepted"),
    [
        pytest.param("Tôi đã hiểu cách lập lịch học", 3, False, id="BB-SES-07"),  # 29 ký tự
        pytest.param("Tôi đã hiểu cách lập lịch học.", 3, True, id="BB-SES-08"),  # 30 ký tự
        pytest.param("nguyên nghiêng khuynh chuyên thuyền", 3, False, id="BB-SES-09"),  # 5 từ
        pytest.param("nguyên nghiêng khuynh chuyên thuyền trưởng", 3, True, id="BB-SES-10"),
        pytest.param("1234567890 1234567890 1234567890 12345", 3, False, id="BB-SES-11"),
        pytest.param(VALID_TAKEAWAY, 0, False, id="BB-SES-12"),
        pytest.param(VALID_TAKEAWAY, 1, True, id="BB-SES-13"),
        pytest.param(VALID_TAKEAWAY, 5, True, id="BB-SES-14"),
        pytest.param(VALID_TAKEAWAY, 6, False, id="BB-SES-15"),
    ],
)
async def test_takeaway_gate(
    learner: Learner, takeaway: str, confidence: int, accepted: bool
) -> None:
    session_id, task_id = await learner.start_session("STANDARD", 30, 30)
    res = await learner.finalize(
        session_id,
        completed_task_ids=[task_id],
        takeaway=takeaway,
        self_confidence=confidence,
        actual_minutes=30,
    )
    if accepted:
        assert res.status_code == 200, res.text
        assert res.json()["status"] == "COMPLETED"
    else:
        assert res.status_code == 422, res.text
        active = await learner.client.get("/api/v1/sessions/active")
        assert active.json()["id"] == session_id  # phiên còn mở để người học sửa


async def test_session_closed_state_is_immutable(learner: Learner) -> None:
    """BB-SES-16..18: một phiên mở tại một thời điểm; phiên đã đóng không đổi được."""
    session_id, task_id = await learner.start_session("STANDARD", 30, 30)
    other_task = (await learner.create_task()).json()["id"]
    second = await learner.client.post("/api/v1/sessions/start", json={"task_ids": [other_task]})
    assert second.status_code == 409, second.text  # BB-SES-16

    done: dict[str, object] = {
        "completed_task_ids": [task_id],
        "takeaway": VALID_TAKEAWAY,
        "self_confidence": 4,
        "actual_minutes": 30,
    }
    assert (await learner.finalize(session_id, **done)).json()["status"] == "COMPLETED"
    beat = await learner.client.post(f"/api/v1/sessions/{session_id}/heartbeat", json={})
    assert beat.status_code == 409, beat.text  # BB-SES-17
    assert (await learner.finalize(session_id, **done)).status_code == 409  # BB-SES-18


async def test_round_one_blank_name(learner: Learner) -> None:
    res = await learner.client.patch("/api/v1/account/profile", json={"full_name": "   "})
    assert res.status_code == 422


async def test_round_one_archive_is_immutable(learner: Learner) -> None:
    url = f"/api/v1/roadmaps/{learner.roadmap_id}"
    archived = await learner.client.post(url + "/archive")
    assert archived.status_code == 200
    res = await learner.client.patch(url, json={"title": "Đổi tên sau lưu trữ"})
    assert res.status_code in (409, 422)
    assert (await learner.client.get(url)).json()["title"] == archived.json()["title"]


async def test_round_one_replay_while_roadmap_active(learner: Learner) -> None:
    task = (await learner.create_task()).json()
    assert (await learner.create_task(40)).status_code == 201
    url = f"/api/v1/tasks/{task['id']}/complete"
    first = await learner.client.post(url)
    assert first.status_code == 200
    assert (await learner.client.post(url)).status_code in (409, 422)
    tasks = (await learner.client.get("/api/v1/tasks")).json()
    assert (
        next(t for t in tasks if t["id"] == task["id"])["completed_at"]
        == first.json()["completed_at"]
    )
