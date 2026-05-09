"""End-to-end tailoring pipeline.

Orchestration is intentionally deterministic — there is **no autonomous
agent loop**. We compose typed steps with LangChain's ``RunnableLambda`` so
each step is independently traceable (e.g. via LangSmith if configured) and
the wiring is obvious from one place.
"""

from __future__ import annotations

import logging

from langchain_core.runnables import RunnableLambda

from ..core.constants import (
    MIN_FINAL_SCORE,
    MIN_LATEX_VALIDITY,
    MIN_LOCKED_FIELD_INTEGRITY,
    MIN_ONE_PAGE_FIT,
)
from ..core.exceptions import TailoringFailedError
from ..core.types import TailorPipelineState
from ..rag import VectorStoreProvider
from . import steps

logger = logging.getLogger(__name__)


def TailorResumeChain(rag: VectorStoreProvider):  # noqa: N802 - public name per spec
    """Build (but do not run) the typed tailoring chain.

    Returns a LangChain Runnable that accepts a :class:`TailorPipelineState`
    and produces a final state. The chain is wrapped so it can be inspected
    or re-run with different inputs.
    """

    parse = RunnableLambda(steps.parse_and_template_step)
    jd_extract = RunnableLambda(steps.jd_extraction_step)
    evidence = RunnableLambda(steps.resume_evidence_step)
    rag_q = RunnableLambda(steps.rag_query_step)

    async def _retrieve(state: TailorPipelineState) -> TailorPipelineState:
        return await steps.rag_retrieval_step(state, rag)

    rag_retrieve = RunnableLambda(_retrieve)
    variant_gen = RunnableLambda(steps.variant_generation_step)
    judge = RunnableLambda(steps.variant_judge_step)
    render = RunnableLambda(steps.render_latex_step)
    validate = RunnableLambda(steps.validation_step)
    compile_pdf = RunnableLambda(steps.compile_step)
    pdf_text = RunnableLambda(steps.pdf_text_step)
    score = RunnableLambda(steps.quality_score_step)

    sequence = (
        parse
        | jd_extract
        | evidence
        | rag_q
        | rag_retrieve
        | variant_gen
        | judge
        | render
        | validate
        | compile_pdf
        | pdf_text
        | score
    )
    return sequence


async def run_tailor_resume(
    state: TailorPipelineState,
    rag: VectorStoreProvider,
) -> TailorPipelineState:
    """Run the chain, then run a single targeted repair pass if needed."""
    chain = TailorResumeChain(rag)
    try:
        state = await chain.ainvoke(state)
    except Exception as e:
        logger.exception("Tailor pipeline failed: %s", e)
        raise TailoringFailedError(
            "Tailoring pipeline failed before repair could run.",
            details={"error": str(e)},
        ) from e

    if not _should_repair(state):
        return state

    state.progressLog.append("Running targeted repair pass")
    try:
        state = await steps.repair_step(state)
        state = steps.render_latex_step(state)
        state = steps.validation_step(state)
        state = await steps.compile_step(state)
        state = await steps.pdf_text_step(state)
        state = steps.quality_score_step(state)
    except Exception as e:  # pragma: no cover - defensive
        logger.warning("Repair pass failed: %s. Returning best-effort output.", e)
        state.warnings.append(f"Repair pass failed: {e}")

    return state


def _should_repair(state: TailorPipelineState) -> bool:
    if state.repaired:
        return False
    if state.judgeResult and not state.judgeResult.accept:
        return True
    if state.validationReport and not state.validationReport.accepted:
        return True
    if not state.qualityReport:
        return False
    q = state.qualityReport
    return (
        q.finalScore < MIN_FINAL_SCORE
        or q.latexValidity < MIN_LATEX_VALIDITY
        or q.lockedFieldIntegrity < MIN_LOCKED_FIELD_INTEGRITY
        or q.onePageFit < MIN_ONE_PAGE_FIT
    )
