"""Tailoring + download routes."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import Response

from .. import services
from ..core.exceptions import DownloadFileMissingError
from ..core.types import TailorRequest

router = APIRouter(prefix="/api/tailor", tags=["tailor"])


@router.post("")
async def tailor(req: TailorRequest) -> dict:
    return await services.tailor_resume(req)


@router.get("/{tailoring_job_id}/download/pdf")
async def download_pdf(tailoring_job_id: str) -> Response:
    storage = services.get_storage()
    if not await storage.jobArtifactExists(tailoring_job_id, "tailored.pdf"):
        raise DownloadFileMissingError(
            "Tailored PDF not available. PDF compilation may have been skipped or failed.",
            details={"tailoringJobId": tailoring_job_id},
        )
    data = await storage.readJobArtifact(tailoring_job_id, "tailored.pdf")
    job = await storage.getTailoringJob(tailoring_job_id)
    filename = f"{(job.generatedFilename if job else 'resume')}.pdf"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{tailoring_job_id}/download/tex")
async def download_tex(tailoring_job_id: str) -> Response:
    storage = services.get_storage()
    data = await storage.readJobArtifact(tailoring_job_id, "tailored.tex")
    job = await storage.getTailoringJob(tailoring_job_id)
    filename = f"{(job.generatedFilename if job else 'resume')}.tex"
    return Response(
        content=data,
        media_type="application/x-tex",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
