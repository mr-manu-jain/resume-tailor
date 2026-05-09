"""Project-wide constants."""

from __future__ import annotations

from typing import Literal

TailoringMode = Literal["truthful", "synthetic_ats_test"]
TransformationLevel = Literal["same_role", "adjacent_role", "full_domain_shift"]
ApplicationStatus = Literal[
    "Applied", "Screening", "Interview", "Assessment", "Offer", "Rejected", "Withdrawn"
]

ALL_STATUSES: tuple[ApplicationStatus, ...] = (
    "Applied",
    "Screening",
    "Interview",
    "Assessment",
    "Offer",
    "Rejected",
    "Withdrawn",
)

ACTIVE_STATUSES: tuple[ApplicationStatus, ...] = (
    "Applied",
    "Screening",
    "Interview",
    "Assessment",
)
CLOSED_STATUSES: tuple[ApplicationStatus, ...] = ("Rejected", "Withdrawn")

# Acceptance thresholds (see prompt §20).
MIN_FINAL_SCORE = 8.8
MIN_LATEX_VALIDITY = 10.0
MIN_LOCKED_FIELD_INTEGRITY = 10.0
MIN_ONE_PAGE_FIT = 9.0
MAX_OVERCLAIM_RISK = 3.0

# Sensible upper bounds on user input. Defends against pathological inputs.
MAX_LATEX_BYTES = 1_500_000  # ~1.5 MB
MAX_JD_CHARS = 60_000

# Default file naming fallbacks (no candidate-/company-/role-specific values).
DEFAULT_CANDIDATE = "Candidate"
DEFAULT_COMPANY = "TargetCompany"
DEFAULT_ROLE = "TargetRole"
