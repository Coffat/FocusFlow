"""FIXTURE only. These rows are not real participants or study evidence."""

import csv
import importlib.util
import io
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "staging_kpis", Path(__file__).parents[1] / "compute_staging_kpis.py"
)
assert spec and spec.loader
kpis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kpis)


def fixture_csv(rows, header=None):
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(header or kpis.REQUIRED_COLUMNS)
    writer.writerows(rows)
    stream.seek(0)
    return stream


class ComputeStagingKpisTest(unittest.TestCase):
    def test_aggregates_median_and_pooled_ratios(self):
        result = kpis.compute_kpis(
            fixture_csv(
                [
                    ["P01", "t", "3.5", "4", "5", "39", "40"],
                    ["P02", "t", "6", "8", "10", "58", "60"],
                    ["P03", "t", "4", "0", "0", "0", "0"],
                ]
            )
        )
        self.assertEqual(result["participants"], 3)
        self.assertEqual(result["kpi1"]["median_minutes"], 4.0)
        self.assertTrue(result["kpi1"]["meets_target"])
        self.assertEqual(result["kpi2"]["percent"], 80.0)
        self.assertTrue(result["kpi2"]["meets_target"])
        self.assertEqual(result["kpi3"]["percent"], 97.0)
        self.assertTrue(result["kpi3"]["meets_target"])

    def test_scheduling_coverage_below_target_fails(self):
        result = kpis.compute_kpis(fixture_csv([["P01", "t", "2", "0", "0", "94", "100"]]))
        self.assertFalse(result["kpi3"]["meets_target"])

    def test_legacy_adherence_export_keeps_its_70_percent_target(self):
        result = kpis.compute_kpis(
            fixture_csv([["P01", "t", "2", "0", "0", "3", "4"]], header=kpis.LEGACY_COLUMNS)
        )
        self.assertEqual(result["kpi3"]["due"], 4)
        self.assertTrue(result["kpi3"]["meets_target"])

    def test_missing_account_and_missing_apply_are_reported_not_imputed(self):
        result = kpis.compute_kpis(
            fixture_csv(
                [
                    ["P01", "f", "", "0", "0", "0", "0"],
                    ["P02", "t", "", "1", "2", "1", "2"],
                ]
            )
        )
        self.assertEqual(result["accounts_not_found"], ["P01"])
        self.assertEqual(result["kpi1"]["no_apply_in_window"], ["P02"])
        self.assertIsNone(result["kpi1"]["median_minutes"])
        self.assertIsNone(result["kpi1"]["meets_target"])
        self.assertFalse(result["kpi2"]["meets_target"])

    def test_no_denominator_yields_none(self):
        result = kpis.compute_kpis(fixture_csv([["P01", "t", "2", "0", "0", "0", "0"]]))
        self.assertIsNone(result["kpi2"]["percent"])
        self.assertIsNone(result["kpi3"]["meets_target"])

    def test_accepts_multi_digit_participant_ids(self):
        result = kpis.compute_kpis(fixture_csv([["P100", "t", "4.5", "3", "3", "2", "2"]]))
        self.assertEqual(result["participants"], 1)
        self.assertEqual(result["kpi1"]["median_minutes"], 4.5)

    def test_rejects_invalid_input(self):
        bad_cases = [
            [["U01", "t", "1", "0", "0", "0", "0"]],
            [["P01", "t", "1", "0", "0", "0", "0"], ["P01", "t", "1", "0", "0", "0", "0"]],
            [["P01", "t", "1", "3", "2", "0", "0"]],
            [["P01", "t", "1", "0", "0", "-1", "0"]],
            [["P01", "t", "-2", "0", "0", "0", "0"]],
            [],
        ]
        for rows in bad_cases:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                kpis.compute_kpis(fixture_csv(rows))

    def test_rejects_unexpected_columns(self):
        with self.assertRaises(ValueError):
            kpis.compute_kpis(fixture_csv([], header=["participant_id", "email"]))


if __name__ == "__main__":
    unittest.main()
