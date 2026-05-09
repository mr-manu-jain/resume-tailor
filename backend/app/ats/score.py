"""ATS-style quality scoring.

Combines the LLM judge's qualitative scores with deterministic textual checks
performed against the rendered PDF text (or, when no compiler is available,
against the tailored LaTeX with commands stripped).

All scoring is generic — no candidate, company, role, or industry-specific
heuristics are hardcoded.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..core.constants import TailoringMode
from ..core.types import (
    JDProfile,
    QualityReport,
    ResumeEvidence,
    VariantJudgeResult,
    VariantScore,
)


_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9+/#.\-]*")


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _phrase_hit(needle: str, haystack: str) -> bool:
    if not needle:
        return False
    return _normalize(needle) in haystack


@dataclass
class _KeywordCounts:
    required_hits: list[str]
    required_missing: list[str]
    preferred_hits: list[str]
    preferred_missing: list[str]
    technical_hits: list[str]
    business_hits: list[str]
    customer_facing_hits: list[str]
    ats_hits: list[str]
    ats_missing: list[str]
    exact_phrase_hits: list[str]


def _count_keywords(jd: JDProfile, document_text: str) -> _KeywordCounts:
    norm_doc = _normalize(document_text)

    def split_hits(keywords: list[str]) -> tuple[list[str], list[str]]:
        hits: list[str] = []
        missing: list[str] = []
        for kw in keywords:
            kw = kw.strip()
            if not kw:
                continue
            if _phrase_hit(kw, norm_doc):
                hits.append(kw)
            else:
                missing.append(kw)
        return hits, missing

    req_hits, req_missing = split_hits(jd.required_skills)
    pref_hits, pref_missing = split_hits(jd.preferred_skills)
    tech_hits, _ = split_hits(jd.technical_keywords)
    biz_hits, _ = split_hits(jd.business_keywords)
    cust_hits, _ = split_hits(jd.customer_facing_keywords)
    ats_hits, ats_missing = split_hits(jd.ats_keywords)
    exact_hits, _ = split_hits(jd.exact_phrases)

    return _KeywordCounts(
        required_hits=req_hits,
        required_missing=req_missing,
        preferred_hits=pref_hits,
        preferred_missing=pref_missing,
        technical_hits=tech_hits,
        business_hits=biz_hits,
        customer_facing_hits=cust_hits,
        ats_hits=ats_hits,
        ats_missing=ats_missing,
        exact_phrase_hits=exact_hits,
    )


def _coverage(hits: int, total: int) -> float:
    if total == 0:
        return 10.0
    return round(10.0 * hits / total, 2)


def _seniority_realism_warnings(
    document_text: str,
    evidence: ResumeEvidence,
    jd: JDProfile,
    mode: TailoringMode,
) -> tuple[float, list[str]]:
    """Return (overclaim_risk_0_10, warnings)."""
    warnings: list[str] = []
    risk = 0.0
    norm = _normalize(document_text)

    inflated_phrases = (
        "led global",
        "directed company",
        "vp of",
        "executive sponsor",
        "principal architect",
        "managed $",
        "fortune 500 strategy",
        "transformed entire",
        "across 40 countries",
        "p&l ownership",
        "100m revenue",
        "ipo readiness",
    )
    for phrase in inflated_phrases:
        if phrase in norm:
            risk += 1.5
            warnings.append(f"Possibly inflated phrase detected: '{phrase}'")

    yoe = evidence.years_experience or 0.0
    if mode == "synthetic_ats_test":
        # Hard cap on seniority claims for early-career profiles.
        if yoe < 2 and any(t in norm for t in (" senior ", " staff ", " principal ", " director ")):
            risk += 2.0
            warnings.append(
                "Senior/Staff/Principal/Director language with <2yr experience"
            )
        if yoe < 5 and any(t in norm for t in (" vp ", " head of ", " chief ")):
            risk += 3.0
            warnings.append("Executive-level language with <5yr experience")

    # Truthful mode: any unsupported JD keyword used is a warning.
    if mode == "truthful":
        for kw in evidence.unsupported_jd_keywords:
            if _phrase_hit(kw, norm):
                risk += 0.8
                warnings.append(
                    f"Unsupported JD keyword used in truthful mode: '{kw}'"
                )

    # Cap risk at 10.
    risk = max(0.0, min(10.0, risk))
    return risk, warnings


def _readability_score(document_text: str) -> float:
    """Heuristic recruiter-readability score in [0, 10]."""
    norm = _normalize(document_text)
    if not norm:
        return 0.0
    bullets = len(re.findall(r"\\resumeitem\b|^[-*]\s", norm, re.MULTILINE))
    lines = [ln for ln in document_text.splitlines() if ln.strip()]
    avg_line_len = sum(len(ln) for ln in lines) / max(1, len(lines))

    score = 8.0
    if avg_line_len > 220:
        score -= 1.5
    if avg_line_len < 30 and bullets == 0:
        score -= 1.0

    keyword_stuffing = re.findall(r"(\b[a-z][a-z+./#-]{2,}\b)\s*[,;|]\s*\1", norm)
    if keyword_stuffing:
        score -= 1.5
    return max(0.0, min(10.0, score))


def _one_page_score(page_count: int) -> float:
    if page_count <= 1:
        return 10.0
    if page_count == 2:
        return 6.0
    return max(0.0, 10.0 - 3.0 * page_count)


def _strip_latex_commands(latex: str) -> str:
    """Best-effort plain-text view of the rendered LaTeX (no compiler needed)."""
    s = latex
    s = re.sub(r"\\href\{[^}]*\}\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\(?:textbf|textit|emph|small|Large|Huge)\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\resumeItem\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\resumeSubItem\{([^}]*)\}\{([^}]*)\}", r"\1 \2", s)
    s = re.sub(r"\\resumeSubheading\{([^}]*)\}\{([^}]*)\}\{([^}]*)\}\{([^}]*)\}",
               r"\1 \2 \3 \4", s)
    s = re.sub(r"\\resumeProjectHeading\{([^}]*)\}\{([^}]*)\}", r"\1 \2", s)
    s = re.sub(r"\\section\*?\{([^}]+)\}", r"\1", s)
    s = re.sub(r"\\[a-zA-Z]+\*?\s*", " ", s)
    s = re.sub(r"[{}]", " ", s)
    s = re.sub(r"~", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def compute_quality_report(
    *,
    jd: JDProfile,
    evidence: ResumeEvidence,
    judge: VariantJudgeResult | None,
    selected_variant_id: str | None,
    tailored_latex: str,
    pdf_text: str | None,
    page_count: int,
    compile_status: str,
    locked_field_integrity: float,
    latex_validity: float,
    mode: TailoringMode,
    extra_warnings: list[str] | None = None,
    extra_errors: list[str] | None = None,
) -> QualityReport:
    text_for_scoring = pdf_text or _strip_latex_commands(tailored_latex)
    counts = _count_keywords(jd, text_for_scoring)

    required_total = len(jd.required_skills)
    preferred_total = len(jd.preferred_skills)
    ats_total = len(jd.ats_keywords)

    ats_keyword_coverage = _coverage(
        len(counts.required_hits) + len(counts.ats_hits),
        max(1, required_total + ats_total),
    )
    jd_alignment = _coverage(
        len(counts.required_hits)
        + len(counts.preferred_hits)
        + len(counts.technical_hits)
        + len(counts.business_hits)
        + len(counts.customer_facing_hits)
        + len(counts.exact_phrase_hits),
        max(
            1,
            required_total
            + preferred_total
            + len(jd.technical_keywords)
            + len(jd.business_keywords)
            + len(jd.customer_facing_keywords)
            + len(jd.exact_phrases),
        ),
    )

    overclaim_risk, realism_warnings = _seniority_realism_warnings(
        text_for_scoring, evidence, jd, mode
    )
    realism = max(0.0, 10.0 - overclaim_risk)

    one_page = _one_page_score(max(1, page_count))
    readability = _readability_score(tailored_latex)

    # Pull seniority fit from the judge if available; otherwise derive a
    # conservative estimate.
    judge_score: VariantScore | None = None
    if judge and selected_variant_id:
        for s in judge.scores:
            if s.variant_id == selected_variant_id:
                judge_score = s
                break

    seniority_fit = judge_score.seniority_fit if judge_score else 8.0

    # Final score: weighted combination, then clamp to [0, 10].
    final = (
        0.22 * ats_keyword_coverage
        + 0.18 * jd_alignment
        + 0.14 * realism
        + 0.10 * seniority_fit
        + 0.10 * latex_validity
        + 0.10 * one_page
        + 0.06 * locked_field_integrity
        + 0.05 * readability
        + 0.05 * (10.0 - overclaim_risk)
    )
    final = round(max(0.0, min(10.0, final)), 2)

    included = sorted(set(
        counts.required_hits
        + counts.preferred_hits
        + counts.technical_hits
        + counts.business_hits
        + counts.customer_facing_hits
        + counts.ats_hits
    ))
    missing = sorted(set(counts.required_missing + counts.ats_missing))

    warnings: list[str] = list(realism_warnings)
    if compile_status == "skipped":
        warnings.append(
            "PDF compilation skipped (no LaTeX engine installed). "
            "PDF-dependent metrics use the rendered LaTeX only."
        )
    elif compile_status == "failed":
        warnings.append("PDF compilation failed; review .tex output.")
    if extra_warnings:
        warnings.extend(extra_warnings)

    errors: list[str] = []
    if extra_errors:
        errors.extend(extra_errors)

    return QualityReport(
        atsKeywordCoverage=ats_keyword_coverage,
        jdAlignment=jd_alignment,
        realism=realism,
        seniorityFit=seniority_fit,
        latexValidity=latex_validity,
        onePageFit=one_page,
        lockedFieldIntegrity=locked_field_integrity,
        recruiterReadability=readability,
        overclaimRisk=overclaim_risk,
        finalScore=final,
        pageCount=max(1, page_count),
        compileStatus=compile_status,  # type: ignore[arg-type]
        missingKeywords=missing,
        includedKeywords=included,
        warnings=warnings,
        errors=errors,
    )
