"""Build a traceable QA catalogue from reviewed cases, source and JUnit evidence.

Run from the repository root. This script never executes tests or changes product code.
Only direct assertions/pytest.raises are extracted: inventory rows are not new tests.
"""

from __future__ import annotations

import ast
import csv
import hashlib
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "docs/testing/catalog"
EVIDENCE = ROOT / "artifacts/quality/test-audit"


def save_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def aggregate_e2e() -> None:
    """Derived latest-per-node report; preserve the original full run and retest XMLs."""
    selected: dict[tuple[str, str], ET.Element] = {}
    for name in ("e2e-latest.xml", "e2e-signals-final.xml"):
        path = EVIDENCE / name
        if not path.exists():
            continue
        for case in ET.parse(path).iter("testcase"):
            props = case.find("properties")
            if props is None:
                props = ET.SubElement(case, "properties")
            ET.SubElement(
                props,
                "property",
                name="source_junit",
                value=f"artifacts/quality/test-audit/{name}",
            )
            selected[(case.get("classname", ""), case.get("name", ""))] = case
    if selected:
        suite = ET.Element(
            "testsuite",
            name="Derived latest per node; not a single execution",
            tests=str(len(selected)),
            failures=str(
                sum(case.find("failure") is not None for case in selected.values())
            ),
            errors=str(
                sum(case.find("error") is not None for case in selected.values())
            ),
            skipped=str(
                sum(case.find("skipped") is not None for case in selected.values())
            ),
        )
        suite.extend(selected.values())
        ET.ElementTree(suite).write(
            EVIDENCE / "e2e-effective.xml", encoding="unicode", xml_declaration=True
        )


def requirements() -> list[dict[str, object]]:
    path = ROOT / "docs/srs/srs-v1.3.md"
    lines = path.read_text().splitlines()
    result = []
    pattern = re.compile(
        r"(?:#### |\*\*)(FR-[A-Z]+-\d{3}|NFR-[A-Z]+-\d{3}|BUSR-\d{2}):\s*(.+)"
    )
    for index, line in enumerate(lines):
        match = pattern.search(line)
        if match:
            result.append(
                {
                    "id": match[1],
                    "title": match[2].removesuffix("**"),
                    "source": f"docs/srs/srs-v1.3.md:{index + 1}",
                }
            )
    # OS/EVAL are table rows; retain the source text rather than inventing a title.
    for index, line in enumerate(lines):
        match = re.match(r"\|\s*\*\*(OS-\d{2}|EVAL-\d{2})\*\*\s*\|\s*(.*?)\s*\|", line)
        if match and not any(row["id"] == match[1] for row in result):
            result.append(
                {
                    "id": match[1],
                    "title": match[2],
                    "source": f"docs/srs/srs-v1.3.md:{index + 1}",
                }
            )
    return result


def use_cases() -> list[dict[str, str]]:
    """The 47 domain-prefixed UCs are the current use-case inventory."""
    path = ROOT / "docs/uml/use-case-specifications.md"
    lines = path.read_text().splitlines()
    result: list[dict[str, str]] = []
    pattern = re.compile(
        r"^\| \*\*(UC-(?:ACC|PLAN|EXEC|ADAPT|ADM)-\d{2})\*\* \| ([^|]+) \|"
    )
    for index, line in enumerate(lines):
        match = pattern.match(line)
        if match:
            result.append(
                {
                    "id": match[1],
                    "title": match[2].strip(),
                    "source": f"docs/uml/use-case-specifications.md:{index + 1}",
                }
            )
    ids = [row["id"] for row in result]
    if len(ids) != 47 or len(set(ids)) != 47:
        raise ValueError("Expected exactly 47 distinct domain-prefixed UCs")
    return result


def read_cases() -> list[dict[str, object]]:
    cases = []
    for filename in ("blackbox-cases.psv", "nonfunctional-cases.psv"):
        lines = (CATALOG / filename).read_text().splitlines()
        for line_no, line in enumerate(lines, 1):
            if not line or line.startswith("#"):
                continue
            fields = next(csv.reader([line], delimiter="|"))
            if len(fields) != 8:
                raise ValueError(
                    f"{filename}:{line_no}: expected eight fields, got {len(fields)}"
                )
            requirement, uc, title, technique, data, steps, expected, legacy_uc = fields
            # Hash stable identity, independent of ordering and prose/expected edits.
            suffix = (
                hashlib.sha256(f"{requirement}:{title}".encode())
                .hexdigest()[:8]
                .upper()
            )
            cases.append(
                {
                    "id": f"BB-{requirement}-{suffix}",
                    "requirement": requirement,
                    "uc": uc,
                    "legacy_uc": legacy_uc,
                    "title": title,
                    "technique": technique,
                    "priority": "P0"
                    if technique in ("Security", "Concurrency")
                    else "P1",
                    "preconditions_data": data,
                    "steps": steps,
                    "expected": expected,
                    "status": "NOT RUN",
                    "actual": "",
                    "date_tested": "",
                    "step_results": [],
                    "evidence": "",
                    "source": f"docs/testing/catalog/{filename}:{line_no}",
                }
            )
    assert len({row["id"] for row in cases}) == len(cases), "Duplicate case identity"
    return cases


def junit_results() -> tuple[
    list[dict[str, object]], dict[tuple[str, str], list[dict[str, str]]]
]:
    runs = []
    by_test: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for relative in (
        "artifacts/quality/backend.xml",
        "artifacts/quality/backend-perf.xml",
        "artifacts/quality/test-audit/integration-verified.xml",
        "artifacts/quality/test-audit/e2e-effective.xml",
    ):
        path = ROOT / relative
        if not path.exists():
            continue
        tree = ET.parse(path)
        counts: Counter[str] = Counter()
        for case in tree.iter("testcase"):
            status = (
                "FAIL"
                if case.find("failure") is not None
                else "ERROR"
                if case.find("error") is not None
                else "SKIPPED"
                if case.find("skipped") is not None
                else "PASS"
            )
            counts[status] += 1
            name = case.get("name", "")
            classname = case.get("classname", "")
            # Preserve class qualification and parameter identity; never join by a bare name.
            by_test[(classname, name.split("[", 1)[0])].append(
                {"name": name, "status": status, "evidence": relative}
            )
        runs.append({"artifact": relative, **dict(counts)})
    return runs, by_test


def test_inventory(
    results: dict[tuple[str, str], list[dict[str, str]]],
) -> list[dict[str, object]]:
    rows = []
    for path in sorted((ROOT / "backend/tests").rglob("test_*.py")):
        relative = path.relative_to(ROOT).as_posix()
        module = relative.removeprefix("backend/").removesuffix(".py").replace("/", ".")
        tree = ast.parse(path.read_text())

        def visit(
            nodes: list[ast.stmt],
            parent: str = "",
            *,
            module_name: str = module,
            source_path: str = relative,
        ) -> None:
            for node in nodes:
                if isinstance(node, ast.ClassDef):
                    visit(
                        node.body,
                        f"{parent}.{node.name}".strip("."),
                        module_name=module_name,
                        source_path=source_path,
                    )
                elif isinstance(
                    node, (ast.FunctionDef, ast.AsyncFunctionDef)
                ) and node.name.startswith("test_"):
                    classname = module_name + (f".{parent}" if parent else "")
                    evidence = results.get((classname, node.name), [])
                    assertions = [
                        ast.unparse(n.test)
                        for n in ast.walk(node)
                        if isinstance(n, ast.Assert)
                    ]
                    assertions += [
                        ast.unparse(n)
                        for n in ast.walk(node)
                        if isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Attribute)
                        and n.func.attr == "raises"
                    ]
                    signature = (
                        hashlib.sha256(f"{parent}.{node.name}".encode())
                        .hexdigest()[:8]
                        .upper()
                    )
                    statuses = Counter(item["status"] for item in evidence)
                    rows.append(
                        {
                            "id": f"AUTO-{signature}",
                            "nodeid": f"{source_path}::"
                            + (f"{parent}::" if parent else "")
                            + node.name,
                            "source": f"{source_path}:{node.lineno}",
                            "layer": source_path.split("/")[2],
                            "description": ast.get_docstring(node) or node.name,
                            "oracle": "\n".join(assertions),
                            "parameterization": "\n".join(
                                ast.unparse(d) for d in node.decorator_list
                            ),
                            "results": dict(statuses),
                            "executions": evidence,
                            "classification": "API/integration"
                            if "/integration/" in source_path
                            else "AI eval"
                            if "/ai_evals/" in source_path
                            else "whitebox/unit",
                        }
                    )

        visit(tree.body)
    # Keep frontend cases as evidence-index entries. Do not pretend regex is a TS AST or
    # infer individual frontend PASS from a file-level console summary.
    for root, layer in (
        (ROOT / "frontend/src", "frontend-unit"),
        (ROOT / "frontend/e2e", "e2e"),
    ):
        for path in sorted(root.rglob("*.spec.ts")):
            relative = path.relative_to(ROOT).as_posix()
            for index, line in enumerate(path.read_text().splitlines(), 1):
                match = re.search(r"\b(?:it|test)\(\s*(['\"])(.*?)\1", line)
                if match:
                    rows.append(
                        {
                            "id": "AUTO-"
                            + hashlib.sha256(f"{relative}:{match[2]}".encode())
                            .hexdigest()[:8]
                            .upper(),
                            "nodeid": f"{relative}::{match[2]}",
                            "source": f"{relative}:{index}",
                            "layer": layer,
                            "description": match[2],
                            "oracle": "Xem expect/assertion tại file nguồn; không tự suy từ tên test.",
                            "parameterization": "TS inventory chỉ nhận literal it/test; it.each/multiline cần đọc file và test discovery.",
                            "results": {},
                            "executions": [],
                            "classification": "UI component hoặc E2E; xem source",
                        }
                    )
    return rows


class CFG:
    """Statement-level CFG for straight-line/if/with/return/raise functions only.

    Calls are opaque; boolean short-circuit is grouped into its containing predicate.
    Loops/try/match are rejected rather than silently given incorrect graphs.
    """

    def __init__(self) -> None:
        self.nodes = {"N0": "ENTRY", "N1": "EXIT"}
        self.edges: list[tuple[str, str, str]] = []

    def add(self, label: str) -> str:
        key = f"N{len(self.nodes)}"
        self.nodes[key] = label
        return key

    def block(self, statements: list[ast.stmt], successor: str) -> str:
        current = successor
        for stmt in reversed(statements):
            if (
                isinstance(stmt, ast.Expr)
                and isinstance(stmt.value, ast.Constant)
                and isinstance(stmt.value.value, str)
            ):
                continue
            if isinstance(stmt, ast.If):
                node = self.add(f"L{stmt.lineno}: if {ast.unparse(stmt.test)}")
                self.edges.extend(
                    [
                        (node, self.block(stmt.body, current), "T"),
                        (node, self.block(stmt.orelse, current), "F"),
                    ]
                )
                current = node
            elif isinstance(stmt, (ast.With, ast.AsyncWith)):
                # No selected target currently uses with; do not model __exit__ exceptions.
                raise TypeError("with requires an exception-aware graph")
            elif isinstance(
                stmt,
                (
                    ast.For,
                    ast.AsyncFor,
                    ast.While,
                    ast.Try,
                    ast.TryStar,
                    ast.Match,
                    ast.Break,
                    ast.Continue,
                ),
            ):
                raise TypeError(f"Unsupported CFG statement {type(stmt).__name__}")
            else:
                node = self.add(f"L{stmt.lineno}: {ast.unparse(stmt)}")
                self.edges.append(
                    (
                        node,
                        "N1" if isinstance(stmt, (ast.Return, ast.Raise)) else current,
                        "",
                    )
                )
                current = node
        return current

    def paths(self, start: str = "N0") -> list[list[str]]:
        if start == "N1":
            return [[start]]
        return [
            [start, *rest]
            for a, b, _ in self.edges
            if a == start
            for rest in self.paths(b)
        ]


CFG_TARGETS = {
    "execution/domain/models/study_session.py": [
        "StudySession.evaluate_early_stop_status",
        "StudySession._resolve_actual_minutes",
        "DailyCheckin.__post_init__",
    ],
    "execution/domain/models/task.py": [
        "Task.is_overdue",
        "Task.is_stalled",
        "Task._validate_duration",
        "Task._validate_time_bounds",
        "Task.mark_in_progress",
        "Task.complete",
        "Task.reopen",
        "Task.return_to_backlog",
        "Task.cancel",
    ],
    "planning/domain/models/schedule.py": [
        "ScheduleProposal.mark_applied",
        "ScheduleProposal.mark_discarded",
    ],
    "account/domain/services/payment_policy.py": [
        "compute_extended_premium_expiry",
        "validate_settlement_transition",
        "validate_payment_amount",
    ],
    "account/domain/services/hybrid_availability_rule_engine.py": [
        "HybridAvailabilityRuleEngine.validate_daily_ceiling",
        "HybridAvailabilityRuleEngine.calculate_remaining_capacity",
    ],
}


def whitebox_graphs() -> tuple[list[dict[str, object]], str]:
    rows = []
    evidence_path = EVIDENCE / "basis-path-evidence.json"
    witnesses = json.loads(evidence_path.read_text()) if evidence_path.exists() else []
    markdown = [
        "# Whitebox: CFG, basis paths và định nghĩa–sử dụng biến",
        "",
        "Nguồn: snapshot code hiện tại. CFG ở mức statement: mỗi if là một predicate; AND/OR/ternary/comprehension nằm trong node, chưa mở thành condition graph. Call và exception từ callee không mở rộng. E−N+2 áp dụng đồ thị liên thông một entry/exit này, không thay số đo branch coverage của coverage.py.",
        "",
        "Các đường dưới đây là đường cấu trúc của CFG, không mặc nhiên khả thi. Khi chưa có dữ liệu kích hoạt và execution trace tương ứng, ghi NOT VERIFIED; không tuyên bố basis-path coverage 100%. Các engine lớn, vòng lặp và async exception được kiểm qua automated inventory/golden/property tests; chưa có CFG thủ công đầy đủ cho chúng.",
        "",
    ]
    for relative, targets in CFG_TARGETS.items():
        path = ROOT / "backend/src" / relative
        tree = ast.parse(path.read_text())
        for parent in tree.body:
            candidates = (
                [
                    (parent.name + "." + n.name, n)
                    for n in parent.body
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                ]
                if isinstance(parent, ast.ClassDef)
                else [(getattr(parent, "name", ""), parent)]
            )
            for name, node in candidates:
                if name not in targets:
                    continue
                assert isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                graph = CFG()
                graph.edges.append(("N0", graph.block(node.body, "N1"), ""))
                vg = len(graph.edges) - len(graph.nodes) + 2
                definitions = sorted(
                    {
                        (ast.unparse(n), n.lineno)
                        for n in ast.walk(node)
                        if isinstance(n, (ast.Name, ast.Attribute))
                        and isinstance(n.ctx, ast.Store)
                    }
                )
                uses = sorted(
                    {
                        (ast.unparse(n), n.lineno)
                        for n in ast.walk(node)
                        if isinstance(n, (ast.Name, ast.Attribute))
                        and isinstance(n.ctx, ast.Load)
                    }
                )
                row = {
                    "id": "CFG-" + name.replace(".", "-"),
                    "symbol": name,
                    "source": f"backend/src/{relative}:{node.lineno}",
                    "nodes": graph.nodes,
                    "edges": graph.edges,
                    "N": len(graph.nodes),
                    "E": len(graph.edges),
                    "V_G": vg,
                    "structural_paths": graph.paths(),
                    "definitions": definitions,
                    "entry_definitions": [
                        arg.arg
                        for arg in [
                            *node.args.posonlyargs,
                            *node.args.args,
                            *node.args.kwonlyargs,
                        ]
                    ],
                    "uses": uses,
                    "status": "NOT VERIFIED: path feasibility/execution mapping cần xác nhận riêng",
                }
                row["witnesses"] = [
                    item
                    for item in witnesses
                    if item["symbol"] == name
                    and item.get("source_sha256")
                    == hashlib.sha256(path.read_bytes()).hexdigest()
                    and item.get("helper_sha256")
                    == hashlib.sha256(
                        (
                            ROOT / "backend/tests/helpers/basis_path_cases.py"
                        ).read_bytes()
                    ).hexdigest()
                    and item.get("graph_sha256")
                    == hashlib.sha256(
                        json.dumps(
                            {"nodes": graph.nodes, "edges": graph.edges}, sort_keys=True
                        ).encode()
                    ).hexdigest()
                ]
                verified_paths = {
                    item["path"]
                    for item in row["witnesses"]
                    if item["status"] == "PASS"
                }
                row["verified_paths"] = sorted(verified_paths)
                if verified_paths == {
                    f"P{i}" for i in range(1, len(row["structural_paths"]) + 1)
                }:
                    row["status"] = (
                        "VERIFIED: mọi path của CFG statement-level có input vector và trace"
                    )
                rows.append(row)
                markdown += [
                    f"## {name}",
                    "",
                    f"Nguồn `{row['source']}`. N={row['N']}; E={row['E']}; V(G)=E−N+2={vg}.",
                    "",
                    "```mermaid",
                    "flowchart TD",
                ]
                for key, label in graph.nodes.items():
                    clean = (
                        label.replace('"', "'")
                        .replace("\n", " ")
                        .replace("<", "&lt;")
                        .replace(">", "&gt;")
                    )
                    markdown.append(f'  {key}["{clean}"]')
                for a, b, label in graph.edges:
                    markdown.append(
                        f"  {a} -->" + (f"|{label}|" if label else "") + f" {b}"
                    )
                markdown += [
                    "```",
                    "",
                    "| Path | Node sequence | Kiểm chứng |",
                    "|---|---|---|",
                ]
                for index, sequence in enumerate(graph.paths(), 1):
                    vectors = [
                        item for item in row["witnesses"] if item["path"] == f"P{index}"
                    ]
                    markdown.append(
                        f"| P{index} | {' → '.join(sequence)} | "
                        + (
                            ", ".join(f"{v['id']} ({v['status']})" for v in vectors)
                            or "NOT VERIFIED"
                        )
                        + " |"
                    )
                markdown += [
                    "",
                    "| Vector | Dữ liệu đầu vào | Expected | Actual | Automated test |",
                    "|---|---|---|---|---|",
                ]
                for item in row["witnesses"]:
                    markdown.append(
                        f"| {item['id']} | `{item['inputs']}` | `{item['expected']}` | `{item['actual']}` | `{item['test']}` |"
                    )
                markdown += [
                    "",
                    "Định nghĩa tại entry: " + repr(row["entry_definitions"]),
                    "",
                    "Định nghĩa local/attribute (biến, dòng): " + repr(definitions),
                    "",
                    "Sử dụng (biến/thuộc tính, dòng): " + repr(uses),
                    "",
                    "Danh sách D/U trên là inventory cú pháp, chưa phải chứng minh reaching-definition hoặc all-DU-path coverage.",
                    "",
                ]
    return rows, "\n".join(markdown)


RULE_MAP = {
    "BUSR-01": ["FR-AUTH-001", "FR-GOAL-001"],
    "BUSR-02": ["FR-PLAN-003", "FR-ADAPT-002"],
    "BUSR-03": ["FR-AVAIL-001", "FR-PLAN-005"],
    "BUSR-04": ["FR-AVAIL-002"],
    "BUSR-05": ["FR-AVAIL-003"],
    "BUSR-06": ["FR-ADAPT-001"],
    "BUSR-07": ["FR-PAUSE-002"],
    "BUSR-08": ["FR-CALENDAR-002", "FR-CALENDAR-003"],
    "BUSR-09": ["FR-SESSION-003"],
    "BUSR-10": ["FR-QUOTA-001", "NFR-SEC-003"],
    "BUSR-11": ["FR-ADM-001", "FR-ADM-002"],
    "BUSR-12": ["FR-REPORT-002"],
    "OS-01": ["FR-SESSION-003"],
    "OS-02": ["FR-QUOTA-002"],
    "OS-03": ["FR-PLAN-003"],
    "OS-04": ["FR-AVAIL-003", "FR-QUOTA-002"],
    "OS-05": ["FR-CALENDAR-003"],
    "OS-06": ["FR-AVAIL-001"],
    "OS-07": ["FR-SESSION-003"],
    "OS-08": ["FR-AI-001"],
    "EVAL-06": ["NFR-AI-003"],
}


def main() -> None:
    aggregate_e2e()
    reqs, cases, ucs = requirements(), read_cases(), use_cases()
    valid_uc_ids = {row["id"] for row in ucs}
    invalid_uc_ids = sorted({str(row["uc"]) for row in cases} - valid_uc_ids)
    if invalid_uc_ids:
        raise ValueError(f"Unknown canonical UC IDs: {invalid_uc_ids}")
    for uc in ucs:
        uc["cases"] = [str(row["id"]) for row in cases if row["uc"] == uc["id"]]
        uc["design_status"] = "DESIGNED" if uc["cases"] else "GAP"
    runs, results = junit_results()
    inventory = test_inventory(results)
    graphs, markdown = whitebox_graphs()
    exec_path = CATALOG / "execution-results.json"
    if exec_path.exists():
        raw_exec = json.loads(exec_path.read_text())
        exec_map = (
            raw_exec.get("cases", raw_exec) if isinstance(raw_exec, dict) else {}
        )
        for case in cases:
            entry = exec_map.get(str(case["id"]))
            if isinstance(entry, dict):
                for key in ("status", "actual", "date_tested", "step_results", "evidence"):
                    if key in entry:
                        case[key] = entry[key]
        for graph in graphs:
            for witness in graph.get("witnesses", []):
                entry = exec_map.get(str(witness.get("id", "")))
                if isinstance(entry, dict):
                    for key in ("status", "actual", "date_tested", "step_results", "evidence"):
                        if key in entry:
                            witness[key] = entry[key]
    for requirement in reqs:
        accepted = [requirement["id"], *RULE_MAP.get(str(requirement["id"]), [])]
        matches = [row["id"] for row in cases if row["requirement"] in accepted]
        requirement["cases"] = matches
        requirement["design_status"] = "DESIGNED" if matches else "GAP"
        requirement["execution_status"] = (
            "NOT RUN: thiết kế testcase không đồng nghĩa đã thực thi"
        )
    source_hash = hashlib.sha256(
        (ROOT / "docs/srs/srs-v1.3.md").read_bytes()
    ).hexdigest()
    uc_source_hash = hashlib.sha256(
        (ROOT / "docs/uml/use-case-specifications.md").read_bytes()
    ).hexdigest()
    payload = {
        "date": "2026-12-13",
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "srs_sha256": source_hash,
        "use_case_spec_sha256": uc_source_hash,
        "dirty_checkout": True,
        "requirements": reqs,
        "use_cases": ucs,
        "blackbox": cases,
        "automated_inventory": inventory,
        "whitebox_cfg": graphs,
        "executions": runs,
    }
    save_json(CATALOG / "test-catalog.json", payload)
    (CATALOG.parent / "whitebox-analysis.md").write_text(markdown)
    summary = {
        "requirements": len(reqs),
        "use_cases": len(ucs),
        "unmapped_use_cases": [row["id"] for row in ucs if not row["cases"]],
        "FR": sum(str(r["id"]).startswith("FR-") for r in reqs),
        "blackbox": len(cases),
        "automated_inventory": len(inventory),
        "CFG": len(graphs),
        "unmapped": [r["id"] for r in reqs if not r["cases"]],
        "runs": runs,
    }
    save_json(EVIDENCE / "catalog-validation.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
