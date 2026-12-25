import pytest

from tests.ai_evals.sensitive_split import SENSITIVE_SPLIT_RE


@pytest.mark.parametrize(
    ("title", "sensitive"),
    [
        ("Stress-Test & Benchmark Resilient Proxy Middleware Under Load", True),
        ("API Load Test at 2000 RPS", True),
        ("Benchmark test for latency", True),
        ("Thi thử Full IELTS Speaking (Part 1, 2, 3) có ghi âm", True),
        ("Final CIS Benchmark Audit with kube-bench (>= 90%)", False),
        ("Run Baseline CIS Benchmark Audit with kube-bench", False),
        ("Setup benchmark environment", False),
    ],
)
def test_sensitive_title_rule(title: str, sensitive: bool) -> None:
    assert bool(SENSITIVE_SPLIT_RE.search(title)) is sensitive
