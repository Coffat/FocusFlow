from collections.abc import Awaitable, Callable

from src.shared_kernel.application.ai_provider_config import StoredAIProviderConfig


class AIConfigResolver:
    """Short-lived process cache; a returned frozen entry is a workflow snapshot."""

    def __init__(
        self,
        *,
        load: Callable[[], Awaitable[StoredAIProviderConfig | None]],
        version: Callable[[], Awaitable[int]],
        clock: Callable[[], float],
        ttl: float = 15,
    ) -> None:
        self.load = load
        self.version = version
        self.clock = clock
        self.ttl = min(15.0, max(0.1, ttl))
        self._entry: StoredAIProviderConfig | None = None
        self._expires = 0.0
        self._version = -1

    async def resolve(self, *, source: str) -> StoredAIProviderConfig | None:
        if source.lower() == "env":
            return None
        current_version = await self.version()
        if self.clock() < self._expires and self._version == current_version:
            return self._entry
        entry = await self.load()
        self._entry = entry
        self._version = current_version
        self._expires = self.clock() + self.ttl
        return entry
