"""FIXTURE only. These observations are not real participants or study evidence."""

import csv
import importlib.util
import io
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "metrics", Path(__file__).parents[1] / "compute_metrics.py"
)
assert spec and spec.loader
metrics = importlib.util.module_from_spec(spec)
spec.loader.exec_module(metrics)


def fixture_csv(rows):
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(metrics.REQUIRED_COLUMNS)
    writer.writerows(rows)
    stream.seek(0)
    return stream


def observation(task="T1", round_id=1, answers=None, **overrides):
    values = dict(
        zip(
            metrics.REQUIRED_COLUMNS,
            [
                "FIXTURE-P01",
                round_id,
                task,
                1,
                60,
                0,
                *(answers if answers is not None else [""] * 10),
                "FIXTURE",
            ],
        )
    )
    values.update(overrides)
    return list(values.values())


class MetricsTests(unittest.TestCase):
    def test_sus_endpoints_and_neutral(self):
        self.assertEqual(metrics.sus_score((5, 1) * 5), 100)
        self.assertEqual(metrics.sus_score((1, 5) * 5), 0)
        self.assertEqual(metrics.sus_score((3,) * 10), 50)

    def test_sus_counted_once_per_person_not_per_task(self):
        rows = [observation(task=f"T{i}", answers=[3] * 10) for i in range(1, 6)]
        result = metrics.compute_metrics(fixture_csv(rows), fixture=True)
        rnd = result["rounds"]["1"]
        self.assertEqual(rnd["attempts"], 5)
        self.assertEqual(rnd["sus_n"], 1)
        self.assertEqual(rnd["sus_mean"], 50)
        self.assertEqual(rnd["missing_tasks"], {})

    def test_round_comparison_uses_percentage_points(self):
        rows = [
            observation(success=0, answers=[3] * 10),
            observation(round_id=2, answers=[5, 1] * 5),
        ]
        result = metrics.compute_metrics(fixture_csv(rows), fixture=True)
        self.assertEqual(result["comparison"]["tsr_delta_percentage_points"], 100)
        self.assertEqual(result["comparison"]["sus_delta"], 50)
        self.assertEqual(
            result["rounds"]["1"]["missing_tasks"]["FIXTURE-P01"],
            ["T2", "T3", "T4", "T5"],
        )

    def test_missing_sus_is_not_zero(self):
        result = metrics.compute_metrics(fixture_csv([observation()]), fixture=True)
        self.assertIsNone(result["rounds"]["1"]["sus_mean"])
        self.assertIsNone(result["comparison"])

    def test_rejects_duplicate_observation(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            metrics.compute_metrics(
                fixture_csv([observation(), observation()]), fixture=True
            )

    def test_rejects_conflicting_questionnaires(self):
        rows = [observation(answers=[3] * 10), observation(task="T2", answers=[4] * 10)]
        with self.assertRaisesRegex(ValueError, "conflicting"):
            metrics.compute_metrics(fixture_csv(rows), fixture=True)

    def test_invalid_fields(self):
        for fields in [
            {"time_sec": "NaN"},
            {"time_sec": "inf"},
            {"time_sec": -1},
            {"errors": -1},
            {"errors": "0.5"},
            {"success": 2},
            {"round": 0},
            {"task_id": "T6"},
            {"sus_q1": 6},
            {"participant_id": "someone@example.com"},
        ]:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                metrics.compute_metrics(
                    fixture_csv([observation(**fields)]), fixture=True
                )

    def test_rejects_partial_and_out_of_range_sus(self):
        for answers in [[3] + [""] * 9, [6] * 10]:
            with self.assertRaises(ValueError):
                metrics.compute_metrics(
                    fixture_csv([observation(answers=answers)]), fixture=True
                )

    def test_fixture_cannot_be_used_as_real_input(self):
        with self.assertRaises(ValueError):
            metrics.compute_metrics(fixture_csv([observation()]))

    def test_empty_template_is_not_evidence(self):
        with self.assertRaisesRegex(ValueError, "No observations"):
            metrics.compute_metrics(fixture_csv([]), fixture=True)

    def test_rejects_invalid_header_and_extra_columns(self):
        with self.assertRaisesRegex(ValueError, "header"):
            metrics.compute_metrics(io.StringIO("name,score\n"))
        with self.assertRaisesRegex(ValueError, "columns"):
            metrics.compute_metrics(
                fixture_csv([observation() + ["extra"]]), fixture=True
            )


if __name__ == "__main__":
    unittest.main()
