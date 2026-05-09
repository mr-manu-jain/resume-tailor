"""Application tracker routes."""

from __future__ import annotations

import csv
import io

from fastapi import APIRouter
from fastapi.responses import Response
from pydantic import BaseModel

from .. import services
from ..core.constants import ApplicationStatus
from ..core.types import Application

router = APIRouter(prefix="/api/applications", tags=["applications"])


class CreateApplicationBody(BaseModel):
    tailoringJobId: str
    notes: str | None = ""


class PatchApplicationBody(BaseModel):
    status: ApplicationStatus | None = None
    notes: str | None = None


@router.post("")
async def create_application(body: CreateApplicationBody) -> Application:
    return await services.save_application_for_job(
        body.tailoringJobId, notes=body.notes or ""
    )


@router.get("")
async def list_applications() -> list[Application]:
    return await services.list_applications()


@router.patch("/{application_id}")
async def patch_application(application_id: str, body: PatchApplicationBody) -> Application:
    return await services.update_application(
        application_id, status=body.status, notes=body.notes
    )


@router.delete("/{application_id}")
async def delete_application(application_id: str) -> dict:
    await services.delete_application(application_id)
    return {"deleted": True, "id": application_id}


@router.get("/export")
async def export_applications() -> Response:
    items = await services.list_applications()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "appliedDate",
            "company",
            "candidate",
            "role",
            "jobId",
            "resumeFilename",
            "status",
            "notes",
            "syntheticTest",
            "tailoringJobId",
            "createdAt",
            "updatedAt",
        ]
    )
    for a in items:
        writer.writerow(
            [
                a.appliedDate,
                a.companyName,
                a.candidateName,
                a.roleName,
                a.jobId or "",
                a.resumeFilename,
                a.status,
                a.notes or "",
                "yes" if a.syntheticTest else "no",
                a.tailoringJobId,
                a.createdAt,
                a.updatedAt,
            ]
        )
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="applications.csv"'},
    )
