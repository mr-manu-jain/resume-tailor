"""Local RAG: vector-store-shaped interface, lexical similarity backend."""

from .local import LocalVectorStoreProvider
from .provider import VectorStoreProvider

__all__ = ["LocalVectorStoreProvider", "VectorStoreProvider"]
