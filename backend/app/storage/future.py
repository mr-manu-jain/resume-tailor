"""Stubs for future cloud storage providers.

These exist purely as interface anchors so the migration path is obvious.
They MUST NOT be wired into the runtime — see ``StorageProvider`` instead.
"""

from __future__ import annotations

from typing import Any

from ..core.types import Application, TailoringJob
from .provider import StorageProvider


class MongoStorageProvider(StorageProvider):  # pragma: no cover - design-time stub
    """Future MongoDB Atlas-backed storage.

    Tables (collections):
      * users
      * tailoring_jobs
      * applications
      * resume_metadata

    The contract intentionally matches :class:`LocalStorageProvider` so that
    swapping providers is a single wiring change in the application factory.
    """

    def __init__(self, *_: Any, **__: Any) -> None:
        raise NotImplementedError(
            "MongoStorageProvider is a design-time stub. "
            "MongoDB Atlas is intentionally NOT implemented in the local MVP."
        )

    async def saveTailoringJob(self, job: TailoringJob) -> TailoringJob:
        raise NotImplementedError

    async def getTailoringJob(self, id: str) -> TailoringJob | None:
        raise NotImplementedError

    async def listTailoringJobs(self, userId: str) -> list[TailoringJob]:
        raise NotImplementedError

    async def saveApplication(self, application: Application) -> Application:
        raise NotImplementedError

    async def listApplications(self, userId: str) -> list[Application]:
        raise NotImplementedError

    async def updateApplication(self, id: str, patch: dict[str, Any]) -> Application:
        raise NotImplementedError

    async def deleteApplication(self, id: str) -> None:
        raise NotImplementedError

    async def writeJobArtifact(self, jobId: str, filename: str, data: bytes | str) -> str:
        raise NotImplementedError

    async def readJobArtifact(self, jobId: str, filename: str) -> bytes:
        raise NotImplementedError

    async def jobArtifactExists(self, jobId: str, filename: str) -> bool:
        raise NotImplementedError
