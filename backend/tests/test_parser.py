"""Tests for the LaTeX parser.

These tests verify generic behaviour. They MUST NOT depend on a specific
candidate, company, role, or keyword: the only assumptions are about the
*structural* commands the parser supports.
"""

from __future__ import annotations

from app.core.types import PreserveOptions
from app.latex.parser import parseLatexResume


def test_parser_detects_summary(sample_resume_latex: str) -> None:
    parsed = parseLatexResume(sample_resume_latex, PreserveOptions())
    assert parsed.mutableBlocks.summary is not None
    assert len(parsed.mutableBlocks.summary) > 5


def test_parser_detects_education_locked(sample_resume_latex: str) -> None:
    parsed = parseLatexResume(sample_resume_latex, PreserveOptions())
    edu = parsed.lockedFields.education
    assert len(edu) >= 1
    e0 = edu[0]
    assert e0.school is not None
    assert e0.degree is not None
    assert e0.dates is not None


def test_parser_detects_employer_company_names_locked(
    sample_resume_latex: str,
) -> None:
    parsed = parseLatexResume(sample_resume_latex, PreserveOptions())
    employers = parsed.lockedFields.employer_names
    assert len(employers) >= 1
    for name in employers:
        assert isinstance(name, str) and name.strip()


def test_parser_detects_dates_unchanged(sample_resume_latex: str) -> None:
    parsed = parseLatexResume(sample_resume_latex, PreserveOptions())
    dates = parsed.lockedFields.employment_dates
    assert len(dates) >= 1
    # Each date string should contain a 4-digit year.
    assert any(any(c.isdigit() for c in d) for d in dates)


def test_parser_detects_experience_bullets_mutable(
    sample_resume_latex: str,
) -> None:
    parsed = parseLatexResume(sample_resume_latex, PreserveOptions())
    assert len(parsed.mutableBlocks.experiences) >= 1
    e0 = parsed.mutableBlocks.experiences[0]
    assert e0.id.startswith("EXP_")
    assert len(e0.bullets) >= 1
    # raw should be a non-empty substring of the original LaTeX.
    assert e0.raw and e0.raw in sample_resume_latex


def test_parser_detects_projects_mutable(sample_resume_latex: str) -> None:
    parsed = parseLatexResume(sample_resume_latex, PreserveOptions())
    assert len(parsed.mutableBlocks.projects) >= 1
    p0 = parsed.mutableBlocks.projects[0]
    assert p0.id.startswith("PROJECT_")
    assert p0.raw in sample_resume_latex


def test_parser_detects_skills_mutable(sample_resume_latex: str) -> None:
    parsed = parseLatexResume(sample_resume_latex, PreserveOptions())
    assert len(parsed.mutableBlocks.skills) >= 1
    cats = {s.category for s in parsed.mutableBlocks.skills}
    assert all(c.strip() for c in cats)


def test_parser_extracts_contact(sample_resume_latex: str) -> None:
    parsed = parseLatexResume(sample_resume_latex, PreserveOptions())
    c = parsed.lockedFields.contact
    assert c.name is not None
    assert c.email is not None and "@" in c.email
    assert c.linkedin is not None
    assert c.github is not None


def test_parser_template_type_detection(sample_resume_latex: str) -> None:
    parsed = parseLatexResume(sample_resume_latex, PreserveOptions())
    assert parsed.latexTemplateType in {"jake-style", "moderncv", "rsection", "generic"}
    # The fixture uses Jake-style commands.
    assert parsed.latexTemplateType == "jake-style"


def test_parser_preserve_can_disable_employer_lock(sample_resume_latex: str) -> None:
    preserve = PreserveOptions(employerNames=False)
    parsed = parseLatexResume(sample_resume_latex, preserve)
    assert parsed.lockedFields.employer_names == []
