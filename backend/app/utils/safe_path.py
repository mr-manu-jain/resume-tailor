"""Sandboxed path helpers.

Prevents path-traversal when joining a user-supplied id to a base directory.
"""

from __future__ import annotations

from pathlib import Path


def safe_join(base: Path, *parts: str) -> Path:
    base_resolved = base.resolve()
    candidate = (base_resolved.joinpath(*parts)).resolve()
    if base_resolved not in candidate.parents and candidate != base_resolved:
        raise ValueError(f"Refused to escape base directory: {candidate}")
    return candidate
