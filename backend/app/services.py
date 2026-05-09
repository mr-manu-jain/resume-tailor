"""Service layer: glue between API routes, chains, and storage.

Routes import from here so that swapping a storage / RAG / LLM backend is a
single, isolated change.
"""

from __future__ import annotations

import logging
from typing import Any

from .chains import run_tailor_resume
from .config import MOCK_USER_ID
from .core.constants import MAX_JD_CHARS, MAX_LATEX_BYTES
from .core.exceptions import (
    LatexCompilerNotAvailableError,
    MissingJobDescriptionError,
    MissingLatexInputError,
    PdfExceedsOnePageError,
    TailoringFailedError,
)
from .core.types import (
    Application,
    ApplicationStatus,
    QualityReport,
    TailorPipelineState,
    TailorRequest,
    TailoringJob,
)
from .latex.filename import build_filename_base
from .rag import LocalVectorStoreProvider
from .storage import LocalStorageProvider
from .utils.ids import new_id, now_iso, today_iso_date

logger = logging.getLogger(__name__)


_storage = LocalStorageProvider()
_rag = LocalVectorStoreProvider()


def get_storage() -> LocalStorageProvider:
    return _storage


def get_rag() -> LocalVectorStoreProvider:
    return _rag


# ---------------------------------------------------------------------------
# Tailoring service
# ---------------------------------------------------------------------------


async def tailor_resume(req: TailorRequest) -> dict[str, Any]:
    _validate_request(req)

    state = TailorPipelineState(request=req)
    state = await run_tailor_resume(state, _rag)

    if not state.tailoredLatex or not state.qualityReport:
        raise TailoringFailedError(
            "Pipeline did not produce a tailored resume.",
            details={"errors": state.errors, "warnings": state.warnings},
        )

    job = await _persist_job(state)

    response: dict[str, Any] = {
        "tailoringJobId": job.id,
        "tailoredLatex": job.tailoredLatex,
        "pdfUrl": f"/api/tailor/{job.id}/download/pdf",
        "texUrl": f"/api/tailor/{job.id}/download/tex",
        "filename": job.generatedFilename,
        "companyName": job.companyName or "",
        "roleName": job.roleName or "",
        "jobId": job.jobId,
        "candidateName": job.candidateName,
        "qualityReport": job.qualityReport.model_dump(mode="json"),
    }

    # Surface non-fatal warnings as informational error envelopes the UI can
    # render alongside the success body.
    if job.qualityReport.compileStatus == "skipped":
        response["compileWarning"] = LatexCompilerNotAvailableError(
            "PDF compilation skipped — install tectonic or latexmk to enable PDF output.",
            details={"hint": "brew install tectonic poppler"},
        ).to_envelope()
    if job.qualityReport.pageCount > 1:
        response["onePageWarning"] = PdfExceedsOnePageError(
            f"Tailored PDF is {job.qualityReport.pageCount} pages; one-page fit is preferred.",
        ).to_envelope()

    return response


async def _persist_job(state: TailorPipelineState) -> TailoringJob:
    request = state.request
    parsed = state.parsedResume
    quality: QualityReport = state.qualityReport  # type: ignore[assignment]
    selected = state.selectedBlocks

    candidate_name = (
        (state.resumeEvidence and state.resumeEvidence.candidate_name)
        or (parsed and parsed.candidateName)
    )
    company_name = (state.jdProfile.company_name if state.jdProfile else None) or request.companyName
    role_name = (state.jdProfile.role_name if state.jdProfile else None) or request.roleName
    job_id = (state.jdProfile.job_id if state.jdProfile else None) or request.jobId

    filename_base = build_filename_base(candidate_name, company_name, job_id, role_name)

    job = TailoringJob(
        id=new_id("job"),
        userId=MOCK_USER_ID,
        mode=request.mode,
        transformationLevel=request.transformationLevel,
        companyName=company_name,
        roleName=role_name,
        jobId=job_id,
        candidateName=candidate_name,
        originalLatex=request.latex,
        tailoredLatex=state.tailoredLatex or "",
        originalTexPath="",
        templatePath="",
        tailoredTexPath="",
        tailoredPdfPath="",
        generatedFilename=filename_base,
        jobDescriptionText=request.jobDescription,
        qualityReport=quality,
        lockedFields=parsed.lockedFields if parsed else state.lockedFields,  # type: ignore[arg-type]
        mutableBlocks=parsed.mutableBlocks if parsed else state.mutableBlocks,  # type: ignore[arg-type]
        syntheticTest=request.mode == "synthetic_ats_test",
        createdAt=now_iso(),
    )

    # Write artifacts to job directory.
    storage = _storage
    job.originalTexPath = await storage.writeJobArtifact(job.id, "original.tex", request.latex)
    if state.placeholderTemplate:
        job.templatePath = await storage.writeJobArtifact(
            job.id, "template_with_placeholders.tex", state.placeholderTemplate
        )
    job.tailoredTexPath = await storage.writeJobArtifact(
        job.id, "tailored.tex", state.tailoredLatex or ""
    )
    pdf_bytes = state.compileResult.get("pdf_bytes")
    if isinstance(pdf_bytes, bytes):
        job.tailoredPdfPath = await storage.writeJobArtifact(job.id, "tailored.pdf", pdf_bytes)

    state.tailoringJobId = job.id
    state.savedJob = job
    await storage.saveTailoringJob(job)
    return job


def _validate_request(req: TailorRequest) -> None:
    if not req.latex or not req.latex.strip():
        raise MissingLatexInputError("LaTeX resume input is required.")
    if len(req.latex.encode("utf-8")) > MAX_LATEX_BYTES:
        raise MissingLatexInputError(
            "LaTeX input is too large.",
            details={"max_bytes": MAX_LATEX_BYTES},
        )
    if not req.jobDescription or not req.jobDescription.strip():
        raise MissingJobDescriptionError("Job description is required.")
    if len(req.jobDescription) > MAX_JD_CHARS:
        raise MissingJobDescriptionError(
            "Job description is too long.",
            details={"max_chars": MAX_JD_CHARS},
        )


# ---------------------------------------------------------------------------
# Application service
# ---------------------------------------------------------------------------


async def save_application_for_job(tailoringJobId: str, notes: str = "") -> Application:
    job = await _storage.getTailoringJob(tailoringJobId)
    if job is None:
        from .core.exceptions import TailoringJobNotFoundError

        raise TailoringJobNotFoundError(f"Tailoring job {tailoringJobId} not found.")

    application = Application(
        id=new_id("app"),
        userId=MOCK_USER_ID,
        tailoringJobId=tailoringJobId,
        appliedDate=today_iso_date(),
        companyName=job.companyName or "Unknown",
        candidateName=job.candidateName or "Candidate",
        roleName=job.roleName or "Unknown Role",
        jobId=job.jobId,
        resumeFilename=f"{job.generatedFilename}.pdf",
        status="Applied",
        notes=notes or "",
        syntheticTest=job.syntheticTest,
        createdAt=now_iso(),
        updatedAt=now_iso(),
    )
    return await _storage.saveApplication(application)


async def list_applications() -> list[Application]:
    return await _storage.listApplications(MOCK_USER_ID)


async def update_application(id: str, *, status: ApplicationStatus | None = None, notes: str | None = None) -> Application:
    patch: dict[str, Any] = {}
    if status is not None:
        patch["status"] = status
    if notes is not None:
        patch["notes"] = notes
    if not patch:
        existing = await _storage.listApplications(MOCK_USER_ID)
        for a in existing:
            if a.id == id:
                return a
    return await _storage.updateApplication(id, patch)


async def delete_application(id: str) -> None:
    await _storage.deleteApplication(id)
