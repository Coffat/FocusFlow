"""Trace the selected pure-domain vectors without coverage instrumentation.

Use backend/.venv/bin/python. The output records actual target lines and input/oracle
for every vector; no provider, database or network is called.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from types import FrameType

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))


def main() -> None:
    from tests.helpers.basis_path_cases import cases, execute

    catalog = json.loads((ROOT / "docs/testing/catalog/test-catalog.json").read_text())
    graphs = {row["symbol"]: row for row in catalog["whitebox_cfg"]}
    evidence = []
    for case in cases():
        graph = graphs[case.symbol]
        source, _ = graph["source"].rsplit(":", 1)
        filename = str(ROOT / source)
        target_name = case.symbol.split(".")[-1]
        observed: list[int] = []

        def trace(
            frame: FrameType,
            event: str,
            _arg: object,
            *,
            target_file: str = filename,
            function_name: str = target_name,
            lines: list[int] = observed,
        ) -> object:
            if (
                event == "line"
                and frame.f_code.co_filename == target_file
                and frame.f_code.co_name == function_name
            ):
                lines.append(frame.f_lineno)
            return trace

        actual = None
        exception = None
        previous = sys.gettrace()
        expected_error = case.error if case.error is not None else AssertionError
        try:
            sys.settrace(trace)
            actual = execute(case)
        except expected_error as exc:
            exception = type(exc)
        finally:
            sys.settrace(previous)
        passed = exception is case.error and (
            case.error is not None or actual == case.expected
        )
        line_to_node = {
            int(label.split(":", 1)[0][1:]): node
            for node, label in graph["nodes"].items()
            if label.startswith("L")
        }
        sequence = ["N0"]
        for line in observed:
            node = line_to_node.get(line)
            if node is not None and node != sequence[-1]:
                sequence.append(node)
        sequence.append("N1")
        matches = [
            f"P{i}"
            for i, path in enumerate(graph["structural_paths"], 1)
            if path == sequence
        ]
        evidence.append(
            {
                "id": case.id,
                "symbol": case.symbol,
                "inputs": case.inputs,
                "preconditions": "Fresh aggregate; planned=60; NOW=2026-12-13T12:00Z; default Mode A Monday quota120, slot19:30–21:30; values override only fields in inputs.",
                "expected": case.error.__name__ if case.error else case.expected,
                "actual": exception.__name__ if exception else actual,
                "status": "PASS" if passed else "FAIL",
                "line_trace": observed,
                "path": matches[0] if len(matches) == 1 else "UNMAPPED",
                "node_sequence": sequence,
                "test": f"backend/tests/unit/test_basis_path_witnesses.py::test_whitebox_basis_vector[{case.id}]",
                "source_sha256": hashlib.sha256(
                    (ROOT / source).read_bytes()
                ).hexdigest(),
                "helper_sha256": hashlib.sha256(
                    (ROOT / "backend/tests/helpers/basis_path_cases.py").read_bytes()
                ).hexdigest(),
                "graph_sha256": hashlib.sha256(
                    json.dumps(
                        {"nodes": graph["nodes"], "edges": graph["edges"]},
                        sort_keys=True,
                    ).encode()
                ).hexdigest(),
            }
        )
    output = ROOT / "artifacts/quality/test-audit/basis-path-evidence.json"
    output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
    failures = [
        row for row in evidence if row["status"] != "PASS" or row["path"] == "UNMAPPED"
    ]
    missing_paths = {
        symbol: sorted(
            {f"P{i}" for i in range(1, len(graph["structural_paths"]) + 1)}
            - {
                row["path"]
                for row in evidence
                if row["symbol"] == symbol and row["status"] == "PASS"
            }
        )
        for symbol, graph in graphs.items()
    }
    missing_paths = {symbol: paths for symbol, paths in missing_paths.items() if paths}
    print(f"{len(evidence)} input vectors; {len(failures)} failed or unmapped")
    for row in failures:
        print(
            row["id"],
            row["symbol"],
            row["expected"],
            row["actual"],
            row["node_sequence"],
        )
    if missing_paths:
        print("CFG paths without passing witnesses:", missing_paths)
    if failures or missing_paths:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
