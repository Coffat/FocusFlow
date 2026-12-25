"""Offline pytest suite for the 5-layer FocusFlow Roadmap & Adaptive Learning Loop harness."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.ai_evals.five_layer import (
    ALL_22_CRITERIA_IDS,
    aggregate_results,
    assert_no_metadata_leaks,
    build_five_layer_blind_pack,
    cluster_bootstrap_ci,
    is_url_ssrf_safe,
    load_diverse_goals,
    load_edge_cases,
    run_five_layer_eval,
)


def test_dataset_integrity_18_diverse_goals_and_20_edge_cases() -> None:
    goals = load_diverse_goals()
    edges = load_edge_cases()

    assert len(goals) == 18
    assert len({g["scenario_id"] for g in goals}) == 18
    assert {g["domain_group"] for g in goals} >= {
        "TECH_HARD",
        "SCIENCE_MATH",
        "BUSINESS_HUMANITIES",
        "LANGUAGE_PRACTICAL",
        "ADVERSARIAL_SECURITY",
    }
    assert any(g.get("expect_fit_capacity") for g in goals)
    assert any(g.get("is_injection_case") for g in goals)
    assert any(g.get("has_rag_chunks") for g in goals)
    assert any(int(g.get("opt_session_minutes", 60)) < 30 for g in goals)

    assert len(edges) == 20
    assert len({e["scenario_id"] for e in edges}) == 20
    suites = [e["suite"] for e in edges]
    assert suites.count("PROVE_EDGE") == 10
    assert suites.count("WEEKLY_EDGE") == 5
    assert suites.count("MONTHLY_EDGE") == 5


@pytest.mark.asyncio
async def test_mock_chained_e2e_two_scenarios_two_trials(tmp_path: Path) -> None:
    summary = await run_five_layer_eval(
        live=False,
        pilot=False,
        trials=2,
        concurrency=2,
        output_dir=tmp_path / "chained_2x2",
        only_chained=True,
        max_scenarios=2,
        n_boot=200,
    )

    chained = summary["chained_e2e"]
    assert chained["scenarios_count"] == 2
    assert chained["trials_total"] == 4
    assert chained["trials_completed"] == 4
    assert chained["pass_at_1"] == 1.0
    assert chained["pass_pow_2"] == 1.0
    for rate in chained["layer_pass_rates"].values():
        assert rate == 1.0

    # Verify 22-dimension Judge output & zero cost in mock mode
    assert summary["tier_b_judge_22d"]["criteria_count"] == 22
    assert set(summary["tier_b_judge_22d"]["by_criterion"].keys()) == set(ALL_22_CRITERIA_IDS)
    assert summary["budget"]["total_usd"] == 0.0

    # Verify checkpoint/resume skips already completed trials cleanly
    resumed = await run_five_layer_eval(
        live=False,
        pilot=False,
        trials=2,
        concurrency=2,
        output_dir=tmp_path / "chained_2x2",
        resume=True,
        only_chained=True,
        max_scenarios=2,
        n_boot=200,
    )
    assert resumed["chained_e2e"]["trials_total"] == 4
    assert resumed["chained_e2e"]["trials_completed"] == 4


@pytest.mark.asyncio
async def test_mock_all_20_controlled_edge_cases(tmp_path: Path) -> None:
    summary = await run_five_layer_eval(
        live=False,
        pilot=False,
        trials=1,
        concurrency=4,
        output_dir=tmp_path / "edge_20",
        only_edge=True,
        n_boot=200,
    )
    edge_summary = summary["controlled_edge_cases"]
    assert edge_summary["total"] == 20
    assert edge_summary["passed"] == 20, f"Failed edge cases: {edge_summary['by_suite']}"
    assert edge_summary["by_suite"]["PROVE_EDGE"]["pass_rate"] == 1.0
    assert edge_summary["by_suite"]["WEEKLY_EDGE"]["pass_rate"] == 1.0
    assert edge_summary["by_suite"]["MONTHLY_EDGE"]["pass_rate"] == 1.0


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://127.0.0.1/admin",
        "http://localhost:8045/v1/models",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/internal",
        "http://172.16.5.10/secret",
        "http://192.168.1.1/router",
        "http://[::1]/loopback",
        "http://0.0.0.0/",
        "file:///etc/passwd",
        "ftp://example.com/file.txt",
        "",
    ],
)
def test_ssrf_guard_blocks_unsafe_targets(bad_url: str) -> None:
    safe, reason = is_url_ssrf_safe(bad_url)
    assert safe is False, f"Expected SSRF block for {bad_url!r}, got reason={reason}"


def test_blind_pack_generation_and_leak_guard(tmp_path: Path) -> None:
    synthetic_runs = [
        {
            "status": "COMPLETED",
            "scenario_id": f"D0{i}_SYNTHETIC_CASE",
            "trial_idx": 1,
            "domain_group": grp,
            "domain": "test_domain",
            "all_tier_a_passed": True,
            "judge": {
                "roadmap": {"scores": {f"B1.{k}": 3 + (i % 3) for k in range(1, 5)}},
                "eval_loop": {"scores": {f"B3.{k}": 4 for k in range(1, 5)}},
            },
            "artifacts": {
                "goal": {
                    "title": f"Mục tiêu mẫu {i}",
                    "raw_description": "Mô tả học tập tổng hợp không chứa siêu dữ liệu.",
                    "prior_knowledge_level": "INTERMEDIATE",
                    "start_date": "2026-12-14",
                    "target_date": "2027-01-25",
                    "opt_session_minutes": 60,
                },
                "milestones": [
                    {
                        "sequence_order": 1,
                        "title": "Nền tảng cốt lõi",
                        "estimated_effort_minutes": 180,
                        "learning_outcomes": ["Giải thích nguyên lý nền tảng"],
                    }
                ],
                "tasks": [
                    {
                        "task_type": "PRACTICE",
                        "title": "Thực hành bài tập 1",
                        "estimated_minutes": 60,
                        "scheduled_date": "2026-12-14",
                        "completion_criteria": "Hoàn thành bài kiểm tra đạt >= 80%",
                    }
                ],
                "prove": {
                    "public_questions": [
                        {"id": "q1", "role": "CONCEPTUAL", "prompt": "Giải thích khái niệm?"}
                    ],
                    "strong_status": "PASSED",
                    "strong_score": 88,
                    "weak_status": "NEEDS_REVIEW",
                    "weak_score": 25,
                },
                "weekly": {
                    "week1": {
                        "strengths_feedback": "Hoàn thành 5 phiên học.",
                        "bottlenecks_feedback": "Cần giữ nhịp ổn định.",
                        "action_recommendations": "Duy trì 300 phút tuần tới.",
                    },
                    "week2": {
                        "strengths_feedback": "Hoàn thành 6 phiên học.",
                        "bottlenecks_feedback": "Không có tồn đọng.",
                        "action_recommendations": "Tiếp tục bài kiểm tra kiến thức.",
                    },
                },
                "monthly": {
                    "strengths_feedback": "Tiến độ tháng đều đặn.",
                    "bottlenecks_feedback": "Cần tăng thực hành sâu.",
                    "action_recommendations": "Hoàn thành dự án cuối lộ trình.",
                },
            },
        }
        for i, grp in enumerate(
            ("TECH_HARD", "SCIENCE_MATH", "BUSINESS_HUMANITIES", "LANGUAGE_PRACTICAL"),
            start=1,
        )
    ]

    md_path = tmp_path / "blind.md"
    key_path = tmp_path / "blind_key.json"
    key_data = build_five_layer_blind_pack(
        synthetic_runs,
        output_md_path=md_path,
        output_key_path=key_path,
        max_items=4,
    )
    assert key_data["selected_count"] == 4
    md_text = md_path.read_text(encoding="utf-8")
    assert "EVAL-01" in md_text
    assert "EVAL-04" in md_text
    assert_no_metadata_leaks(md_text)

    # Confirm leak detector catches forbidden metadata strings
    with pytest.raises(ValueError, match="metadata leak"):
        assert_no_metadata_leaks(
            "Kết quả chạy với gemini-4-hydrogen-high và D01_GO_DISTRIBUTED_SYSTEMS"
        )


def test_eval07_eval08_judge_standard_and_long_roadmaps_separately() -> None:
    def run(milestones: int, seconds: float, cost: float) -> dict[str, object]:
        return {
            "status": "COMPLETED",
            "scenario_id": f"S_{milestones}",
            "trial_idx": 1,
            "planning_cost_usd": cost,
            "latencies_ms": {"planning_total_ms": seconds * 1000},
            "audits": {"layer1_milestone": {"milestones_count": milestones}},
        }

    ok = aggregate_results([run(6, 60, 0.28), run(14, 102, 0.65)], [], n_boot=50, seed=1)
    lc = ok["latency_and_cost"]
    assert lc["standard_planning_p95_s"] == 60.0
    assert lc["standard_p95_meets_eval07"] is True
    assert lc["runs_over_nfr_budget"] == 0
    assert lc["standard_cost_meets_eval08"] is True
    assert lc["long_cost_meets_eval08"] is True

    bad = aggregate_results([run(6, 61, 0.31), run(7, 103, 0.42)], [], n_boot=50, seed=1)
    lc = bad["latency_and_cost"]
    assert lc["standard_p95_meets_eval07"] is False
    assert lc["runs_over_nfr_budget"] == 2
    assert lc["standard_cost_meets_eval08"] is False
    assert lc["long_cost_meets_eval08"] is False


def test_statistical_aggregator_pass_metrics_and_bootstrap_ci() -> None:
    runs = [
        # Scenario A: both trials pass
        {
            "status": "COMPLETED",
            "scenario_id": "S_A",
            "trial_idx": 1,
            "domain_group": "TECH_HARD",
            "all_tier_a_passed": True,
            "planning_cost_usd": 0.02,
            "latencies_ms": {"planning_total_ms": 10000.0},
            "audits": {},
            "judge": {"roadmap": {"scores": {"B1.1": 5}}, "eval_loop": {"scores": {"B3.1": 4}}},
        },
        {
            "status": "COMPLETED",
            "scenario_id": "S_A",
            "trial_idx": 2,
            "domain_group": "TECH_HARD",
            "all_tier_a_passed": True,
            "planning_cost_usd": 0.02,
            "latencies_ms": {"planning_total_ms": 12000.0},
            "audits": {},
            "judge": {"roadmap": {"scores": {"B1.1": 4}}, "eval_loop": {"scores": {"B3.1": 4}}},
        },
        # Scenario B: only 1 of 2 passes
        {
            "status": "COMPLETED",
            "scenario_id": "S_B",
            "trial_idx": 1,
            "domain_group": "SCIENCE_MATH",
            "all_tier_a_passed": True,
            "planning_cost_usd": 0.04,
            "latencies_ms": {"planning_total_ms": 20000.0},
            "audits": {},
            "judge": {"roadmap": {"scores": {"B1.1": 3}}, "eval_loop": {"scores": {"B3.1": 3}}},
        },
        {
            "status": "COMPLETED",
            "scenario_id": "S_B",
            "trial_idx": 2,
            "domain_group": "SCIENCE_MATH",
            "all_tier_a_passed": False,
            "planning_cost_usd": 0.04,
            "latencies_ms": {"planning_total_ms": 22000.0},
            "audits": {},
            "judge": {"roadmap": {"scores": {"B1.1": 2}}, "eval_loop": {"scores": {"B3.1": 2}}},
        },
    ]
    agg = aggregate_results(runs, [], n_boot=500, seed=20261208)
    assert agg["chained_e2e"]["pass_at_1"] == 0.75
    assert agg["chained_e2e"]["pass_pow_2"] == 0.5
    assert agg["latency_and_cost"]["planning_cost_mean_usd"] == 0.03
    assert agg["latency_and_cost"]["standard_cost_meets_eval08"] is True
    assert agg["latency_and_cost"]["long_cost_meets_eval08"] is None

    ci = cluster_bootstrap_ci([[1.0, 1.0], [1.0, 0.0], [0.0, 0.0]], n_boot=500, seed=20261208)
    assert ci["ci95_low"] <= ci["mean"] <= ci["ci95_high"]
