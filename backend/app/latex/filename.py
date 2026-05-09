"""Dynamic, generic filename generation.

Pattern (per prompt §21):

    User_Name_CompanyName_JobID.{tex,pdf}

Falls back to ``RoleName`` if no Job ID is provided, and to ``Candidate`` /
``TargetCompany`` / ``TargetRole`` placeholders if the corresponding fields
are missing. NEVER hardcodes a specific person, company, or role.
"""

from __future__ import annotations

import re

from ..core.constants import DEFAULT_CANDIDATE, DEFAULT_COMPANY, DEFAULT_ROLE


_UNSAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")
_TRIM_RE = re.compile(r"^_+|_+$")


def _slug(value: str | None, fallback: str, max_len: int = 40) -> str:
    if not value:
        value = fallback
    cleaned = _UNSAFE_RE.sub("_", value.strip())
    cleaned = _TRIM_RE.sub("", cleaned)
    if not cleaned:
        cleaned = fallback
    return cleaned[:max_len]


def build_filename_base(
    candidate_name: str | None,
    company_name: str | None,
    job_id: str | None,
    role_name: str | None,
) -> str:
    candidate = _slug(candidate_name, DEFAULT_CANDIDATE)
    company = _slug(company_name, DEFAULT_COMPANY)
    suffix = (
        _slug(job_id, "", max_len=24)
        if job_id
        else _slug(role_name, DEFAULT_ROLE, max_len=30)
    )
    if not suffix:
        suffix = _slug(role_name, DEFAULT_ROLE, max_len=30)
    return f"{candidate}_{company}_{suffix}"
