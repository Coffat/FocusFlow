"""Contract tests for the local embedding API (fake model, no weight download)."""

import math

import numpy as np
import pytest
from fastapi.testclient import TestClient

import server


class FakeModel:
    def __init__(self) -> None:
        self.calls: list[tuple[str, list[str]]] = []

    def _vec(self, texts: list[str], kind: str) -> np.ndarray:
        self.calls.append((kind, list(texts)))
        rows = []
        for t in texts:
            v = np.zeros(server.DIMENSIONS, dtype=np.float32)
            v[len(t) % server.DIMENSIONS] = 3.0
            v[0 if kind == "query" else 1] += 4.0
            rows.append(v / np.linalg.norm(v))
        return np.stack(rows)

    def encode_query(self, texts, **_):  # type: ignore[no-untyped-def]
        return self._vec(texts, "query")

    def encode_document(self, texts, **_):  # type: ignore[no-untyped-def]
        return self._vec(texts, "document")

    def encode(self, texts, **_):  # type: ignore[no-untyped-def]
        return self._vec(texts, "plain")


@pytest.fixture
def client():  # type: ignore[no-untyped-def]
    fake = FakeModel()
    server._state.clear()
    server._state.update(model=fake, device="cpu")
    with TestClient(server.app) as c:
        yield c, fake
    server._state.clear()


def test_returns_openai_shape_with_normalized_768_vectors(client) -> None:  # type: ignore[no-untyped-def]
    c, _ = client
    r = c.post("/v1/embeddings", json={"input": ["a", "bb"], "task_type": "RETRIEVAL_DOCUMENT"})
    assert r.status_code == 200
    body = r.json()
    assert [d["index"] for d in body["data"]] == [0, 1]
    for d in body["data"]:
        assert len(d["embedding"]) == 768
        assert math.isclose(math.sqrt(sum(x * x for x in d["embedding"])), 1.0, rel_tol=1e-5)


def test_task_type_selects_query_or_document_prompt(client) -> None:  # type: ignore[no-untyped-def]
    c, fake = client
    c.post("/v1/embeddings", json={"input": "q", "task_type": "RETRIEVAL_QUERY"})
    c.post("/v1/embeddings", json={"input": "d", "task_type": "RETRIEVAL_DOCUMENT"})
    c.post("/v1/embeddings", json={"input": "x"})
    assert [kind for kind, _ in fake.calls] == ["query", "document", "plain"]


@pytest.mark.parametrize(
    ("payload", "status"),
    [
        ({"input": []}, 422),
        ({"input": ["ok", "   "]}, 422),
        ({"input": ["x"] * (server.MAX_INPUTS + 1)}, 413),
        ({"input": "x", "task_type": "CLASSIFICATION"}, 422),
    ],
)
def test_rejects_invalid_requests(client, payload, status) -> None:  # type: ignore[no-untyped-def]
    c, _ = client
    assert c.post("/v1/embeddings", json=payload).status_code == status


def test_health_reports_model_and_dimensions(client) -> None:  # type: ignore[no-untyped-def]
    c, _ = client
    body = c.get("/health").json()
    assert body["status"] == "ok" and body["dimensions"] == 768
