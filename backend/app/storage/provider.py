"""Abstract storage interface.

All API code must depend on this interface, never on a concrete provider.
That way, swapping the local JSON/filesystem backend for MongoDB Atlas later
is a one-line wiring change.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from ..core.types import Application, TailoringJob


class StorageProvider(ABC):
    # ----- TailoringJob -----

    @abstractmethod
    async def saveTailoringJob(self, job: TailoringJob) -> TailoringJob: ...

    @abstractmethod
    async def getTailoringJob(self, id: str) -> TailoringJob | None: ...

    @abstractmethod
    async def listTailoringJobs(self, userId: str) -> list[TailoringJob]: ...

    # ----- Application -----

    @abstractmethod
    async def saveApplication(self, application: Application) -> Application: ...

    @abstractmethod
    async def listApplications(self, userId: str) -> list[Application]: ...

    @abstractmethod
    async def updateApplication(self, id: str, patch: dict[str, Any]) -> Application: ...

    @abstractmethod
    async def deleteApplication(self, id: str) -> None: ...

    # ----- Artifact files (local-only concern, but kept on the interface so
    # cloud providers can override with object-storage equivalents) -----

    @abstractmethod
    async def writeJobArtifact(self, jobId: str, filename: str, data: bytes | str) -> str: ...

    @abstractmethod
    async def readJobArtifact(self, jobId: str, filename: str) -> bytes: ...

    @abstractmethod
    async def jobArtifactExists(self, jobId: str, filename: str) -> bool: ...
