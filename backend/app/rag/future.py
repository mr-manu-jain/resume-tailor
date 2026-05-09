"""Stubs for future Postgres + pgvector RAG provider."""

from __future__ import annotations

from typing import Any

from ..core.types import TransformationExample, TransformationFilters, TransformationQuery
from .provider import VectorStoreProvider


class PgVectorStoreProvider(VectorStoreProvider):  # pragma: no cover - design-time stub
    """Postgres + pgvector backed RAG.

    Not implemented in the local MVP. Kept so the migration target is obvious.
    """

    def __init__(self, *_: Any, **__: Any) -> None:
        raise NotImplementedError(
            "PgVectorStoreProvider is a design-time stub. "
            "Postgres + pgvector is intentionally NOT implemented in the local MVP."
        )

    async def addExample(self, example: TransformationExample) -> None:
        raise NotImplementedError

    async def retrieveSimilarTransformations(
        self,
        query: TransformationQuery,
        filters: TransformationFilters,
        limit: int = 3,
    ) -> list[TransformationExample]:
        raise NotImplementedError
