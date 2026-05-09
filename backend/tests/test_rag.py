"""Tests for the LocalVectorStoreProvider.

These verify two non-obvious requirements from the spec:
  * RAG never injects unrelated examples.
  * RAG returns ``[]`` when no example clears the similarity threshold.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.config import get_settings
from app.core.types import (
    TransformationExample,
    TransformationFilters,
    TransformationQuery,
)
from app.rag import LocalVectorStoreProvider
from app.utils.ids import now_iso


def _example(
    *,
    id: str,
    target_family: str,
    source_family: str,
    role_name: str,
    keywords: list[str],
    quality: float = 9.0,
    mode: str = "synthetic_ats_test",
    level: str = "full_domain_shift",
) -> TransformationExample:
    return TransformationExample(
        id=id,
        sourceRoleFamily=source_family,
        targetRoleFamily=target_family,
        targetRoleName=role_name,
        companyName=None,
        mode=mode,  # type: ignore[arg-type]
        transformationLevel=level,  # type: ignore[arg-type]
        jdKeywords=keywords,
        latexTemplateType="generic",
        beforeBlocks={},
        afterBlocks={},
        qualityScore=quality,
        notes="",
        embeddingText=role_name + " " + " ".join(keywords),
        createdAt=now_iso(),
    )


@pytest.mark.asyncio
async def test_returns_empty_when_no_examples(isolated_data_dir: Path) -> None:
    store = LocalVectorStoreProvider()
    results = await store.retrieveSimilarTransformations(
        TransformationQuery(
            queries=["any query"],
            targetRoleFamily="supply chain analysis",
            sourceRoleFamily="software engineering",
            mode="synthetic_ats_test",
            transformationLevel="full_domain_shift",
            keywords=["sql", "tableau"],
        ),
        TransformationFilters(),
    )
    assert results == []


@pytest.mark.asyncio
async def test_threshold_filters_unrelated(isolated_data_dir: Path) -> None:
    store = LocalVectorStoreProvider()
    await store.addExample(
        _example(
            id="ex1",
            target_family="culinary arts",
            source_family="hospitality",
            role_name="Pastry Chef",
            keywords=["baking", "menu", "kitchen"],
        )
    )

    results = await store.retrieveSimilarTransformations(
        TransformationQuery(
            queries=["supply chain analytics example"],
            targetRoleFamily="supply chain analysis",
            sourceRoleFamily="software engineering",
            mode="synthetic_ats_test",
            transformationLevel="full_domain_shift",
            keywords=["sql", "procurement", "tableau"],
        ),
        TransformationFilters(),
    )
    assert results == []


@pytest.mark.asyncio
async def test_returns_relevant_examples(isolated_data_dir: Path) -> None:
    store = LocalVectorStoreProvider()
    await store.addExample(
        _example(
            id="good",
            target_family="supply chain analysis",
            source_family="software engineering",
            role_name="Supply Chain Analyst",
            keywords=["sql", "procurement", "tableau", "vendor", "kpi"],
        )
    )
    await store.addExample(
        _example(
            id="unrelated",
            target_family="culinary arts",
            source_family="hospitality",
            role_name="Pastry Chef",
            keywords=["baking", "menu"],
        )
    )

    results = await store.retrieveSimilarTransformations(
        TransformationQuery(
            queries=["supply chain analyst tailoring with sql tableau procurement"],
            targetRoleFamily="supply chain analysis",
            sourceRoleFamily="software engineering",
            mode="synthetic_ats_test",
            transformationLevel="full_domain_shift",
            keywords=["sql", "procurement", "tableau", "vendor"],
        ),
        TransformationFilters(
            mode="synthetic_ats_test",
            transformationLevel="full_domain_shift",
        ),
    )
    assert [r.id for r in results] == ["good"]


@pytest.mark.asyncio
async def test_hard_filters_respected(isolated_data_dir: Path) -> None:
    store = LocalVectorStoreProvider()
    await store.addExample(
        _example(
            id="truthful_only",
            target_family="supply chain analysis",
            source_family="software engineering",
            role_name="Supply Chain Analyst",
            keywords=["sql", "procurement", "tableau"],
            mode="truthful",
            level="adjacent_role",
        )
    )

    # Query asks for synthetic_ats_test mode → truthful example must be skipped.
    results = await store.retrieveSimilarTransformations(
        TransformationQuery(
            queries=["supply chain analyst tailoring sql tableau procurement"],
            targetRoleFamily="supply chain analysis",
            sourceRoleFamily="software engineering",
            mode="synthetic_ats_test",
            transformationLevel="full_domain_shift",
            keywords=["sql", "procurement", "tableau"],
        ),
        TransformationFilters(
            mode="synthetic_ats_test",
            transformationLevel="full_domain_shift",
        ),
    )
    assert results == []
