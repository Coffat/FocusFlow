"""Aggregate KPI-1..KPI-3 from staging_kpi_rows.sql output; never generate participant data."""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from statistics import median
from typing import TextIO

REQUIRED_COLUMNS = (
    "participant_id",
    "account_found",
    "kpi1_minutes",
    "kpi2_completed",
    "kpi2_planned",
    "kpi3_scheduled",
    "kpi3_total",
)
TARGETS = {"kpi1_median_minutes": 5.0, "kpi2_percent": 80.0, "kpi3_percent": 95.0}


# Vòng 1 gốc (P01–P10) đo KPI-3 cũ "duy trì kế hoạch" (khối đến hạn được giữ, >= 70%).
# Vẫn đọc được để đối chiếu minh chứng đã nộp.
LEGACY_COLUMNS = REQUIRED_COLUMNS[:5] + ("kpi3_kept", "kpi3_due")
LEGACY_KPI3_TARGET = 70.0


def _truthy(value: str) -> bool:
    return value.strip().lower() in {"t", "true", "1"}


def _percent(numerator: int, denominator: int) -> float | None:
    return round(100 * numerator / denominator, 1) if denominator else None


def compute_kpis(stream: TextIO) -> dict[str, object]:
    reader = csv.DictReader(stream)
    legacy = reader.fieldnames == list(LEGACY_COLUMNS)
    columns = LEGACY_COLUMNS if legacy else REQUIRED_COLUMNS
    if reader.fieldnames != list(columns):
        raise ValueError(f"Expected columns {','.join(REQUIRED_COLUMNS)}")
    seen: set[str] = set()
    not_found: list[str] = []
    no_apply: list[str] = []
    minutes: list[float] = []
    k2_done = k2_planned = k3_scheduled = k3_total = 0
    for line, row in enumerate(reader, start=2):
        pid = row["participant_id"].strip()
        if not re.fullmatch(r"P\d{2,}", pid):
            raise ValueError(f"Line {line}: invalid participant_id")
        if pid in seen:
            raise ValueError(f"Line {line}: duplicate participant_id")
        seen.add(pid)
        if not _truthy(row["account_found"]):
            not_found.append(pid)
            continue
        raw_minutes = row["kpi1_minutes"].strip()
        if raw_minutes:
            value = float(raw_minutes)
            if value < 0:
                raise ValueError(f"Line {line}: negative KPI-1 duration")
            minutes.append(value)
        else:
            no_apply.append(pid)
        counts = [int(row[c]) for c in columns[3:]]
        done, planned, scheduled, total = counts
        if min(counts) < 0 or done > planned or scheduled > total:
            raise ValueError(f"Line {line}: inconsistent counts")
        k2_done += done
        k2_planned += planned
        k3_scheduled += scheduled
        k3_total += total
    if not seen:
        raise ValueError("No participants; an empty export is not a study result")
    kpi1 = round(median(minutes), 2) if minutes else None
    kpi2 = _percent(k2_done, k2_planned)
    kpi3 = _percent(k3_scheduled, k3_total)
    return {
        "participants": len(seen),
        "accounts_not_found": not_found,
        "kpi1": {
            "n": len(minutes),
            "median_minutes": kpi1,
            "no_apply_in_window": no_apply,
            "meets_target": None if kpi1 is None else kpi1 <= TARGETS["kpi1_median_minutes"],
        },
        "kpi2": {
            "completed": k2_done,
            "planned": k2_planned,
            "percent": kpi2,
            "meets_target": None if kpi2 is None else kpi2 >= TARGETS["kpi2_percent"],
        },
        "kpi3": {
            ("kept" if legacy else "scheduled"): k3_scheduled,
            ("due" if legacy else "total"): k3_total,
            "percent": kpi3,
            "meets_target": None
            if kpi3 is None
            else kpi3 >= (LEGACY_KPI3_TARGET if legacy else TARGETS["kpi3_percent"]),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path, help="CSV output of staging_kpi_rows.sql")
    args = parser.parse_args()
    with args.csv_file.open(encoding="utf-8", newline="") as stream:
        print(json.dumps(compute_kpis(stream), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
