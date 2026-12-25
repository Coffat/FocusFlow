"""The EXP-19 judge must see what the learner sees, not gaps created by the evaluator."""

from __future__ import annotations

import json
from typing import Any

import pytest

from tests.ai_evals.five_layer import judge_and_sim
from tests.ai_evals.five_layer.auditors import audit_resource_urls_live

_LEARNER_DOC = "#knowledge-source-01a2a950-6773-7c8c-a1b3-fb22200ea5fc"
_PAGE = "https://example.org/lesson"


async def test_learner_documents_are_not_counted_as_blocked_links() -> None:
    cache = {_PAGE: {"url": _PAGE, "category": "OK_2XX"}}
    audit = await audit_resource_urls_live([_LEARNER_DOC, _PAGE], cache=cache)

    assert audit["total_urls"] == 1
    assert audit["live_rate"] == 1.0
    assert audit["learner_document_refs"] == 1
    assert audit["category_counts"] == {"OK_2XX": 1}


async def test_other_unsafe_references_are_still_blocked() -> None:
    urls = ["#knowledge-source-", "#anything", "http://127.0.0.1/admin", f"{_LEARNER_DOC}/../x"]
    audit = await audit_resource_urls_live(urls, cache={})

    assert audit["category_counts"] == {"SSRF_BLOCKED": len(urls)}
    assert audit["learner_document_refs"] == 0


async def test_judge_receives_unverified_concepts_and_document_titles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: dict[str, Any] = {}

    class _StopError(Exception):
        pass

    async def _capture(**kwargs: Any) -> Any:
        sent.update(json.loads(kwargs["user_prompt"].split("\n\n", 1)[1]))
        raise _StopError

    monkeypatch.setattr(judge_and_sim, "_call_cobhub_json", _capture)
    with pytest.raises(_StopError):
        await judge_and_sim.EvidenceAnchoredJudge(live=True).judge_roadmap(
            scenario={"goal": {"title": "AppSec"}},
            milestones=[
                {"title": "M1", "required_concepts": [], "unverified_concepts": ["idor", "xss"]}
            ],
            tasks=[
                {
                    "title": "T1",
                    "learning_resources": [
                        {"title": "ASVS checklist", "url": _LEARNER_DOC},
                        {"title": "Lesson", "url": _PAGE},
                    ],
                }
            ],
            layer1_audit={},
            layer2_audit={},
        )

    # Reported apart: an unverified concept must never pass for a verified one.
    assert sent["milestones"][0]["concepts"] == []
    assert sent["milestones"][0]["unverified_concepts"] == ["idor", "xss"]
    assert sent["sample_tasks"][0]["resources"] == ["learner_document: ASVS checklist", _PAGE]
