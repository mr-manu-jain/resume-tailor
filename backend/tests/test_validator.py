"""Tests for locked-field + LaTeX-syntax validation."""

from __future__ import annotations

from app.core.types import PreserveOptions
from app.latex.parser import parseLatexResume
from app.latex.validator import sanitize_for_compile, validateLockedFields


def test_locked_fields_pass_when_unchanged(sample_resume_latex: str) -> None:
    parsed = parseLatexResume(sample_resume_latex, PreserveOptions())
    report = validateLockedFields(
        sample_resume_latex, sample_resume_latex, parsed.lockedFields
    )
    assert report.locked_field_integrity == 10.0
    assert report.latex_validity == 10.0
    assert report.accepted is True


def test_locked_fields_fail_when_email_changed(sample_resume_latex: str) -> None:
    parsed = parseLatexResume(sample_resume_latex, PreserveOptions())
    tampered = sample_resume_latex.replace(
        parsed.lockedFields.contact.email or "",
        "different@example.com",
    )
    report = validateLockedFields(
        sample_resume_latex, tampered, parsed.lockedFields
    )
    assert report.locked_field_integrity < 10.0
    assert report.accepted is False
    assert any(
        "@" in change for change in report.locked_field_changes
    )


def test_dangerous_commands_detected() -> None:
    parsed_locked = type(
        "L",
        (),
        {
            "contact": type(
                "C",
                (),
                {
                    "name": None,
                    "email": None,
                    "phone": None,
                    "linkedin": None,
                    "github": None,
                    "portfolio": None,
                    "website": None,
                },
            )(),
            "education": [],
            "employer_names": [],
            "employment_dates": [],
            "locations": [],
            "achievements_raw": None,
            "preamble": "",
            "section_order": [],
        },
    )()
    bad = (
        r"\documentclass{article}\begin{document}\write18{rm -rf /}\end{document}"
    )
    report = validateLockedFields(bad, bad, parsed_locked)
    assert "write18" in report.dangerous_commands
    assert report.latex_validity <= 5.0


def test_unbalanced_braces_detected(sample_resume_latex: str) -> None:
    parsed = parseLatexResume(sample_resume_latex, PreserveOptions())
    tampered = sample_resume_latex + "{extra"
    report = validateLockedFields(
        sample_resume_latex, tampered, parsed.lockedFields
    )
    assert any("Unbalanced" in e for e in report.latex_syntax_errors)


def test_sanitize_for_compile_removes_write18() -> None:
    raw = r"hello \write18{rm -rf /} world"
    cleaned = sanitize_for_compile(raw)
    assert "write18" not in cleaned
    assert "hello" in cleaned and "world" in cleaned
