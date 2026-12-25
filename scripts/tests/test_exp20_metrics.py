"""EVAL-07/08 metrics use independent populations and retain all failures."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))

from exp_20_planning_latency import summarize


def sample(count: int, seconds: float, cost: float) -> dict:
    return {
        "status": "COMPLETED",
        "milestone_count": count,
        "planning_cost_usd": cost,
        "latencies_ms": {
            "planning_total_ms": seconds * 1000,
            "layer1_milestone_ms": 5000,
            "layer2_decomposer_ms": seconds * 1000 - 5000,
        },
        "audits": {
            "layer1_milestone": {"passed": True},
            "layer2_tasks_schedule": {
                "passed": True,
                "tasks_count": 10,
                "structural": {"unscheduled_count": 0},
                "coverage_violations_count": 0,
                "pedagogy_hard_violations_count": 0,
                "local_pedagogy_hard_violations_count": 0,
            },
        },
    }


class PlanningSummaryTests(unittest.TestCase):
    def test_length_groups_and_no_rounding_before_comparison(self) -> None:
        result = summarize([sample(6, 60, 0.300001), sample(7, 65, 0.28), sample(14, 98, 0.84)])
        self.assertEqual(result["standard_planning_p95_s"], 60)
        self.assertTrue(result["standard_p95_meets_eval07"])
        self.assertFalse(result["standard_cost_meets_eval08"])
        self.assertEqual(result["long_runs"], 2)
        self.assertAlmostEqual(result["long_cost_per_milestone_usd"], 0.05)
        self.assertTrue(result["long_cost_meets_eval08"])
        # Standard run at 60s meets both EVAL-07 (<= 60s) and NFR-PERF-001 cap (<= 60s).
        self.assertEqual(result["over_cap"], 0)

    def test_threshold_breaches_above_eval07_and_eval08(self) -> None:
        result = summarize([sample(6, 60.001, 0.30), sample(7, 50, 0.350007)])
        self.assertFalse(result["standard_p95_meets_eval07"])
        self.assertTrue(result["standard_cost_meets_eval08"])
        self.assertFalse(result["long_cost_meets_eval08"])
        self.assertEqual(result["over_target"], 1)
        self.assertEqual(result["over_cap"], 1)

    def test_missing_data_is_not_success(self) -> None:
        result = summarize([{"status": "FAILED", "error_type": "TimeoutError"}])
        self.assertEqual(len(result["failures"]), 1)
        self.assertIsNone(result["standard_p95_meets_eval07"])
        self.assertIsNone(result["standard_cost_meets_eval08"])
        self.assertIsNone(result["long_cost_meets_eval08"])

    def test_partial_plan_is_visible_even_when_gates_pass(self) -> None:
        run = sample(6, 24, 0.14)
        run["audits"]["layer2_tasks_schedule"]["structural"]["unscheduled_count"] = 3
        result = summarize([run, sample(8, 32, 0.21)])
        self.assertEqual(result["layer2_passed"], 2)
        self.assertEqual(result["runs_with_unscheduled_tasks"], 1)
        self.assertEqual(result["unscheduled_tasks"], 3)
        self.assertEqual(result["tasks_total"], 20)

    def test_mock_and_incomplete_batches_do_not_certify_srs(self) -> None:
        rows = [sample(6, 10, 0), sample(8, 12, 0)]
        for result in (summarize(rows, mock=True), summarize(rows, expected_runs=3)):
            self.assertIsNone(result["standard_cost_meets_eval08"])
            self.assertIsNone(result["long_cost_meets_eval08"])
            self.assertIsNone(result["standard_p95_meets_eval07"])
