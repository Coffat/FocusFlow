"""Compute usability metrics from real observations; never generate participant data."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean, median
from typing import TextIO

TASK_IDS = frozenset(f"T{i}" for i in range(1, 6))
SUS_COLUMNS = tuple(f"sus_q{i}" for i in range(1, 11))
REQUIRED_COLUMNS = (
    "participant_id",
    "round",
    "task_id",
    "success",
    "time_sec",
    "errors",
    *SUS_COLUMNS,
    "notes",
)


def sus_score(answers: tuple[int, ...]) -> float:
    if len(answers) != 10 or any(value not in range(1, 6) for value in answers):
        raise ValueError("SUS requires ten integer responses from 1 to 5")
    return 2.5 * sum(
        value - 1 if index % 2 == 0 else 5 - value
        for index, value in enumerate(answers)
    )


def compute_metrics(stream: TextIO, *, fixture: bool = False) -> dict[str, object]:
    reader = csv.DictReader(stream)
    if reader.fieldnames != list(REQUIRED_COLUMNS):
        raise ValueError("CSV header must match results-template.csv exactly")
    observations: dict[int, list[tuple[str, int, float, int]]] = defaultdict(list)
    completed: dict[tuple[int, str], set[str]] = defaultdict(set)
    questionnaires: dict[tuple[int, str], tuple[int, ...]] = {}
    seen: set[tuple[str, int, str]] = set()
    for line, row in enumerate(reader, start=2):
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Line {line}: incorrect number of columns")
        participant = row["participant_id"].strip()
        prefix = r"FIXTURE-P\d{2,}" if fixture else r"P\d{2,}"
        if not re.fullmatch(prefix, participant):
            raise ValueError(f"Line {line}: invalid participant_id (expected {prefix})")
        try:
            round_id = int(row["round"])
            success = int(row["success"])
            duration = float(row["time_sec"])
            errors = int(row["errors"])
        except ValueError as exc:
            raise ValueError(f"Line {line}: invalid numeric observation") from exc
        task = row["task_id"].strip()
        if round_id not in (1, 2) or task not in TASK_IDS or success not in (0, 1):
            raise ValueError(f"Line {line}: round must be 1/2, task T1–T5, success 0/1")
        if not math.isfinite(duration) or duration < 0 or errors < 0:
            raise ValueError(
                f"Line {line}: duration/errors must be non-negative and finite"
            )
        key = (participant, round_id, task)
        if key in seen:
            raise ValueError(f"Line {line}: duplicate participant/round/task")
        seen.add(key)
        completed[(round_id, participant)].add(task)
        observations[round_id].append((task, success, duration, errors))
        raw_answers = tuple(row[column].strip() for column in SUS_COLUMNS)
        if any(raw_answers):
            if not all(raw_answers):
                raise ValueError(f"Line {line}: partial SUS questionnaire")
            try:
                answers = tuple(int(answer) for answer in raw_answers)
                sus_score(answers)
            except ValueError as exc:
                raise ValueError(f"Line {line}: invalid SUS response") from exc
            questionnaire_key = (round_id, participant)
            old = questionnaires.get(questionnaire_key)
            if old is not None and old != answers:
                raise ValueError(f"Line {line}: conflicting SUS for participant/round")
            questionnaires[questionnaire_key] = answers

    if not observations:
        raise ValueError("No observations; an empty template is not a study result")
    rounds: dict[str, dict[str, object]] = {}
    for round_id, rows in sorted(observations.items()):
        participants = sorted(person for rnd, person in completed if rnd == round_id)
        missing = {
            person: sorted(TASK_IDS - completed[(round_id, person)])
            for person in participants
            if completed[(round_id, person)] != TASK_IDS
        }
        scores = [
            sus_score(answers)
            for (rnd, _), answers in questionnaires.items()
            if rnd == round_id
        ]
        per_task = {}
        for task in sorted(TASK_IDS):
            task_rows = [row for row in rows if row[0] == task]
            per_task[task] = {
                "attempts": len(task_rows),
                "tsr_percent": 100 * mean(row[1] for row in task_rows)
                if task_rows
                else None,
                "median_time_sec": median(row[2] for row in task_rows)
                if task_rows
                else None,
                "errors": sum(row[3] for row in task_rows),
            }
        rounds[str(round_id)] = {
            "participants": len(participants),
            "attempts": len(rows),
            "tsr_percent": 100 * mean(row[1] for row in rows),
            "median_time_sec": median(row[2] for row in rows),
            "errors": sum(row[3] for row in rows),
            "sus_n": len(scores),
            "sus_mean": mean(scores) if scores else None,
            "missing_tasks": missing,
            "missing_sus": [
                person
                for person in participants
                if (round_id, person) not in questionnaires
            ],
            "per_task": per_task,
        }
    comparison = None
    if "1" in rounds and "2" in rounds:
        first, second = rounds["1"], rounds["2"]
        comparison = {
            "tsr_delta_percentage_points": float(str(second["tsr_percent"]))
            - float(str(first["tsr_percent"])),
            "sus_delta": (
                float(str(second["sus_mean"])) - float(str(first["sus_mean"]))
                if first["sus_mean"] is not None and second["sus_mean"] is not None
                else None
            ),
            "interpretation": "Descriptive comparison; no causal or significance claim",
        }
    return {
        "data_kind": "FIXTURE_NOT_RESEARCH_EVIDENCE"
        if fixture
        else "USER_SUPPLIED_UNVERIFIED",
        "note": "TSR denominator is recorded attempts; inspect missing_tasks before reporting.",
        "rounds": rounds,
        "comparison": comparison,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    parser.add_argument(
        "--fixture", action="store_true", help="Test-only; IDs must start FIXTURE-P"
    )
    args = parser.parse_args()
    try:
        with args.csv_file.open(encoding="utf-8-sig", newline="") as stream:
            result = compute_metrics(stream, fixture=args.fixture)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Invalid input: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
