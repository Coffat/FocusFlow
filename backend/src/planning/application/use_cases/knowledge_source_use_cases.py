import asyncio
import hashlib
import logging
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from uuid6 import uuid7

from src.planning.application.knowledge import (
    DocumentExtractor,
    InvalidDocumentError,
    SafeUrlFetcher,
    SafeUrlFetchError,
    SemanticChunker,
    UnsafeUrlError,
    sanitize_filename,
    validate_uploaded_document,
)
from src.planning.application.ports.knowledge_file_store_port import KnowledgeFileStorePort
from src.planning.application.ports.knowledge_source_repository_port import (
    KnowledgeSourceRepositoryPort,
)
from src.planning.application.ports.planning_repository_ports import GoalRepositoryPort
from src.planning.domain.models.knowledge_source import (
    KnowledgeChunk,
    KnowledgeIngestionStatus,
    KnowledgeSource,
    KnowledgeSourceType,
)
from src.shared_kernel.application.embedding_port import EmbeddingProviderPort
from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.config import get_settings

logger = logging.getLogger(__name__)

_ALLOWED_UPLOAD_TYPES: frozenset[KnowledgeSourceType] = frozenset(
    {
        KnowledgeSourceType.PDF,
        KnowledgeSourceType.DOCX,
        KnowledgeSourceType.TXT,
    }
)

_UPLOAD_EXTENSION_TO_SOURCE_TYPE: dict[str, KnowledgeSourceType] = {
    "pdf": KnowledgeSourceType.PDF,
    "docx": KnowledgeSourceType.DOCX,
    "txt": KnowledgeSourceType.TXT,
    "md": KnowledgeSourceType.TXT,
    "markdown": KnowledgeSourceType.TXT,
}


class KnowledgeSourceNotFoundError(LookupError):
    code = "KNOWLEDGE_SOURCE_NOT_FOUND"


class InvalidKnowledgeSourceError(ValueError):
    code = "INVALID_KNOWLEDGE_SOURCE"


def _sanitize_ingestion_error(exc: Exception) -> str:
    """Return a safe, user-facing error message without leaking internal infrastructure details."""
    if isinstance(
        exc,
        (
            InvalidDocumentError,
            InvalidKnowledgeSourceError,
            UnsafeUrlError,
            SafeUrlFetchError,
        ),
    ):
        return str(exc)
    if isinstance(exc, TimeoutError):
        return "Quá thời gian xử lý nguồn học liệu, vui lòng thử lại sau"
    if (
        isinstance(exc, ValueError)
        and str(exc) == "Không trích xuất được nội dung văn bản từ học liệu"
    ):
        return str(exc)
    return "Không thể xử lý nguồn học liệu do lỗi hệ thống"


class CreateKnowledgeSourceUseCase:
    def __init__(
        self,
        *,
        goal_repository: GoalRepositoryPort,
        source_repository: KnowledgeSourceRepositoryPort,
        file_store: KnowledgeFileStorePort,
        uow: AsyncUnitOfWork,
        max_file_bytes: int,
        docx_max_entries: int = 500,
        docx_max_uncompressed_bytes: int = 50 * 1024 * 1024,
        docx_max_compression_ratio: float = 100.0,
    ) -> None:
        self._goals = goal_repository
        self._sources = source_repository
        self._files = file_store
        self._uow = uow
        self._max_file_bytes = max_file_bytes
        self._docx_max_entries = docx_max_entries
        self._docx_max_uncompressed_bytes = docx_max_uncompressed_bytes
        self._docx_max_compression_ratio = docx_max_compression_ratio

    async def create_file(
        self,
        *,
        user_id: UUID,
        goal_id: UUID,
        title: str,
        filename: str,
        content: bytes,
        content_type: str | None = None,
    ) -> KnowledgeSource:
        goal = await self._goals.get_by_id_for_user(goal_id, user_id)
        if goal is None:
            raise KnowledgeSourceNotFoundError("Goal not found")
        if not content or len(content) > self._max_file_bytes:
            raise InvalidKnowledgeSourceError("Tệp học liệu phải có dung lượng từ 1 byte đến 20 MB")

        safe_filename = sanitize_filename(filename)
        suffix = Path(safe_filename).suffix.lower().lstrip(".")
        source_type = _UPLOAD_EXTENSION_TO_SOURCE_TYPE.get(suffix)
        if source_type is None or source_type not in _ALLOWED_UPLOAD_TYPES:
            raise InvalidKnowledgeSourceError("Chỉ hỗ trợ tệp PDF, DOCX, TXT hoặc MD")

        try:
            validate_uploaded_document(
                content,
                source_type,
                content_type=content_type,
                max_bytes=self._max_file_bytes,
                docx_max_entries=self._docx_max_entries,
                docx_max_uncompressed_bytes=self._docx_max_uncompressed_bytes,
                docx_max_compression_ratio=self._docx_max_compression_ratio,
            )
        except InvalidDocumentError as exc:
            raise InvalidKnowledgeSourceError(str(exc)) from exc

        now = datetime.now(UTC)
        source_id = uuid7()
        uri = await self._files.save(source_id, suffix, content)
        source = KnowledgeSource(
            id=source_id,
            user_id=user_id,
            goal_id=goal_id,
            source_type=source_type,
            title=title.strip() or safe_filename,
            source_uri=uri,
            content_hash=hashlib.sha256(content).hexdigest(),
            ingestion_status=KnowledgeIngestionStatus.PENDING,
            chunk_count=0,
            provenance_metadata={"original_filename": safe_filename},
            error_detail=None,
            created_at=now,
            updated_at=now,
        )
        try:
            async with self._uow:
                saved = await self._sources.save_source(source)
                await self._uow.commit()
        except BaseException:
            try:
                await asyncio.shield(self._files.delete(uri))
            except Exception:
                logger.warning(
                    "Failed to delete temp file for source %s after intake error", source_id
                )
            raise
        return saved

    async def create_url(
        self, *, user_id: UUID, goal_id: UUID, title: str, url: str
    ) -> KnowledgeSource:
        goal = await self._goals.get_by_id_for_user(goal_id, user_id)
        if goal is None:
            raise KnowledgeSourceNotFoundError("Goal not found")
        normalized_url = url.strip()
        SafeUrlFetcher.validate_url(normalized_url)
        now = datetime.now(UTC)
        source = KnowledgeSource(
            id=uuid7(),
            user_id=user_id,
            goal_id=goal_id,
            source_type=KnowledgeSourceType.URL,
            title=title.strip() or "Nguồn học liệu URL",
            source_uri=normalized_url,
            content_hash=hashlib.sha256(normalized_url.encode()).hexdigest(),
            ingestion_status=KnowledgeIngestionStatus.PENDING,
            chunk_count=0,
            provenance_metadata={},
            error_detail=None,
            created_at=now,
            updated_at=now,
        )
        async with self._uow:
            saved = await self._sources.save_source(source)
            await self._uow.commit()
        return saved


class IngestKnowledgeSourceUseCase:
    def __init__(
        self,
        *,
        source_repository: KnowledgeSourceRepositoryPort,
        file_store: KnowledgeFileStorePort,
        embedding_provider: EmbeddingProviderPort,
        url_fetcher: SafeUrlFetcher,
        extractor: DocumentExtractor,
        chunker: SemanticChunker,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._sources = source_repository
        self._files = file_store
        self._embeddings = embedding_provider
        self._fetcher = url_fetcher
        self._extractor = extractor
        self._chunker = chunker
        self._uow = uow

    async def execute(self, *, source_id: UUID, user_id: UUID) -> KnowledgeSource:
        source = await self._sources.get_source_for_user(source_id, user_id)
        if source is None:
            raise KnowledgeSourceNotFoundError("Knowledge source not found")

        temp_file_uri = (
            source.source_uri
            if source.source_type is not KnowledgeSourceType.URL and source.source_uri
            else None
        )

        try:
            now = datetime.now(UTC)
            async with self._uow:
                await self._sources.save_source(source.mark_processing(now=now))
                await self._uow.commit()

            if source.source_type is KnowledgeSourceType.URL:
                fetched = await self._fetcher.fetch(source.source_uri or "")
                content = fetched.content
                content_hash = hashlib.sha256(content).hexdigest()
                detected = self._detect_url_type(fetched.content_type, fetched.final_url)
                provenance = {"final_url": fetched.final_url, "content_type": fetched.content_type}
            else:
                content = await self._files.read(source.source_uri or "")
                content_hash = source.content_hash
                detected = source.source_type
                provenance = dict(source.provenance_metadata)

            extracted_content_type = (
                str(provenance["content_type"])
                if source.source_type is KnowledgeSourceType.URL and provenance.get("content_type")
                else None
            )
            sections = await self._extractor.extract(
                content,
                detected,
                content_type=extracted_content_type,
            )
            semantic_chunks = self._chunker.chunk(sections)
            if not semantic_chunks:
                raise ValueError("Không trích xuất được nội dung văn bản từ học liệu")
            embeddings = await self._embeddings.embed(
                [item.content for item in semantic_chunks],
                task_type="RETRIEVAL_DOCUMENT",
            )
            embedding_model = (
                getattr(self._embeddings, "model_name", None) or get_settings().embedding_model
            )
            embedding_dimensions = int(
                getattr(self._embeddings, "dimensions", None) or get_settings().embedding_dimensions
            )
            created_at = datetime.now(UTC)
            chunks = [
                KnowledgeChunk(
                    id=uuid7(),
                    source_id=source.id,
                    goal_id=source.goal_id,
                    chunk_index=index,
                    section_title=item.section_title,
                    page_number=item.page_number,
                    content=item.content,
                    token_count=item.token_count,
                    embedding=tuple(embeddings[index]),
                    provenance_json={
                        **provenance,
                        "source_id": str(source.id),
                        "source_title": source.title,
                        "chunk_index": index,
                        "embedding_model": embedding_model,
                        "embedding_dimensions": embedding_dimensions,
                        "embedding_task_type": "RETRIEVAL_DOCUMENT",
                    },
                    created_at=created_at,
                )
                for index, item in enumerate(semantic_chunks)
            ]
            indexed = replace(
                source,
                content_hash=content_hash,
                provenance_metadata=provenance,
            ).mark_indexed(chunk_count=len(chunks), now=created_at)
            async with self._uow:
                await self._sources.replace_chunks(source.id, chunks)
                saved = await self._sources.save_source(indexed)
                await self._uow.commit()
            return saved
        except Exception as exc:
            safe_detail = _sanitize_ingestion_error(exc)
            logger.warning(
                "Knowledge source ingestion failed for source_id=%s source_type=%s code=%s",
                source.id,
                source.source_type.value,
                getattr(exc, "code", type(exc).__name__),
            )
            status_source = (
                source.quarantine(detail=safe_detail, now=datetime.now(UTC))
                if getattr(exc, "code", "") == "KNOWLEDGE_SOURCE_QUARANTINED"
                else source.mark_failed(detail=safe_detail, now=datetime.now(UTC))
            )
            async with self._uow:
                await self._sources.save_source(status_source)
                await self._uow.commit()
            raise
        finally:
            if temp_file_uri is not None:
                try:
                    await asyncio.shield(self._files.delete(temp_file_uri))
                except Exception:
                    logger.warning(
                        "Failed to clean up temporary knowledge file for source_id=%s",
                        source.id,
                    )

    @staticmethod
    def _detect_url_type(content_type: str, url: str) -> KnowledgeSourceType:
        lowered = content_type.lower()
        suffix = Path(url.split("?", maxsplit=1)[0]).suffix.lower()
        if "pdf" in lowered or suffix == ".pdf":
            return KnowledgeSourceType.PDF
        if "wordprocessingml" in lowered or suffix == ".docx":
            return KnowledgeSourceType.DOCX
        return KnowledgeSourceType.TXT
