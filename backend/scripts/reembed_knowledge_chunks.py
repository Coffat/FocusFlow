"""Re-embed stored RAG chunks with the currently configured embedding provider.

Vectors from different embedding models are not comparable, so switching EMBEDDING_PROVIDER /
EMBEDDING_MODEL (e.g. Google ``gemini-embedding-2`` -> local ``google/embeddinggemma-300m``)
requires re-embedding every ``knowledge_chunks`` row whose ``provenance_json.embedding_model``
differs from the active model. Chunk text is already stored, so no source re-fetch is needed.

Dry-run by default. Usage (from backend/):

    PYTHONPATH=. uv run python scripts/reembed_knowledge_chunks.py            # report only
    PYTHONPATH=. uv run python scripts/reembed_knowledge_chunks.py --apply    # rewrite vectors
"""

from __future__ import annotations

import argparse
import asyncio
from typing import Any

from sqlalchemy import func, or_, select

from src.planning.infrastructure.orm.knowledge_orm import KnowledgeChunkORM
from src.shared_kernel.application.embedding_port import EmbeddingProviderPort
from src.shared_kernel.infrastructure.database.session import async_session_factory
from src.shared_kernel.infrastructure.external_ai.embedding_factory import create_embedding_provider


def _model_name(provider: EmbeddingProviderPort) -> str:
    return str(getattr(provider, "model_name", "") or "")


async def reembed(
    *,
    apply: bool,
    batch_size: int = 64,
    provider: EmbeddingProviderPort | None = None,
    session_factory: Any = None,
) -> dict[str, int | str]:
    embedder = provider or create_embedding_provider()
    model = _model_name(embedder)
    if not model:
        raise RuntimeError("Embedding provider has no model_name; refusing to re-embed.")
    dims = int(getattr(embedder, "dimensions", 768) or 768)
    factory = session_factory or async_session_factory
    stale_filter = or_(
        KnowledgeChunkORM.embedding.is_(None),
        KnowledgeChunkORM.provenance_json["embedding_model"].astext.is_distinct_from(model),
    )

    async with factory() as session:
        total = int(await session.scalar(select(func.count(KnowledgeChunkORM.id))) or 0)
        stale = int(
            await session.scalar(select(func.count(KnowledgeChunkORM.id)).where(stale_filter)) or 0
        )
    report: dict[str, int | str] = {"model": model, "total": total, "stale": stale, "updated": 0}
    if not apply or stale == 0:
        return report

    updated = 0
    while True:
        async with factory() as session:
            rows = list(
                (
                    await session.scalars(
                        select(KnowledgeChunkORM)
                        .where(stale_filter)
                        .order_by(KnowledgeChunkORM.id)
                        .limit(batch_size)
                    )
                ).all()
            )
            if not rows:
                break
            vectors = await embedder.embed(
                [row.content for row in rows], task_type="RETRIEVAL_DOCUMENT"
            )
            for row, vector in zip(rows, vectors, strict=True):
                row.embedding = vector
                row.provenance_json = {
                    **dict(row.provenance_json or {}),
                    "embedding_model": model,
                    "embedding_dimensions": dims,
                    "embedding_task_type": "RETRIEVAL_DOCUMENT",
                }
            await session.commit()
            updated += len(rows)
            print(f"re-embedded {updated}/{stale}", flush=True)
    report["updated"] = updated
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--apply", action="store_true", help="rewrite stale vectors (default: dry run)"
    )
    parser.add_argument("--batch-size", type=int, default=64)
    args = parser.parse_args()
    print(asyncio.run(reembed(apply=args.apply, batch_size=args.batch_size)))


if __name__ == "__main__":
    main()
