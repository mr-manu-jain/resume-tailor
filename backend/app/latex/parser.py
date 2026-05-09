"""Generic LaTeX resume parser.

Targets common templates without hardcoding any candidate, company, or role:

  * Jake Gutierrez resume template (``\\resumeSubheading``,
    ``\\resumeItem``, ``\\resumeProjectHeading``,
    ``\\resumeItemListStart`` / ``\\resumeItemListEnd``,
    ``\\resumeSubHeadingListStart`` / ``\\resumeSubHeadingListEnd``).
  * Templates using ``tabular*`` heading rows for company/date/title/location.
  * Plain ``\\section`` + ``\\begin{itemize}`` resumes.

The parser intentionally extracts *minimal* structure and deliberately
preserves each element's original substring (``raw``) so the placeholder
renderer can do exact, collision-free substitutions later.
"""

from __future__ import annotations

import re
from typing import Iterable

from ..core.exceptions import CouldNotParseSectionsError, InvalidLatexError
from ..core.types import (
    ContactInfo,
    EducationEntry,
    ExperienceEntry,
    LockedFields,
    MutableBlocks,
    ParsedResume,
    PreserveOptions,
    ProjectEntry,
    SkillCategory,
)

# ---------------------------------------------------------------------------
# Low-level brace-aware helpers
# ---------------------------------------------------------------------------


def _skip_ws(text: str, i: int) -> int:
    while i < len(text) and text[i] in " \t\r\n":
        i += 1
    return i


def _read_braced_arg(text: str, i: int) -> tuple[str | None, int]:
    """Read a single ``{...}`` argument starting at index ``i`` (after skipping whitespace).

    Returns (content, end_index_just_after_close_brace) or (None, i) if there
    is no argument here.
    """
    i = _skip_ws(text, i)
    if i >= len(text) or text[i] != "{":
        return None, i
    depth = 0
    start = i + 1
    j = i
    while j < len(text):
        ch = text[j]
        if ch == "\\" and j + 1 < len(text):
            j += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start:j], j + 1
        j += 1
    return None, i  # unbalanced — caller decides


def _read_braced_args(text: str, i: int, n: int) -> tuple[list[str | None], int]:
    args: list[str | None] = []
    pos = i
    for _ in range(n):
        arg, pos = _read_braced_arg(text, pos)
        args.append(arg)
        if arg is None:
            break
    return args, pos


def _strip_inline_latex(value: str) -> str:
    """Best-effort plain-text rendering for a small LaTeX fragment.

    Used only for *display* / *evidence* fields — never for rebuilding LaTeX.
    """
    s = value
    s = re.sub(r"\\href\{[^}]*\}\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\textbf\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\textit\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\emph\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\small\b", "", s)
    s = re.sub(r"\\Large\b", "", s)
    s = re.sub(r"\\Huge\b", "", s)
    s = re.sub(r"\\scshape\b", "", s)
    s = re.sub(r"~", " ", s)
    s = re.sub(r"\$\\mid\$|\$\|\$|\\\|", "|", s)
    s = re.sub(r"\\\\", " ", s)
    s = re.sub(r"\\&", "&", s)
    s = re.sub(r"\\%", "%", s)
    s = re.sub(r"\\_", "_", s)
    s = re.sub(r"\\#", "#", s)
    s = re.sub(r"\\\$", "$", s)
    s = re.sub(r"\\[a-zA-Z]+\*?\s*", " ", s)  # any remaining commands
    s = re.sub(r"[{}]", "", s)
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------------------
# Section splitting
# ---------------------------------------------------------------------------

_SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "summary": ("summary", "profile", "objective", "about", "professional summary"),
    "education": ("education", "academic background"),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "industry experience",
    ),
    "projects": ("projects", "personal projects", "selected projects", "academic projects"),
    "skills": (
        "skills",
        "technical skills",
        "core skills",
        "skills & tools",
        "technologies",
    ),
    "achievements": (
        "achievements",
        "awards",
        "honors",
        "honors & awards",
        "certifications",
        "leadership",
        "involvement",
        "extracurriculars",
    ),
}


def _normalize_section(title: str) -> str:
    t = title.strip().lower()
    for canonical, aliases in _SECTION_ALIASES.items():
        if t in aliases:
            return canonical
    return t  # unknown section — kept verbatim under its lowercased title


_SECTION_RE = re.compile(
    r"\\section\*?\s*\{([^}]+)\}", re.MULTILINE
)


def split_sections(latex: str) -> tuple[str, dict[str, tuple[int, int, str]]]:
    """Return (preamble_or_pre_section_text, {canonical_name: (start, end, raw_title)}).

    ``start`` is the offset of the ``\\section`` command; ``end`` is the offset
    of the next section command or the document end.
    """
    matches = list(_SECTION_RE.finditer(latex))
    sections: dict[str, tuple[int, int, str]] = {}
    if not matches:
        return latex, sections

    pre = latex[: matches[0].start()]
    for idx, m in enumerate(matches):
        start = m.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(latex)
        canonical = _normalize_section(m.group(1))
        # If two sections share a canonical name, keep the longer (richer) one.
        if canonical in sections:
            existing_len = sections[canonical][1] - sections[canonical][0]
            if (end - start) <= existing_len:
                continue
        sections[canonical] = (start, end, m.group(1))
    return pre, sections


# ---------------------------------------------------------------------------
# Contact info
# ---------------------------------------------------------------------------

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(\+?\d[\d\s().\-]{7,}\d)")
_HREF_RE = re.compile(r"\\href\{([^}]+)\}\{([^}]*)\}")
_NAME_RE = re.compile(
    r"\\(?:Huge|LARGE|Large|scshape|name)\s*\{?([^\\}]{2,80})\}?",
)
_BIG_BOLD_NAME_RE = re.compile(
    r"\\textbf\s*\{\\(?:Huge|LARGE|Large|scshape)\s+([^}]+)\}",
)


def parse_contact(latex: str) -> tuple[ContactInfo, str | None]:
    # The "header region" is the text between \begin{document} and the first
    # real \section{...} heading. Splitting on bare \section is unsafe because
    # preambles often reference \section in \titleformat / \renewcommand.
    doc_start = latex.find(r"\begin{document}")
    head_start = doc_start + len(r"\begin{document}") if doc_start >= 0 else 0
    first_section = _SECTION_RE.search(latex, head_start)
    head_end = first_section.start() if first_section else len(latex)
    pre = latex[head_start:head_end]
    name: str | None = None
    for rx in (_BIG_BOLD_NAME_RE, _NAME_RE):
        m = rx.search(pre)
        if m:
            candidate = _strip_inline_latex(m.group(1))
            if candidate and not candidate.lower().startswith(("huge", "large", "scshape")):
                name = candidate
                break
    if not name:
        m = re.search(r"\{\\Huge\s+([^}]+)\}", pre)
        if m:
            name = _strip_inline_latex(m.group(1))

    email_m = _EMAIL_RE.search(pre)
    phone_m = _PHONE_RE.search(pre)
    linkedin: str | None = None
    github: str | None = None
    portfolio: str | None = None
    website: str | None = None
    for href in _HREF_RE.finditer(pre):
        url = href.group(1).strip()
        u_low = url.lower()
        if "linkedin.com" in u_low and not linkedin:
            linkedin = url
        elif "github.com" in u_low and not github:
            github = url
        elif u_low.startswith("mailto:"):
            continue
        elif portfolio is None and (
            u_low.startswith("http://") or u_low.startswith("https://")
        ):
            portfolio = url
        elif website is None:
            website = url

    contact = ContactInfo(
        name=name,
        email=email_m.group(0) if email_m else None,
        phone=phone_m.group(0).strip() if phone_m else None,
        linkedin=linkedin,
        github=github,
        portfolio=portfolio,
        website=website,
    )
    return contact, name


# ---------------------------------------------------------------------------
# Sub-section parsers
# ---------------------------------------------------------------------------


def _iter_command(text: str, command: str) -> Iterable[re.Match[str]]:
    return re.finditer(rf"\\{re.escape(command)}\b", text)


def _block_in_text(latex: str, span_start: int, span_end: int) -> str:
    return latex[span_start:span_end]


def _last_pos_after(body: str, command: str) -> int:
    """Return the position immediately AFTER the last occurrence of ``command``
    in ``body``. If the command is not present, returns ``-1``.
    """
    last = -1
    pos = 0
    cmd = command
    while True:
        idx = body.find(cmd, pos)
        if idx == -1:
            break
        last = idx + len(cmd)
        pos = last
    return last


def parse_education_entries(latex: str, sec_span: tuple[int, int]) -> list[EducationEntry]:
    start, end = sec_span
    body = latex[start:end]
    entries: list[EducationEntry] = []
    for m in _iter_command(body, "resumeSubheading"):
        args, _ = _read_braced_args(body, m.end(), 4)
        a, b, c, d = (args + [None, None, None, None])[:4]
        school = _strip_inline_latex(a or "")
        dates = _strip_inline_latex(b or "")
        degree = _strip_inline_latex(c or "")
        location = _strip_inline_latex(d or "")
        gpa_match = re.search(r"GPA[:\s]*([0-9]\.[0-9]{1,2})", body[m.end() : m.end() + 600], re.I)
        gpa = gpa_match.group(1) if gpa_match else None
        entries.append(
            EducationEntry(
                school=school or None,
                degree=degree or None,
                gpa=gpa,
                dates=dates or None,
                location=location or None,
                raw="",
            )
        )
    return entries


def _extract_resume_items_after(body: str, after_idx: int) -> list[tuple[str, int, int]]:
    """Find ``\\resumeItem{...}`` calls between ``\\resumeItemListStart`` and
    its matching ``\\resumeItemListEnd`` that appears AFTER ``after_idx``.

    Returns list of (text, start_in_body, end_in_body).
    """
    list_start = body.find(r"\resumeItemListStart", after_idx)
    if list_start == -1:
        return []
    list_end = body.find(r"\resumeItemListEnd", list_start)
    if list_end == -1:
        list_end = len(body)
    region = body[list_start:list_end]
    items: list[tuple[str, int, int]] = []
    for m in _iter_command(region, "resumeItem"):
        arg, end = _read_braced_arg(region, m.end())
        if arg is None:
            continue
        abs_start = list_start + m.start()
        abs_end = list_start + end
        items.append((arg, abs_start, abs_end))
    return items


_TECHNOLOGIES_LINE_RE = re.compile(
    r"\\resumeItem\{\s*\\textit\{([^}]*?(?:Tech(?:nologies)?|Stack|Tools)[^}]*)\}\s*\}",
    re.IGNORECASE,
)


def parse_experience_entries(latex: str, sec_span: tuple[int, int]) -> list[ExperienceEntry]:
    start, end = sec_span
    body = latex[start:end]
    entries: list[ExperienceEntry] = []
    matches = list(_iter_command(body, "resumeSubheading"))
    # The last entry's "raw" must STOP at its own closing \resumeItemListEnd
    # so we don't accidentally swallow a trailing
    # \resumeSubHeadingListEnd that belongs to the section, not the entry.
    last_item_end_pos = _last_pos_after(body, r"\resumeItemListEnd")
    for idx, m in enumerate(matches):
        args, args_end = _read_braced_args(body, m.end(), 4)
        a, b, c, d = (args + [None, None, None, None])[:4]
        # Heuristic for arg ordering. Jake's template:
        #   \resumeSubheading{Company}{Date}{Title}{Location}
        # Some templates flip Company/Title; detect by date-shape on arg #2.
        date_like = re.compile(r"(\d{4}|Present|Now|--|–|—)", re.I)
        if a and b and date_like.search(b):
            company, dates, role_title, location = a, b, c, d
        elif a and c and date_like.search(c):
            role_title, company, dates, location = a, b, c, d
        else:
            company, dates, role_title, location = a, b, c, d

        # Bullets between this subheading and the next.
        if idx + 1 < len(matches):
            next_start = matches[idx + 1].start()
        else:
            # Last entry: stop at the position right after the closing
            # \resumeItemListEnd belonging to this entry.
            next_start = last_item_end_pos if last_item_end_pos > args_end else len(body)
        items = _extract_resume_items_after(body[:next_start], args_end)

        # Detect a "Technologies/Stack" line as the first \resumeItem starting
        # with \textit{...Technologies...}.
        tech_line: str | None = None
        bullets: list[str] = []
        for raw_text, _, _ in items:
            tech_match = re.match(
                r"\s*\\textit\s*\{([^}]*?(?:Tech(?:nologies)?|Stack|Tools)[^}]*)\}\s*$",
                raw_text,
                re.IGNORECASE,
            )
            if tech_match and tech_line is None:
                tech_line = _strip_inline_latex(raw_text)
                continue
            bullets.append(_strip_inline_latex(raw_text))

        block_start = m.start()
        block_end = next_start
        entries.append(
            ExperienceEntry(
                id=f"EXP_{idx + 1:03d}",
                company=_strip_inline_latex(company or "") or None,
                role_title=_strip_inline_latex(role_title or "") or None,
                location=_strip_inline_latex(location or "") or None,
                dates=_strip_inline_latex(dates or "") or None,
                technologies_line=tech_line,
                bullets=bullets,
                raw=body[block_start:block_end],
            )
        )
    return entries


def parse_project_entries(latex: str, sec_span: tuple[int, int]) -> list[ProjectEntry]:
    start, end = sec_span
    body = latex[start:end]
    entries: list[ProjectEntry] = []
    matches = list(_iter_command(body, "resumeProjectHeading"))
    if not matches:
        # Fallback: some templates use \resumeSubheading inside Projects too.
        matches = list(_iter_command(body, "resumeSubheading"))
    last_item_end_pos = _last_pos_after(body, r"\resumeItemListEnd")
    for idx, m in enumerate(matches):
        args, args_end = _read_braced_args(body, m.end(), 2)
        heading_arg = args[0] if args else ""
        # Heading typically: \textbf{Name} $|$ \emph{Stack}
        name = None
        stack = None
        if heading_arg:
            name_m = re.search(r"\\textbf\{([^}]+)\}", heading_arg)
            stack_m = re.search(r"\\(?:emph|textit)\{([^}]+)\}", heading_arg)
            if name_m:
                name = _strip_inline_latex(name_m.group(1))
            if stack_m:
                stack = _strip_inline_latex(stack_m.group(1))
            if name is None:
                name = _strip_inline_latex(heading_arg)
        if idx + 1 < len(matches):
            next_start = matches[idx + 1].start()
        else:
            next_start = last_item_end_pos if last_item_end_pos > args_end else len(body)
        items = _extract_resume_items_after(body[:next_start], args_end)
        bullets = [_strip_inline_latex(t) for t, _, _ in items]
        description = " ".join(bullets) if bullets else ""
        entries.append(
            ProjectEntry(
                id=f"PROJECT_{idx + 1:03d}",
                name=name,
                tech_stack=stack,
                description=description,
                bullets=bullets,
                raw=body[m.start():next_start],
            )
        )
    return entries


_SKILL_LINE_RE = re.compile(
    r"\\textbf\{([^}]+)\}\s*\{?\s*[:\-]?\s*([^\\}]*)\}?",
)


def parse_skill_categories(latex: str, sec_span: tuple[int, int]) -> list[SkillCategory]:
    start, end = sec_span
    body = latex[start:end]
    out: list[SkillCategory] = []
    # Pattern A: \textbf{Languages}{: Python, ...}
    for m in re.finditer(r"\\textbf\{([^}]+)\}\s*\{([^}]*)\}", body):
        cat = _strip_inline_latex(m.group(1)).strip(":").strip()
        items_raw = _strip_inline_latex(m.group(2)).lstrip(":").strip()
        items = [s.strip() for s in re.split(r",|;", items_raw) if s.strip()]
        if cat and items:
            out.append(SkillCategory(category=cat, items=items))
    if out:
        return out
    # Pattern B: \item Languages: ...
    for m in re.finditer(r"\\item\s+(.+)", body):
        text = _strip_inline_latex(m.group(1))
        if ":" in text:
            cat, rest = text.split(":", 1)
            items = [s.strip() for s in re.split(r",|;|/|\\u2022", rest) if s.strip()]
            if cat.strip() and items:
                out.append(SkillCategory(category=cat.strip(), items=items))
    if out:
        return out
    # Pattern C: free-form text — single bucket
    text = _strip_inline_latex(body[body.find("}") + 1 :] if "}" in body else body)
    if text:
        items = [s.strip() for s in re.split(r",|;|/|\\u2022", text) if s.strip()]
        if items:
            out.append(SkillCategory(category="Skills", items=items))
    return out


def parse_summary(latex: str, sec_span: tuple[int, int] | None) -> str | None:
    if not sec_span:
        return None
    start, end = sec_span
    body = latex[start:end]
    # Drop the \section{...} command itself
    body_after = body[body.find("}") + 1 :] if "}" in body else body
    text = _strip_inline_latex(body_after)
    text = text.strip()
    return text or None


# ---------------------------------------------------------------------------
# Template detection
# ---------------------------------------------------------------------------


def detect_template_type(latex: str) -> str:
    if r"\resumeSubheading" in latex and r"\resumeItem" in latex:
        return "jake-style"
    if r"\cventry" in latex or r"\moderncv" in latex:
        return "moderncv"
    if r"\begin{rSection}" in latex:
        return "rsection"
    return "generic"


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def parseLatexResume(  # noqa: N802 — public API matches the spec
    latex: str,
    preserve: PreserveOptions | None = None,
) -> ParsedResume:
    if not latex or len(latex.strip()) < 30:
        raise InvalidLatexError("LaTeX input is empty or too short to be a resume.")
    if r"\begin{document}" not in latex:
        raise InvalidLatexError(
            "Could not find \\begin{document} in LaTeX input.",
            details={"hint": "Paste the full .tex source, not a fragment."},
        )

    preserve = preserve or PreserveOptions()
    pre, sections = split_sections(latex)

    if not sections:
        raise CouldNotParseSectionsError(
            "No \\section{...} commands found in the resume.",
            details={"hint": "The parser supports common \\section-based templates."},
        )

    contact, candidate_name = parse_contact(latex)

    edu_span = sections.get("education")
    exp_span = sections.get("experience")
    proj_span = sections.get("projects")
    skills_span = sections.get("skills")
    achievements_span = sections.get("achievements")
    summary_span = sections.get("summary")

    education = (
        parse_education_entries(latex, (edu_span[0], edu_span[1])) if edu_span else []
    )
    experiences = (
        parse_experience_entries(latex, (exp_span[0], exp_span[1])) if exp_span else []
    )
    projects = (
        parse_project_entries(latex, (proj_span[0], proj_span[1])) if proj_span else []
    )
    skills = (
        parse_skill_categories(latex, (skills_span[0], skills_span[1])) if skills_span else []
    )
    summary = parse_summary(latex, (summary_span[0], summary_span[1]) if summary_span else None)

    achievements_raw: str | None = None
    if achievements_span:
        s, e, _ = achievements_span
        achievements_raw = latex[s:e]

    employer_names = [exp.company for exp in experiences if exp.company]
    employment_dates = [exp.dates for exp in experiences if exp.dates]
    locations = [exp.location for exp in experiences if exp.location]

    preamble_end = latex.find(r"\begin{document}")
    preamble = latex[:preamble_end] if preamble_end >= 0 else ""

    section_order = [name for name, _ in sorted(
        ((name, span[0]) for name, span in sections.items()),
        key=lambda kv: kv[1],
    )]

    locked = LockedFields(
        contact=contact,
        education=education,
        employer_names=employer_names if preserve.employerNames else [],
        employment_dates=employment_dates if preserve.employmentDates else [],
        locations=locations,
        achievements_raw=achievements_raw,
        preamble=preamble,
        section_order=section_order,
    )

    mutable = MutableBlocks(
        summary=summary,
        experiences=experiences,
        projects=projects,
        skills=skills,
        profile_or_objective=summary,
    )

    raw_sections: dict[str, str] = {}
    for name, (s, e, _) in sections.items():
        raw_sections[name] = latex[s:e]

    return ParsedResume(
        candidateName=candidate_name,
        sections=raw_sections,
        lockedFields=locked,
        mutableBlocks=mutable,
        latexTemplateType=detect_template_type(latex),
    )


def extractLockedFields(  # noqa: N802
    latex: str, preserve: PreserveOptions | None = None
) -> LockedFields:
    return parseLatexResume(latex, preserve).lockedFields


def extractMutableBlocks(latex: str) -> MutableBlocks:  # noqa: N802
    return parseLatexResume(latex).mutableBlocks
