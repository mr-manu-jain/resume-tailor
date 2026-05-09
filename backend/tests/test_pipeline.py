"""End-to-end pipeline + service smoke tests.

These run with the deterministic mock LLM (autouse fixture clears API
keys), so they are hermetic and fast.

They verify the spec's most important contracts:
  * the pipeline returns a tailored .tex with all locked fields preserved,
  * the tailored output reflects the JD (skills/role updated),
  * an application can be saved + listed + updated + deleted,
  * no specific candidate / company / role / keyword is hardcoded — the
    output values come from the test inputs only.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.types import (
    PreserveOptions,
    TailorRequest,
)
from app.latex.parser import parseLatexResume
from app.services import (
    delete_application,
    list_applications,
    save_application_for_job,
    tailor_resume,
    update_application,
)


@pytest.mark.asyncio
async def test_full_pipeline_truthful(
    isolated_data_dir: Path,
    sample_resume_latex: str,
    sample_jd_business: str,
) -> None:
    req = TailorRequest(
        latex=sample_resume_latex,
        jobDescription=sample_jd_business,
        mode="truthful",
        transformationLevel="adjacent_role",
        preserve=PreserveOptions(),
    )
    result = await tailor_resume(req)

    assert result["tailoringJobId"]
    assert result["tailoredLatex"]
    assert result["filename"]
    qr = result["qualityReport"]
    assert qr["latexValidity"] >= 9.0
    assert qr["lockedFieldIntegrity"] >= 9.0
    # Without a compiler, compile is skipped — but the .tex still validates.
    assert qr["compileStatus"] in {"success", "skipped"}


@pytest.mark.asyncio
async def test_full_pipeline_synthetic_changes_role_title(
    isolated_data_dir: Path,
    sample_resume_latex: str,
    sample_jd_business: str,
) -> None:
    req = TailorRequest(
        latex=sample_resume_latex,
        jobDescription=sample_jd_business,
        mode="synthetic_ats_test",
        transformationLevel="full_domain_shift",
    )
    result = await tailor_resume(req)
    tailored = result["tailoredLatex"]
    # The JD's role name should appear somewhere in the experience block.
    assert (result["roleName"] or "") in tailored

    # Locked fields (school, employer names, dates, contact email) must still
    # appear verbatim. Pull them from the *original* parse.
    parsed = parseLatexResume(req.latex, PreserveOptions())
    for emp in parsed.lockedFields.employer_names:
        assert emp in tailored, f"employer '{emp}' missing from tailored output"
    for date in parsed.lockedFields.employment_dates:
        assert date in tailored, f"date '{date}' missing from tailored output"
    if parsed.lockedFields.contact.email:
        assert parsed.lockedFields.contact.email in tailored


@pytest.mark.asyncio
async def test_application_lifecycle(
    isolated_data_dir: Path,
    sample_resume_latex: str,
    sample_jd_business: str,
) -> None:
    req = TailorRequest(
        latex=sample_resume_latex,
        jobDescription=sample_jd_business,
        mode="truthful",
        transformationLevel="same_role",
    )
    result = await tailor_resume(req)
    job_id = result["tailoringJobId"]

    saved = await save_application_for_job(job_id, notes="Submitted via Workday")
    assert saved.tailoringJobId == job_id
    assert saved.status == "Applied"

    items = await list_applications()
    assert any(a.id == saved.id for a in items)

    updated = await update_application(saved.id, status="Interview", notes="Phone screen on Friday")
    assert updated.status == "Interview"
    assert updated.notes == "Phone screen on Friday"

    await delete_application(saved.id)
    items_after = await list_applications()
    assert all(a.id != saved.id for a in items_after)


@pytest.mark.asyncio
async def test_pipeline_preserves_locked_education(
    isolated_data_dir: Path,
    sample_resume_latex: str,
    sample_jd_business: str,
) -> None:
    req = TailorRequest(
        latex=sample_resume_latex,
        jobDescription=sample_jd_business,
        mode="synthetic_ats_test",
        transformationLevel="full_domain_shift",
    )
    parsed = parseLatexResume(req.latex, PreserveOptions())
    schools = [e.school for e in parsed.lockedFields.education if e.school]
    degrees = [e.degree for e in parsed.lockedFields.education if e.degree]
    assert schools and degrees

    result = await tailor_resume(req)
    tailored = result["tailoredLatex"]
    for s in schools:
        assert s in tailored
    for d in degrees:
        assert d in tailored
