"""Individual chain steps.

Every step is an ``async`` callable that takes a :class:`TailorPipelineState`
and returns the (mutated) state. They are intentionally small so the orchestrator
can compose, retry, and trace them individually.
"""

from __future__ import annotations

import logging
from typing import Any

from ..ats import compute_quality_report
from ..core.types import (
    GeneratedVariantsBundle,
    JDProfile,
    LockedFields,
    MutableBlocks,
    RAGQueries,
    RepairResult,
    ResumeEvidence,
    TailorPipelineState,
    TransformationFilters,
    TransformationQuery,
    VariantJudgeResult,
)
from ..latex.compile import compile_latex
from ..latex.parser import parseLatexResume
from ..latex.pdf_text import extract_pdf_info
from ..latex.placeholders import createPlaceholderTemplate, renderTailoredLatex
from ..latex.validator import validateLockedFields
from ..llm import call_json_model
from ..llm.prompts import (
    JD_EXTRACTION_SYSTEM,
    JD_EXTRACTION_USER,
    RAG_QUERY_SYSTEM,
    RAG_QUERY_USER,
    REPAIR_SYSTEM,
    REPAIR_USER,
    RESUME_EVIDENCE_SYSTEM,
    RESUME_EVIDENCE_USER,
    VARIANT_GENERATION_SYSTEM,
    VARIANT_GENERATION_USER,
    VARIANT_JUDGE_SYSTEM,
    VARIANT_JUDGE_USER,
    render,
)
from ..rag import VectorStoreProvider

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 0. Parse & template
# ---------------------------------------------------------------------------


def parse_and_template_step(state: TailorPipelineState) -> TailorPipelineState:
    parsed = parseLatexResume(state.request.latex, state.request.preserve)
    state.parsedResume = parsed
    state.lockedFields = parsed.lockedFields
    state.mutableBlocks = parsed.mutableBlocks

    template, placeholder_map = createPlaceholderTemplate(state.request.latex, parsed)
    state.placeholderTemplate = template
    state.placeholderMap = placeholder_map

    state.progressLog.append("Parsing LaTeX")
    return state


# ---------------------------------------------------------------------------
# 1. JD extraction
# ---------------------------------------------------------------------------


async def jd_extraction_step(state: TailorPipelineState) -> TailorPipelineState:
    state.progressLog.append("Extracting job requirements")
    user_prompt = render(JD_EXTRACTION_USER, JOB_DESCRIPTION=state.request.jobDescription)
    jd: JDProfile = await call_json_model(
        modelTier="cheap",
        systemPrompt=JD_EXTRACTION_SYSTEM,
        userPrompt=user_prompt,
        schema=JDProfile,
        temperature=0.0,
    )
    # Honour user-supplied overrides (these win over LLM extraction).
    if state.request.companyName:
        jd.company_name = state.request.companyName
    if state.request.roleName:
        jd.role_name = state.request.roleName
    if state.request.jobId:
        jd.job_id = state.request.jobId
    state.jdProfile = jd
    return state


# ---------------------------------------------------------------------------
# 2. Resume evidence extraction
# ---------------------------------------------------------------------------


async def resume_evidence_step(state: TailorPipelineState) -> TailorPipelineState:
    state.progressLog.append("Extracting resume evidence")
    parsed_dump = state.parsedResume.model_dump(mode="json") if state.parsedResume else {}
    jd_dump = state.jdProfile.model_dump(mode="json") if state.jdProfile else {}
    user_prompt = render(
        RESUME_EVIDENCE_USER,
        PARSED_RESUME_JSON=parsed_dump,
        JD_JSON=jd_dump,
        MODE=state.request.mode,
    )
    evidence: ResumeEvidence = await call_json_model(
        modelTier="cheap",
        systemPrompt=RESUME_EVIDENCE_SYSTEM,
        userPrompt=user_prompt,
        schema=ResumeEvidence,
        temperature=0.0,
    )
    if not evidence.candidate_name and state.parsedResume:
        evidence.candidate_name = state.parsedResume.candidateName
    state.resumeEvidence = evidence
    return state


# ---------------------------------------------------------------------------
# 3. RAG query generation + retrieval
# ---------------------------------------------------------------------------


async def rag_query_step(state: TailorPipelineState) -> TailorPipelineState:
    state.progressLog.append("Retrieving examples")
    jd_dump = state.jdProfile.model_dump(mode="json") if state.jdProfile else {}
    evidence_dump = state.resumeEvidence.model_dump(mode="json") if state.resumeEvidence else {}
    user_prompt = render(
        RAG_QUERY_USER,
        JD_JSON=jd_dump,
        EVIDENCE_JSON=evidence_dump,
        MODE=state.request.mode,
        TRANSFORMATION_LEVEL=state.request.transformationLevel,
    )
    queries: RAGQueries = await call_json_model(
        modelTier="cheap",
        systemPrompt=RAG_QUERY_SYSTEM,
        userPrompt=user_prompt,
        schema=RAGQueries,
        temperature=0.0,
    )
    state.ragQueries = queries
    return state


async def rag_retrieval_step(
    state: TailorPipelineState,
    rag: VectorStoreProvider,
) -> TailorPipelineState:
    if not state.ragQueries or not state.jdProfile:
        return state
    jd = state.jdProfile
    evidence = state.resumeEvidence
    template_type = state.parsedResume.latexTemplateType if state.parsedResume else "generic"
    query = TransformationQuery(
        queries=state.ragQueries.queries,
        targetRoleFamily=jd.role_family or "general",
        sourceRoleFamily=(evidence.current_role_family if evidence else None) or "general",
        mode=state.request.mode,
        transformationLevel=state.request.transformationLevel,
        keywords=(jd.required_skills or []) + (jd.ats_keywords or []),
        latexTemplateType=template_type,
    )
    filters = TransformationFilters(
        mode=state.request.mode,
        transformationLevel=state.request.transformationLevel,
        targetRoleFamily=jd.role_family,
        sourceRoleFamily=evidence.current_role_family if evidence else None,
        latexTemplateType=template_type,
        minQualityScore=8.5,
    )
    try:
        examples = await rag.retrieveSimilarTransformations(query, filters, limit=3)
    except Exception as e:  # pragma: no cover - defensive
        logger.info("RAG retrieval failed: %s — continuing without examples.", e)
        examples = []
    state.ragExamples = examples
    return state


# ---------------------------------------------------------------------------
# 4. Variant generation
# ---------------------------------------------------------------------------


async def variant_generation_step(state: TailorPipelineState) -> TailorPipelineState:
    state.progressLog.append("Generating variants")
    locked = (state.lockedFields or LockedFields()).model_dump(mode="json")
    mutable = (state.mutableBlocks or MutableBlocks()).model_dump(mode="json")
    jd_dump = state.jdProfile.model_dump(mode="json") if state.jdProfile else {}
    evidence_dump = state.resumeEvidence.model_dump(mode="json") if state.resumeEvidence else {}
    rag_dump: list[dict[str, Any]] = (
        [e.model_dump(mode="json") for e in state.ragExamples] if state.ragExamples else []
    )
    user_prompt = render(
        VARIANT_GENERATION_USER,
        MODE=state.request.mode,
        TRANSFORMATION_LEVEL=state.request.transformationLevel,
        LOCKED_FIELDS_JSON=locked,
        MUTABLE_BLOCKS_JSON=mutable,
        JD_JSON=jd_dump,
        EVIDENCE_JSON=evidence_dump,
        RAG_EXAMPLES=rag_dump,
    )
    bundle: GeneratedVariantsBundle = await call_json_model(
        modelTier="rewrite",
        systemPrompt=VARIANT_GENERATION_SYSTEM,
        userPrompt=user_prompt,
        schema=GeneratedVariantsBundle,
        temperature=0.4,
    )
    state.variants = bundle.variants
    return state


# ---------------------------------------------------------------------------
# 5. Variant judge
# ---------------------------------------------------------------------------


async def variant_judge_step(state: TailorPipelineState) -> TailorPipelineState:
    state.progressLog.append("Judging variants")
    jd_dump = state.jdProfile.model_dump(mode="json") if state.jdProfile else {}
    evidence_dump = state.resumeEvidence.model_dump(mode="json") if state.resumeEvidence else {}
    variants_dump = {"variants": [v.model_dump(mode="json") for v in state.variants]}
    user_prompt = render(
        VARIANT_JUDGE_USER,
        JD_JSON=jd_dump,
        EVIDENCE_JSON=evidence_dump,
        VARIANTS_JSON=variants_dump,
        MODE=state.request.mode,
    )
    judge: VariantJudgeResult = await call_json_model(
        modelTier="rewrite",
        systemPrompt=VARIANT_JUDGE_SYSTEM,
        userPrompt=user_prompt,
        schema=VariantJudgeResult,
        temperature=0.0,
    )
    state.judgeResult = judge

    # Pick the winning variant.
    by_id = {v.variant_id: v for v in state.variants}
    selected = by_id.get(judge.best_variant_id)
    if selected is None and state.variants:
        # Defensive: pick highest final_score from the judge's own scoring,
        # or the first variant.
        if judge.scores:
            top = max(judge.scores, key=lambda s: s.final_score)
            selected = by_id.get(top.variant_id) or state.variants[0]
        else:
            selected = state.variants[0]
    state.selectedBlocks = selected
    return state


# ---------------------------------------------------------------------------
# 6. Repair (conditional)
# ---------------------------------------------------------------------------


async def repair_step(state: TailorPipelineState) -> TailorPipelineState:
    state.progressLog.append("Repairing variants")
    if not state.selectedBlocks or not state.judgeResult:
        return state

    failure_reason: list[str] = []
    if not state.judgeResult.accept:
        failure_reason.append(state.judgeResult.reason or "judge did not accept")
    if state.validationReport and not state.validationReport.accepted:
        failure_reason.append(
            f"validation: locked_field_changes={state.validationReport.locked_field_changes}; "
            f"latex_syntax_errors={state.validationReport.latex_syntax_errors}"
        )

    user_prompt = render(
        REPAIR_USER,
        FAILURE_REASON="; ".join(failure_reason) or "below threshold",
        VALIDATION_REPORT=(state.validationReport.model_dump(mode="json") if state.validationReport else {}),
        GENERATED_BLOCKS_JSON={"variants": [state.selectedBlocks.model_dump(mode="json")]},
        REPAIR_INSTRUCTIONS=state.judgeResult.repair_instructions,
    )
    result: RepairResult = await call_json_model(
        modelTier="rewrite",
        systemPrompt=REPAIR_SYSTEM,
        userPrompt=user_prompt,
        schema=RepairResult,
        temperature=0.2,
    )
    if result.variants:
        repaired_variant = result.variants[0]
        # Defensive: never accept a "repair" that strips structure (e.g. an
        # empty experience list when the original had experiences). This
        # protects us from a model that returns a structurally valid but
        # content-empty response.
        original = state.selectedBlocks
        if (
            original
            and original.experience
            and not repaired_variant.experience
        ):
            logger.warning(
                "Repair produced empty experience list; keeping original variant."
            )
        else:
            state.selectedBlocks = repaired_variant
            for i, v in enumerate(state.variants):
                if v.variant_id == state.selectedBlocks.variant_id:
                    state.variants[i] = state.selectedBlocks
                    break
    state.repaired = True
    return state


# ---------------------------------------------------------------------------
# 7. Render LaTeX
# ---------------------------------------------------------------------------


def render_latex_step(state: TailorPipelineState) -> TailorPipelineState:
    state.progressLog.append("Validating LaTeX")
    if not (state.parsedResume and state.selectedBlocks):
        return state
    state.tailoredLatex = renderTailoredLatex(
        state.request.latex,
        state.parsedResume,
        state.selectedBlocks,
        state.request.mode,
    )
    return state


# ---------------------------------------------------------------------------
# 8. Validation
# ---------------------------------------------------------------------------


def validation_step(state: TailorPipelineState) -> TailorPipelineState:
    if not (state.tailoredLatex and state.parsedResume):
        return state
    locked = state.parsedResume.lockedFields
    state.validationReport = validateLockedFields(
        original_latex=state.request.latex,
        tailored_latex=state.tailoredLatex,
        locked=locked,
    )
    return state


# ---------------------------------------------------------------------------
# 9. Compile + 10. Extract PDF text
# ---------------------------------------------------------------------------


async def compile_step(state: TailorPipelineState) -> TailorPipelineState:
    state.progressLog.append("Compiling PDF")
    if not state.tailoredLatex:
        return state
    result = await compile_latex(state.tailoredLatex, basename="resume")
    state.compileResult = {
        "success": result.success,
        "engine": result.engine,
        "log": result.log[-2000:] if result.log else "",
        "error": result.error,
        "skipped_reason": result.skipped_reason,
    }
    if result.pdf_bytes is not None:
        state.compileResult["pdf_bytes"] = result.pdf_bytes
    if result.skipped_reason:
        state.warnings.append(result.skipped_reason)
    if result.error and not result.success and not result.skipped_reason:
        state.warnings.append(f"LaTeX compile failed: {result.error}")
    return state


async def pdf_text_step(state: TailorPipelineState) -> TailorPipelineState:
    pdf_bytes: bytes | None = state.compileResult.get("pdf_bytes")
    if pdf_bytes is None:
        # No PDF available; estimate from LaTeX. Page count defaults to 1.
        state.pdfText = None
        state.compileResult.setdefault("page_count", 1)
        return state
    info = await extract_pdf_info(pdf_bytes)
    state.pdfText = info.text
    state.compileResult["page_count"] = info.page_count
    state.compileResult["pdf_text_method"] = info.method
    return state


# ---------------------------------------------------------------------------
# 11. Quality score
# ---------------------------------------------------------------------------


def quality_score_step(state: TailorPipelineState) -> TailorPipelineState:
    state.progressLog.append("Scoring ATS quality")
    locked_integrity = (
        state.validationReport.locked_field_integrity if state.validationReport else 10.0
    )
    latex_validity = (
        state.validationReport.latex_validity if state.validationReport else 10.0
    )
    page_count = int(state.compileResult.get("page_count", 1) or 1)
    if state.compileResult.get("pdf_bytes") is not None:
        compile_status = "success"
    elif state.compileResult.get("skipped_reason"):
        compile_status = "skipped"
    elif state.compileResult.get("error"):
        compile_status = "failed"
    else:
        compile_status = "skipped"

    state.qualityReport = compute_quality_report(
        jd=state.jdProfile,  # type: ignore[arg-type]
        evidence=state.resumeEvidence,  # type: ignore[arg-type]
        judge=state.judgeResult,
        selected_variant_id=state.selectedBlocks.variant_id if state.selectedBlocks else None,
        tailored_latex=state.tailoredLatex or "",
        pdf_text=state.pdfText,
        page_count=page_count,
        compile_status=compile_status,
        locked_field_integrity=locked_integrity,
        latex_validity=latex_validity,
        mode=state.request.mode,
        extra_warnings=state.warnings,
        extra_errors=state.errors,
    )
    return state


def needs_repair(state: TailorPipelineState) -> bool:
    """True if the current state should trigger a single repair pass.

    Triggers (per prompt §16, §20):
      * Judge said do-not-accept
      * Validation report not accepted
      * Locked field integrity below threshold
      * LaTeX validity below threshold
      * (After compile + score) final score below threshold
    """
    if state.repaired:
        return False
    if state.judgeResult and not state.judgeResult.accept:
        return True
    if state.validationReport and not state.validationReport.accepted:
        return True
    if state.qualityReport and state.qualityReport.finalScore < 8.8:
        return True
    return False
