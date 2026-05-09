"""Tests for the dynamic filename builder."""

from __future__ import annotations

from app.latex.filename import build_filename_base


def test_uses_job_id_when_present() -> None:
    name = build_filename_base(
        candidate_name="Some Candidate",
        company_name="Some Co",
        job_id="REQ-12345",
        role_name="Some Role",
    )
    assert name == "Some_Candidate_Some_Co_REQ-12345"


def test_uses_role_when_no_job_id() -> None:
    name = build_filename_base(
        candidate_name="Some Candidate",
        company_name="Some Co",
        job_id=None,
        role_name="Backend Engineer",
    )
    assert name == "Some_Candidate_Some_Co_Backend_Engineer"


def test_falls_back_to_generic_placeholders() -> None:
    name = build_filename_base(
        candidate_name=None,
        company_name=None,
        job_id=None,
        role_name=None,
    )
    assert name == "Candidate_TargetCompany_TargetRole"


def test_unsafe_characters_are_replaced() -> None:
    name = build_filename_base(
        candidate_name="A. Person/With:Punct",
        company_name="Some & Co",
        job_id=None,
        role_name="Title (Senior)",
    )
    assert "/" not in name and ":" not in name and "&" not in name
    assert "(" not in name and ")" not in name
