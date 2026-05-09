"""Local filesystem + JSON implementation of StorageProvider.

Layout (relative to ``settings.data_dir``):

    /data
        applications.json
        rag_examples.json           (managed by the RAG provider, not here)
        /jobs
            /<tailoringJobId>
                metadata.json
                original.tex
                template_with_placeholders.tex
                tailored.tex
                tailored.pdf            (only if compile succeeds)
                quality_report.json
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from ..config import Settings, get_settings
from ..core.exceptions import (
    ApplicationNotFoundError,
    ApplicationSaveFailedError,
    DownloadFileMissingError,
    TailoringJobNotFoundError,
)
from ..core.types import Application, TailoringJob
from ..utils.ids import now_iso
from ..utils.safe_path import safe_join
from .provider import StorageProvider


class LocalStorageProvider(StorageProvider):
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._lock = asyncio.Lock()
        self._settings.ensure_dirs()
        if not self._settings.applications_path.exists():
            self._write_json(self._settings.applications_path, [])

    # ---------- helpers ----------

    @staticmethod
    def _write_json(path: Path, data: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    @staticmethod
    def _read_json(path: Path, default: Any) -> Any:
        if not path.exists():
            return default
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return default

    def _job_dir(self, job_id: str) -> Path:
        return safe_join(self._settings.jobs_dir, job_id)

    # ---------- TailoringJob ----------

    async def saveTailoringJob(self, job: TailoringJob) -> TailoringJob:
        async with self._lock:
            job_dir = self._job_dir(job.id)
            job_dir.mkdir(parents=True, exist_ok=True)
            self._write_json(job_dir / "metadata.json", job.model_dump(mode="json"))
            self._write_json(
                job_dir / "quality_report.json",
                job.qualityReport.model_dump(mode="json"),
            )
            return job

    async def getTailoringJob(self, id: str) -> TailoringJob | None:
        async with self._lock:
            try:
                job_dir = self._job_dir(id)
            except ValueError:
                return None
            meta = job_dir / "metadata.json"
            if not meta.exists():
                return None
            try:
                raw = json.loads(meta.read_text(encoding="utf-8"))
                return TailoringJob.model_validate(raw)
            except (json.JSONDecodeError, ValueError):
                return None

    async def listTailoringJobs(self, userId: str) -> list[TailoringJob]:
        async with self._lock:
            jobs: list[TailoringJob] = []
            if not self._settings.jobs_dir.exists():
                return jobs
            for child in self._settings.jobs_dir.iterdir():
                meta = child / "metadata.json"
                if not meta.exists():
                    continue
                try:
                    raw = json.loads(meta.read_text(encoding="utf-8"))
                    job = TailoringJob.model_validate(raw)
                    if job.userId == userId:
                        jobs.append(job)
                except (json.JSONDecodeError, ValueError):
                    continue
            jobs.sort(key=lambda j: j.createdAt, reverse=True)
            return jobs

    # ---------- Applications ----------

    async def saveApplication(self, application: Application) -> Application:
        async with self._lock:
            try:
                items = self._read_json(self._settings.applications_path, [])
                items.append(application.model_dump(mode="json"))
                self._write_json(self._settings.applications_path, items)
                return application
            except OSError as e:
                raise ApplicationSaveFailedError(
                    "Could not save application locally.", details={"reason": str(e)}
                ) from e

    async def listApplications(self, userId: str) -> list[Application]:
        async with self._lock:
            raw_items = self._read_json(self._settings.applications_path, [])
            applications: list[Application] = []
            for raw in raw_items:
                try:
                    app = Application.model_validate(raw)
                    if app.userId == userId:
                        applications.append(app)
                except ValueError:
                    continue
            applications.sort(key=lambda a: a.createdAt, reverse=True)
            return applications

    async def updateApplication(self, id: str, patch: dict[str, Any]) -> Application:
        async with self._lock:
            raw_items = self._read_json(self._settings.applications_path, [])
            updated: Application | None = None
            new_items: list[dict[str, Any]] = []
            for raw in raw_items:
                if raw.get("id") == id:
                    raw = {**raw, **patch, "updatedAt": now_iso()}
                    updated = Application.model_validate(raw)
                    new_items.append(updated.model_dump(mode="json"))
                else:
                    new_items.append(raw)
            if updated is None:
                raise ApplicationNotFoundError(f"Application {id} not found.")
            self._write_json(self._settings.applications_path, new_items)
            return updated

    async def deleteApplication(self, id: str) -> None:
        async with self._lock:
            raw_items = self._read_json(self._settings.applications_path, [])
            new_items = [r for r in raw_items if r.get("id") != id]
            if len(new_items) == len(raw_items):
                raise ApplicationNotFoundError(f"Application {id} not found.")
            self._write_json(self._settings.applications_path, new_items)

    # ---------- Artifacts ----------

    async def writeJobArtifact(self, jobId: str, filename: str, data: bytes | str) -> str:
        async with self._lock:
            job_dir = self._job_dir(jobId)
            job_dir.mkdir(parents=True, exist_ok=True)
            target = job_dir / filename
            if isinstance(data, str):
                target.write_text(data, encoding="utf-8")
            else:
                target.write_bytes(data)
            return str(target)

    async def readJobArtifact(self, jobId: str, filename: str) -> bytes:
        async with self._lock:
            job_dir = self._job_dir(jobId)
            target = job_dir / filename
            if not target.exists():
                if not (job_dir / "metadata.json").exists():
                    raise TailoringJobNotFoundError(f"Tailoring job {jobId} not found.")
                raise DownloadFileMissingError(
                    f"Requested artifact '{filename}' not found for job {jobId}.",
                    details={"jobId": jobId, "filename": filename},
                )
            return target.read_bytes()

    async def jobArtifactExists(self, jobId: str, filename: str) -> bool:
        async with self._lock:
            try:
                job_dir = self._job_dir(jobId)
            except ValueError:
                return False
            return (job_dir / filename).exists()
