"""Generic LLM client wrapping LangChain with a deterministic mock fallback."""

from .client import call_json_model

__all__ = ["call_json_model"]
