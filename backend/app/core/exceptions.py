"""Friendly, controlled error types.

These map 1:1 to the error codes documented in the prompt (§24). They are
caught at the API layer and rendered with the standard error envelope:

    {"error": true, "code": str, "message": str, "details": object | null}
"""

from __future__ import annotations

from typing import Any


class RezoomeError(Exception):
    """Base error for controlled, user-facing failures."""

    code: str = "REZOOME_ERROR"
    http_status: int = 400

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details

    def to_envelope(self) -> dict[str, Any]:
        return {
            "error": True,
            "code": self.code,
            "message": self.message,
            "details": self.details,
        }


class MissingLatexInputError(RezoomeError):
    code = "MISSING_LATEX_INPUT"


class MissingJobDescriptionError(RezoomeError):
    code = "MISSING_JOB_DESCRIPTION"


class InvalidLatexError(RezoomeError):
    code = "INVALID_LATEX"


class CouldNotParseSectionsError(RezoomeError):
    code = "COULD_NOT_PARSE_SECTIONS"


class LlmJsonParsingError(RezoomeError):
    code = "LLM_JSON_PARSE_FAILED"
    http_status = 502


class TailoringFailedError(RezoomeError):
    code = "TAILORING_FAILED"
    http_status = 500


class LatexCompileFailedError(RezoomeError):
    code = "LATEX_COMPILE_FAILED"
    http_status = 500


class LatexCompilerNotAvailableError(RezoomeError):
    """Raised when no LaTeX engine is installed locally.

    Pipeline still produces a tailored .tex; only PDF-dependent metrics are
    skipped. The API layer treats this as a *warning* attached to the
    successful response, not a hard failure.
    """

    code = "LATEX_COMPILER_NOT_AVAILABLE"
    http_status = 200


class PdfExceedsOnePageError(RezoomeError):
    code = "PDF_EXCEEDS_ONE_PAGE"
    http_status = 200  # warning, not failure


class LockedFieldsChangedError(RezoomeError):
    code = "LOCKED_FIELDS_CHANGED"


class DownloadFileMissingError(RezoomeError):
    code = "DOWNLOAD_FILE_MISSING"
    http_status = 404


class ApplicationSaveFailedError(RezoomeError):
    code = "APPLICATION_SAVE_FAILED"
    http_status = 500


class ApplicationNotFoundError(RezoomeError):
    code = "APPLICATION_NOT_FOUND"
    http_status = 404


class TailoringJobNotFoundError(RezoomeError):
    code = "TAILORING_JOB_NOT_FOUND"
    http_status = 404
