"""LaTeX + locked-field validation.

Scope (per prompt §19):

  * Locked field integrity (substring match against the rendered output).
  * Basic LaTeX syntax: balanced braces, ``\\begin``/``\\end`` parity,
    ``\\resumeItemListStart`` / ``\\resumeItemListEnd`` parity,
    ``\\resumeSubHeadingListStart`` / ``\\resumeSubHeadingListEnd`` parity.
  * Stray markdown fences or accidental JSON insertion.
  * Dangerous LaTeX commands (``\\write18``, ``\\input``/``\\include`` with
    absolute paths, ``\\openout``, ``\\read``, shell-escape).

The locked-field check is intentionally lenient on whitespace differences.
"""

from __future__ import annotations

import re

from ..core.types import LockedFields, ValidationReport
from .placeholders import collect_locked_field_strings

_DANGEROUS_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("write18", re.compile(r"\\write18\b")),
    ("openout", re.compile(r"\\openout\b")),
    ("read", re.compile(r"\\read\b")),
    ("immediate-write", re.compile(r"\\immediate\s*\\write\b")),
    ("input-absolute", re.compile(r"\\input\s*\{\s*/[^}]*\}")),
    ("include-absolute", re.compile(r"\\include\s*\{\s*/[^}]*\}")),
    ("shellescape-toggle", re.compile(r"\\enable[A-Za-z]*shell")),
)

_MARKDOWN_FENCE_RE = re.compile(r"```[a-zA-Z]*")


def _normalize(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def validateLockedFields(  # noqa: N802
    original_latex: str,
    tailored_latex: str,
    locked: LockedFields,
) -> ValidationReport:
    report = ValidationReport()

    # ---- Locked field substring checks ----
    norm_tailored = _normalize(tailored_latex)
    locked_strings = collect_locked_field_strings(locked)
    missing: list[str] = []
    for value in locked_strings:
        if _normalize(value) not in norm_tailored:
            missing.append(value)
    if missing:
        report.locked_field_changes = missing
        # Each missing locked field knocks 2 points off, floor at 0.
        report.locked_field_integrity = max(0.0, 10.0 - 2.0 * len(missing))

    # ---- Section preservation (presence of section commands) ----
    for section_cmd in re.findall(r"\\section\*?\s*\{[^}]+\}", original_latex):
        if section_cmd not in tailored_latex:
            report.locked_field_changes.append(f"missing section: {section_cmd}")
            report.locked_field_integrity = max(0.0, report.locked_field_integrity - 1.0)

    # ---- Balanced braces ----
    syntax_errors: list[str] = []
    depth = 0
    for ch in tailored_latex:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                syntax_errors.append("Unbalanced closing brace before any opening brace")
                break
    if depth != 0:
        syntax_errors.append(f"Unbalanced braces (depth={depth} at end of document)")

    # ---- begin/end parity ----
    begins = re.findall(r"\\begin\s*\{([^}]+)\}", tailored_latex)
    ends = re.findall(r"\\end\s*\{([^}]+)\}", tailored_latex)
    if sorted(begins) != sorted(ends):
        syntax_errors.append(
            f"\\begin/\\end mismatch: begins={sorted(begins)} ends={sorted(ends)}"
        )

    # ---- resumeItemListStart / End parity ----
    rils = len(re.findall(r"\\resumeItemListStart\b", tailored_latex))
    rile = len(re.findall(r"\\resumeItemListEnd\b", tailored_latex))
    if rils != rile:
        syntax_errors.append(
            f"\\resumeItemListStart/End mismatch (start={rils}, end={rile})"
        )

    # ---- resumeSubHeadingListStart / End parity (if used) ----
    rshls = len(re.findall(r"\\resumeSubHeadingListStart\b", tailored_latex))
    rshle = len(re.findall(r"\\resumeSubHeadingListEnd\b", tailored_latex))
    if rshls != rshle:
        syntax_errors.append(
            f"\\resumeSubHeadingListStart/End mismatch (start={rshls}, end={rshle})"
        )

    # ---- Stray markdown fences / JSON ----
    if _MARKDOWN_FENCE_RE.search(tailored_latex):
        syntax_errors.append("Markdown code fences detected in LaTeX output")
    if re.search(r"^\s*\{[\s\n]*\"variants\"\s*:", tailored_latex, re.MULTILINE):
        syntax_errors.append("Raw JSON detected in LaTeX output")

    if syntax_errors:
        report.latex_syntax_errors = syntax_errors
        report.latex_validity = max(0.0, 10.0 - 2.5 * len(syntax_errors))

    # ---- Dangerous commands ----
    dangerous: list[str] = []
    for label, pattern in _DANGEROUS_PATTERNS:
        if pattern.search(tailored_latex):
            dangerous.append(label)
    report.dangerous_commands = dangerous
    if dangerous:
        report.latex_validity = min(report.latex_validity, 5.0)

    report.accepted = (
        report.locked_field_integrity >= 9.0
        and report.latex_validity >= 9.0
        and not dangerous
    )
    return report


def sanitize_for_compile(latex: str) -> str:
    """Defense-in-depth scrub before sending LaTeX to a compiler.

    Removes obviously dangerous commands while *preserving* legitimate input.
    The patterns intentionally match only the dangerous command + its braced
    argument, never the rest of the line.
    """
    out = latex
    # \write18{...}  (with optional whitespace, balanced braces are unlikely
    # in shell escape payloads — we treat the first {} pair as the argument).
    out = re.sub(r"\\write18\s*\{[^}]*\}", "", out)
    out = re.sub(r"\\openout\s*\d+\s*=?\s*[^\s\\]+", "", out)
    out = re.sub(r"\\immediate\s*\\write\s*\d+\s*\{[^}]*\}", "", out)
    out = re.sub(r"\\input\s*\{\s*/[^}]*\}", "", out)
    out = re.sub(r"\\include\s*\{\s*/[^}]*\}", "", out)
    # Bare \write18 with no braces (rare, but possible).
    out = re.sub(r"\\write18\b", "", out)
    return out
