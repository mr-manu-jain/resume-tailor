"""Vector-store-shaped abstract interface.

Production target: Postgres + pgvector with embeddings. For MVP, the
implementation uses lexical similarity over local JSON. The interface is
intentionally identical to the future provider.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..core.types import TransformationExample, TransformationFilters, TransformationQuery


class VectorStoreProvider(ABC):
    @abstractmethod
    async def addExample(self, example: TransformationExample) -> None: ...

    @abstractmethod
    async def retrieveSimilarTransformations(
        self,
        query: TransformationQuery,
        filters: TransformationFilters,
        limit: int = 3,
    ) -> list[TransformationExample]: ...
