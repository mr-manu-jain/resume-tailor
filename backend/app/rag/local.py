"""Lexical similarity RAG over local JSON.

Important behavioural rules from the user prompt (§10):

  * Examples are *optional*. If none look similar, return [].
  * Never inject unrelated examples.
  * The current resume + JD are always the source of truth.
  * Threshold gate: returned examples must clear a minimum similarity score.
  * Score components:
      - keyword overlap (Jaccard)
      - target role family match
      - source role family similarity (token overlap on family string)
      - transformation level match
      - mode match
      - example quality score
      - LaTeX template type match

The data file lives at ``settings.rag_path``. A separate optional seed file
``rag_examples.seed.json`` is checked-in and used to bootstrap the live file
on first run; users may freely edit the live file afterwards.
"""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path

from ..config import Settings, get_settings
from ..core.types import TransformationExample, TransformationFilters, TransformationQuery
from .provider import VectorStoreProvider

_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9+/#.\-]*")


def _tokenize(text: str) -> set[str]:
    return {t.lower() for t in _TOKEN_RE.findall(text or "") if len(t) > 1}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


# Minimum similarity score for an example to be returned. Tuned conservatively
# so RAG never injects unrelated examples into prompts.
SIMILARITY_THRESHOLD = 0.18


class LocalVectorStoreProvider(VectorStoreProvider):
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._lock = asyncio.Lock()
        self._settings.ensure_dirs()
        self._bootstrap_from_seed_if_empty()

    # ------------------------------------------------------------------
    # File helpers
    # ------------------------------------------------------------------

    def _read_all(self) -> list[dict]:
        path = self._settings.rag_path
        if not path.exists():
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except json.JSONDecodeError:
            return []

    def _write_all(self, items: list[dict]) -> None:
        self._settings.rag_path.write_text(
            json.dumps(items, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def _bootstrap_from_seed_if_empty(self) -> None:
        live = self._settings.rag_path
        if live.exists():
            return
        seed: Path = self._settings.data_dir / "rag_examples.seed.json"
        if seed.exists():
            try:
                live.write_text(seed.read_text(encoding="utf-8"), encoding="utf-8")
                return
            except OSError:
                pass
        live.write_text("[]", encoding="utf-8")

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    async def addExample(self, example: TransformationExample) -> None:
        async with self._lock:
            items = self._read_all()
            items = [it for it in items if it.get("id") != example.id]
            items.append(example.model_dump(mode="json"))
            self._write_all(items)

    async def retrieveSimilarTransformations(
        self,
        query: TransformationQuery,
        filters: TransformationFilters,
        limit: int = 3,
    ) -> list[TransformationExample]:
        async with self._lock:
            items = self._read_all()

        query_tokens = _tokenize(
            " ".join(query.queries) + " " + " ".join(query.keywords)
            + " " + query.targetRoleFamily + " " + query.sourceRoleFamily
        )
        results: list[tuple[float, TransformationExample]] = []

        for raw in items:
            try:
                ex = TransformationExample.model_validate(raw)
            except ValueError:
                continue

            # Hard filters first — these never bend.
            if filters.mode is not None and ex.mode != filters.mode:
                continue
            if (
                filters.transformationLevel is not None
                and ex.transformationLevel != filters.transformationLevel
            ):
                continue
            if filters.minQualityScore and ex.qualityScore < filters.minQualityScore:
                continue
            if (
                filters.latexTemplateType
                and ex.latexTemplateType
                and filters.latexTemplateType != ex.latexTemplateType
                and filters.latexTemplateType != "generic"
            ):
                continue

            ex_tokens = _tokenize(
                ex.embeddingText
                + " "
                + " ".join(ex.jdKeywords)
                + " "
                + ex.targetRoleFamily
                + " "
                + ex.sourceRoleFamily
                + " "
                + ex.targetRoleName
            )

            keyword_overlap = _jaccard(query_tokens, ex_tokens)

            target_family_match = (
                1.0 if query.targetRoleFamily.lower() == ex.targetRoleFamily.lower() else 0.0
            )
            source_family_sim = _jaccard(
                _tokenize(query.sourceRoleFamily),
                _tokenize(ex.sourceRoleFamily),
            )
            mode_match = 1.0 if query.mode == ex.mode else 0.0
            level_match = 1.0 if query.transformationLevel == ex.transformationLevel else 0.0
            template_match = (
                1.0
                if (not query.latexTemplateType)
                or (query.latexTemplateType == ex.latexTemplateType)
                or (ex.latexTemplateType == "generic")
                else 0.0
            )
            # quality scaled to [0, 1]
            q = max(0.0, min(1.0, ex.qualityScore / 10.0))

            # Relevance gate: an example is "related" only if it shares
            # *content* with the query — either keyword overlap or target
            # role family match. Without this gate, mode/level/quality
            # bonuses alone would let unrelated examples leak through.
            if keyword_overlap < 0.05 and target_family_match == 0.0:
                continue

            score = (
                0.45 * keyword_overlap
                + 0.25 * target_family_match
                + 0.10 * source_family_sim
                + 0.05 * mode_match
                + 0.05 * level_match
                + 0.05 * template_match
                + 0.05 * q
            )

            if score >= SIMILARITY_THRESHOLD:
                results.append((score, ex))

        results.sort(key=lambda r: r[0], reverse=True)
        return [ex for _, ex in results[:limit]]
