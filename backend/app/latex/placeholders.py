"""Placeholder strategy + tailored-LaTeX renderer.

Three artifacts are kept for every job (per prompt §5):

  1. ``original_latex``         : the user's exact upload, never modified.
  2. ``template_with_placeholders``: internal-only — used to *visualize* what
     the model is being asked to fill in. Not surfaced to the user.
  3. ``tailored_latex``         : final rendered output. The renderer takes
     the original LaTeX, splices in the generated blocks while preserving
     all locked fields and the LaTeX command style.

The model NEVER receives the full LaTeX document. It receives:

  * the JD profile (extracted upstream),
  * resume evidence (extracted upstream),
  * the ``MutableBlocks`` JSON (this is the *content* of mutable blocks, not
    the LaTeX scaffolding),
  * RAG examples (optional),

and returns structured ``GeneratedVariant`` JSON. This module rebuilds the
LaTeX from that JSON.
"""

from __future__ import annotations

from ..core.constants import TailoringMode
from ..core.types import (
    ExperienceEntry,
    GeneratedExperience,
    GeneratedProject,
    GeneratedSkill,
    GeneratedVariant,
    LockedFields,
    ParsedResume,
    ProjectEntry,
)
from .escape import escape_latex_inline, escape_latex_text

# ---------------------------------------------------------------------------
# Placeholder markers
# ---------------------------------------------------------------------------


def _summary_marker() -> str:
    return "%%__SUMMARY_BLOCK__%%"


def _skills_marker() -> str:
    return "%%__SKILLS_BLOCK__%%"


def _experience_marker(exp_id: str) -> str:
    return f"%%__{exp_id}_BLOCK__%%"


def _project_marker(proj_id: str) -> str:
    return f"%%__{proj_id}_BLOCK__%%"


# ---------------------------------------------------------------------------
# Template builder (debug / inspection only)
# ---------------------------------------------------------------------------


def createPlaceholderTemplate(  # noqa: N802 — public API matches spec
    latex: str,
    parsed: ParsedResume,
) -> tuple[str, dict[str, str]]:
    """Return ``(template_with_placeholders, placeholder_map)``.

    The template replaces each mutable block's exact ``raw`` substring with
    its placeholder marker. The map is ``{marker: original_raw}`` for debug.
    """
    placeholder_map: dict[str, str] = {}

    template = latex

    # Experiences (whole subheading + bullets block)
    for exp in parsed.mutableBlocks.experiences:
        if not exp.raw:
            continue
        marker = _experience_marker(exp.id)
        if exp.raw in template:
            template = template.replace(exp.raw, marker, 1)
            placeholder_map[marker] = exp.raw

    # Projects
    for proj in parsed.mutableBlocks.projects:
        if not proj.raw:
            continue
        marker = _project_marker(proj.id)
        if proj.raw in template:
            template = template.replace(proj.raw, marker, 1)
            placeholder_map[marker] = proj.raw

    # Skills section body
    skills_body = parsed.sections.get("skills")
    if skills_body:
        marker = _skills_marker()
        if skills_body in template:
            template = template.replace(skills_body, _skills_section_with_placeholder(marker), 1)
            placeholder_map[marker] = skills_body

    # Summary section body
    summary_body = parsed.sections.get("summary") or parsed.sections.get(
        "profile"
    ) or parsed.sections.get("objective")
    if summary_body:
        marker = _summary_marker()
        if summary_body in template:
            template = template.replace(
                summary_body, _summary_section_with_placeholder(summary_body, marker), 1
            )
            placeholder_map[marker] = summary_body

    return template, placeholder_map


def _summary_section_with_placeholder(summary_body: str, marker: str) -> str:
    # Keep \section{Summary} on its own line, then drop the marker.
    sec_end = summary_body.find("}")
    if sec_end < 0:
        return marker
    return summary_body[: sec_end + 1] + "\n" + marker + "\n"


def _skills_section_with_placeholder(marker: str) -> str:
    return r"\section{Skills}" + "\n" + marker + "\n"


# ---------------------------------------------------------------------------
# Final tailored-LaTeX renderer
# ---------------------------------------------------------------------------


def renderTailoredLatex(  # noqa: N802 — public API matches spec
    original_latex: str,
    parsed: ParsedResume,
    selected: GeneratedVariant,
    mode: TailoringMode,
) -> str:
    """Splice ``selected`` (the chosen variant) into ``original_latex``.

    Preserves:
      * preamble, packages, custom commands
      * section order & section names
      * contact & education sections (untouched)
      * employer names, employment dates, locations (re-emitted from
        ``parsed.lockedFields`` rather than from the LLM)
      * achievements (untouched)

    Rewrites only the experience entries' (title? + tech line + bullets),
    project entries, skills section, summary section.
    """
    locked = parsed.lockedFields
    mutable = parsed.mutableBlocks
    out = original_latex

    # --- Experiences -----------------------------------------------------
    by_exp_id = {e.id: e for e in selected.experience}
    for exp in mutable.experiences:
        new_exp = by_exp_id.get(exp.id)
        if not new_exp or not exp.raw:
            continue
        rebuilt = _render_experience_block(exp, new_exp, mode)
        if exp.raw in out:
            out = out.replace(exp.raw, rebuilt, 1)

    # --- Projects --------------------------------------------------------
    by_proj_id = {p.id: p for p in selected.projects}
    for proj in mutable.projects:
        new_proj = by_proj_id.get(proj.id)
        if not new_proj or not proj.raw:
            continue
        rebuilt = _render_project_block(proj, new_proj)
        if proj.raw in out:
            out = out.replace(proj.raw, rebuilt, 1)

    # --- Skills ----------------------------------------------------------
    skills_body = parsed.sections.get("skills")
    if skills_body and selected.skills:
        rebuilt_skills = _render_skills_block(skills_body, selected.skills)
        out = out.replace(skills_body, rebuilt_skills, 1)

    # --- Summary ---------------------------------------------------------
    summary_body = (
        parsed.sections.get("summary")
        or parsed.sections.get("profile")
        or parsed.sections.get("objective")
    )
    if summary_body and selected.summary:
        rebuilt_summary = _render_summary_block(summary_body, selected.summary)
        out = out.replace(summary_body, rebuilt_summary, 1)

    return out


# ---------------------------------------------------------------------------
# Block builders
# ---------------------------------------------------------------------------


def _safe_title(original: str | None, proposed: str | None, mode: TailoringMode) -> str:
    """Decide which title to use.

    * Truthful mode: keep the original title unless ``proposed`` is a small
      truthful refinement of it (e.g. adds a qualifier).
    * Synthetic mode: use ``proposed`` if provided.
    """
    if not proposed:
        return original or ""
    if mode == "synthetic_ats_test":
        return proposed
    # truthful: only accept if original is a strict substring (case-insensitive)
    # OR if both share a meaningful word and proposed is short.
    if original and (original.lower() in proposed.lower()):
        return proposed
    if original:
        orig_words = set(w.lower() for w in original.split() if len(w) > 2)
        prop_words = set(w.lower() for w in proposed.split() if len(w) > 2)
        if orig_words and (orig_words & prop_words):
            # share at least one meaningful word — accept refinement
            return proposed
        return original
    return proposed


def _render_experience_block(
    original: ExperienceEntry,
    generated: GeneratedExperience,
    mode: TailoringMode,
) -> str:
    company = original.company or ""
    dates = original.dates or ""
    location = original.location or ""
    title = _safe_title(original.role_title, generated.new_title, mode)

    parts: list[str] = []
    parts.append(
        r"\resumeSubheading"
        f"{{{escape_latex_inline(company)}}}"
        f"{{{escape_latex_inline(dates)}}}"
        f"{{{escape_latex_inline(title)}}}"
        f"{{{escape_latex_inline(location)}}}"
    )
    parts.append(r"\resumeItemListStart")
    if generated.technologies_line:
        parts.append(
            r"  \resumeItem{\textit{"
            + escape_latex_text(generated.technologies_line)
            + r"}}"
        )
    for bullet in generated.bullets:
        b = escape_latex_text(bullet).strip()
        if not b:
            continue
        parts.append(r"  \resumeItem{" + b + r"}")
    parts.append(r"\resumeItemListEnd")
    return "\n".join(parts) + "\n"


def _render_project_block(
    original: ProjectEntry,
    generated: GeneratedProject,
) -> str:
    name = generated.name or original.name or ""
    stack = generated.tech_stack or original.tech_stack or ""
    parts: list[str] = []
    heading_inner = (
        r"\textbf{" + escape_latex_inline(name) + r"} $|$ "
        r"\emph{" + escape_latex_inline(stack) + r"}"
    )
    parts.append(r"\resumeProjectHeading{" + heading_inner + r"}{}")
    parts.append(r"\resumeItemListStart")
    description = (generated.description or "").strip()
    if description:
        parts.append(r"  \resumeItem{" + escape_latex_text(description) + r"}")
    parts.append(r"\resumeItemListEnd")
    return "\n".join(parts) + "\n"


def _render_skills_block(original_body: str, skills: list[GeneratedSkill]) -> str:
    """Replace the whole skills section body. Preserves the
    ``\\section{Skills}`` (or whatever section name was used) and emits
    a Jake-style ``\\begin{itemize}...\\end{itemize}`` block for portability.
    """
    sec_end = original_body.find("}")
    section_header = original_body[: sec_end + 1] if sec_end >= 0 else r"\section{Skills}"
    lines: list[str] = [
        section_header,
        r" \begin{itemize}[leftmargin=0.15in, label={}]",
        r"    \small{\item{",
    ]
    for s in skills:
        cat = escape_latex_inline(s.category)
        items = ", ".join(escape_latex_text(it) for it in s.items if it)
        if items:
            lines.append(r"     \textbf{" + cat + r"}{: " + items + r"} \\")
    lines.append(r"    }}")
    lines.append(r" \end{itemize}")
    return "\n".join(lines) + "\n"


def _render_summary_block(original_body: str, summary_text: str) -> str:
    sec_end = original_body.find("}")
    section_header = original_body[: sec_end + 1] if sec_end >= 0 else r"\section{Summary}"
    body = escape_latex_text(summary_text)
    return section_header + "\n" + r"\small{" + body + r"}" + "\n"


# ---------------------------------------------------------------------------
# Validation helper used by the validator module
# ---------------------------------------------------------------------------


def collect_locked_field_strings(locked: LockedFields) -> list[str]:
    """Flatten locked fields to a list of strings that *must still appear*
    verbatim in the rendered LaTeX (substring match).
    """
    out: list[str] = []
    c = locked.contact
    for v in (c.name, c.email, c.phone, c.linkedin, c.github, c.portfolio, c.website):
        if v:
            out.append(v)
    for ed in locked.education:
        for v in (ed.school, ed.degree, ed.gpa, ed.dates, ed.location):
            if v:
                out.append(v)
    out.extend(locked.employer_names)
    out.extend(locked.employment_dates)
    return [v for v in out if v and v.strip()]
