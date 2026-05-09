"""Deterministic mock LLM client.

Used when no provider API key is configured, OR as a fallback when the real
provider call fails. The mock is intentionally generic — it never returns
a hardcoded candidate, company, role, or keyword set. Everything it produces
is derived from the inputs that were passed in the user prompt.

The dispatch key is the requested Pydantic schema name. Each handler reads
the structured context blocks the prompt templates embed (e.g. ``Job
description:``, ``Parsed resume:``, ``JD extraction:``) and produces a
schema-conformant response.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any, TypeVar

from pydantic import BaseModel

from ..core.constants import TailoringMode, TransformationLevel
from ..core.types import (
    GeneratedExperience,
    GeneratedProject,
    GeneratedSkill,
    GeneratedVariant,
    GeneratedVariantsBundle,
    JDProfile,
    RAGQueries,
    RepairResult,
    ResumeEvidence,
    VariantJudgeResult,
    VariantScore,
)

T = TypeVar("T", bound=BaseModel)


# ---------------------------------------------------------------------------
# Lightweight section / context extractors
# ---------------------------------------------------------------------------

_LABEL_RE = re.compile(
    r"^(?P<label>[A-Z][A-Za-z _-]+):\s*$", re.MULTILINE
)


def _extract_section(prompt: str, label: str) -> str:
    """Pull the body of a labelled section from the user prompt.

    The prompt templates use the convention::

        Some Label:
        ...content lines...

        Next Label:
        ...

    Returns the text between ``label:`` (case-insensitive) and the next label
    line OR end of prompt.
    """
    pattern = re.compile(
        rf"(?:^|\n){re.escape(label)}\s*:\s*\n", re.IGNORECASE
    )
    m = pattern.search(prompt)
    if not m:
        return ""
    start = m.end()
    rest = prompt[start:]
    next_m = _LABEL_RE.search(rest)
    end = next_m.start() if next_m else len(rest)
    return rest[:end].strip()


def _try_load_json(text: str) -> Any | None:
    if not text:
        return None
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    if cleaned.startswith(("{", "[")):
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            pass
    # Try to find the largest JSON object substring.
    for opener, closer in (("{", "}"), ("[", "]")):
        if opener in cleaned and closer in cleaned:
            try:
                return json.loads(cleaned[cleaned.index(opener) : cleaned.rindex(closer) + 1])
            except json.JSONDecodeError:
                continue
    return None


_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9+/#.\-]*")
_PHRASE_RE = re.compile(r"\b([A-Z][A-Za-z0-9]+(?:\s+[A-Z][A-Za-z0-9]+){0,3})\b")
_BULLET_RE = re.compile(r"^[\s\u2022•\-\*]+\s*(.+)$", re.MULTILINE)

_STOPWORDS = {
    "the", "and", "with", "for", "you", "your", "our", "are", "have",
    "this", "that", "will", "from", "into", "across", "their", "them",
    "they", "all", "any", "but", "not", "use", "using", "used", "able",
    "team", "teams", "work", "working", "ability", "experience",
    "candidate", "candidates", "responsibilities", "responsibility",
    "qualifications", "preferred", "required", "must", "should", "what",
    "who", "where", "when", "why", "how", "role", "position", "job",
    "we", "us", "is", "to", "of", "in", "on", "as", "or", "be", "by",
    "at", "an", "a", "if", "do", "does", "than", "then", "than",
    "etc", "etc.", "including", "include", "includes", "such",
    # Common JD/section labels — must not be treated as keywords.
    "title", "company", "employer", "organization", "location", "salary",
    "department", "type", "level", "about", "overview", "summary",
    "responsibilities", "requirements", "preferred", "qualifications",
    "benefits", "perks", "what", "who", "you", "you'll", "we'll",
    "year", "years", "yrs", "you", "us", "them",
    "valued", "value", "values",
}

# Lightweight lexicon used to surface obvious skill terms in the JD even when
# they are written in lowercase. Helps the mock produce sensible output for
# demos. NEVER role-/company-specific.
_SKILL_LEXICON = {
    # languages
    "python", "javascript", "typescript", "java", "c++", "c#", "go", "rust",
    "ruby", "php", "swift", "kotlin", "r", "matlab", "scala",
    # data / db
    "sql", "nosql", "postgresql", "postgres", "mysql", "mongodb", "redis",
    "snowflake", "bigquery", "redshift", "spark", "hadoop", "kafka",
    # web / frameworks
    "react", "next.js", "node.js", "django", "flask", "fastapi", "spring",
    "rails", "express", "graphql", "rest",
    # cloud / devops
    "aws", "gcp", "azure", "docker", "kubernetes", "terraform", "ansible",
    "jenkins", "ci/cd", "git", "github",
    # bi / analytics
    "tableau", "looker", "power bi", "powerbi", "excel", "google sheets",
    "dashboards", "kpi", "kpis", "etl", "elt",
    # ai / ml
    "ml", "ai", "llm", "rag", "tensorflow", "pytorch", "scikit-learn", "pandas",
    "numpy", "embeddings", "vector",
    # ops / supply chain / business
    "procurement", "fulfillment", "inventory", "logistics", "vendor",
    "vendors", "operations", "supply chain", "forecasting", "reporting",
    "stakeholders", "stakeholder", "compliance",
    # erp
    "sap", "netsuite", "oracle", "workday", "salesforce",
    # general
    "agile", "scrum",
}


def _extract_keywords(text: str, k: int = 25) -> list[str]:
    if not text:
        return []

    norm_lower = text.lower()
    counts: Counter = Counter()

    # Pass 1 — known multi-word and single-word skills from the lexicon.
    for term in _SKILL_LEXICON:
        if term in norm_lower:
            counts[term] += 4

    # Pass 2 — capitalized tokens, but discount JD label words and tokens that
    # appear at line-start immediately followed by ':' (those are headings).
    label_tokens = _label_tokens(text)
    for t in _TOKEN_RE.findall(text):
        if len(t) <= 2:
            continue
        low = t.lower()
        if low in _STOPWORDS:
            continue
        if low in label_tokens:
            continue
        weight = 2 if t[0].isupper() else 1
        counts[low] += weight

    common = [w for w, _ in counts.most_common(k * 2)]
    seen: set[str] = set()
    result: list[str] = []
    for w in common:
        key = w.lower()
        if key in seen:
            continue
        seen.add(key)
        # Prefer the casing that appears most often in the source text.
        result.append(_pretty_case(w, text))
        if len(result) >= k:
            break
    return result


def _label_tokens(text: str) -> set[str]:
    """Return tokens that appear at the start of a line followed by ``:``.

    These are JD section labels (e.g. ``Title:``, ``Company:``, ``Job ID:``)
    and should never be surfaced as keywords.
    """
    out: set[str] = set()
    for m in re.finditer(r"^\s*([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)?)\s*:", text, re.MULTILINE):
        for w in m.group(1).split():
            out.add(w.lower())
    return out


def _pretty_case(word: str, source_text: str) -> str:
    """Return a sensible display casing for ``word`` based on how it appears
    in the source. Prefers the longest matching surface form.
    """
    pattern = re.compile(rf"\b{re.escape(word)}\b", re.IGNORECASE)
    matches = pattern.findall(source_text)
    if not matches:
        return word
    # Pick the most common casing.
    counts = Counter(matches)
    return counts.most_common(1)[0][0]


def _extract_phrases(text: str, k: int = 8) -> list[str]:
    if not text:
        return []
    phrases = [m.group(1).strip() for m in _PHRASE_RE.finditer(text)]
    counts = Counter(p for p in phrases if 2 <= len(p) <= 60)
    return [p for p, _ in counts.most_common(k)]


def _extract_bullets(text: str, max_n: int = 8) -> list[str]:
    if not text:
        return []
    bullets = [m.group(1).strip().rstrip(".") for m in _BULLET_RE.finditer(text)]
    if not bullets:
        return [s.strip().rstrip(".") for s in re.split(r"(?<=[.!?])\s+", text)[:max_n] if s.strip()]
    return bullets[:max_n]


def _extract_role_name(text: str, fallback: str = "Unknown Role") -> str:
    m = re.search(r"(?:Job\s+Title|Title|Position|Role)\s*[:\-]\s*([^\n]{2,80})", text, re.I)
    if m:
        return m.group(1).strip().rstrip(",.:;")
    # Heuristic: first short capitalized phrase from the JD.
    for phrase in _extract_phrases(text, k=10):
        if 1 < len(phrase.split()) <= 5:
            return phrase
    return fallback


def _extract_company(text: str, fallback: str | None = None) -> str | None:
    m = re.search(r"(?:Company|Employer|Organization)\s*[:\-]\s*([^\n]{2,80})", text, re.I)
    if m:
        return m.group(1).strip().rstrip(",.:;")
    return fallback


def _extract_job_id(text: str) -> str | None:
    m = re.search(
        r"(?:Job\s*ID|Requisition|Req\.?\s*ID|Posting\s*ID)\s*[:#\-]?\s*([A-Z0-9_\-]{3,20})",
        text,
        re.I,
    )
    return m.group(1) if m else None


def _token_set(text: str) -> set[str]:
    return {t.lower() for t in _TOKEN_RE.findall(text or "")}


def _looks_like_id(value: str) -> bool:
    """True for tokens that look like a job ID or requisition number."""
    v = value.strip()
    if not v:
        return True
    return bool(re.fullmatch(r"[A-Z0-9]+-?\d{2,}", v))


def _detect_seniority(text: str) -> str:
    low = text.lower()
    if any(w in low for w in (" intern ", "internship", " co-op ")):
        return "intern"
    if any(w in low for w in ("new grad", "new graduate", "entry-level", "entry level")):
        return "new_grad"
    if any(w in low for w in ("senior ", "staff ", "principal ", "lead ")):
        return "senior"
    if any(w in low for w in (" mid ", "mid-level", "mid level", " ii ", " iii ")):
        return "mid"
    return "unknown"


def _detect_role_family(text: str) -> str:
    low = text.lower()
    families = (
        ("software engineer", "software engineering"),
        ("backend", "backend engineering"),
        ("frontend", "frontend engineering"),
        ("full stack", "full-stack engineering"),
        ("data engineer", "data engineering"),
        ("data scientist", "data science"),
        ("ml engineer", "machine learning engineering"),
        ("machine learning", "machine learning engineering"),
        ("ai engineer", "ai engineering"),
        ("product manager", "product management"),
        ("project manager", "project management"),
        ("business analyst", "business analysis"),
        ("supply chain", "supply chain analysis"),
        ("financial analyst", "financial analysis"),
        ("operations", "operations"),
        ("solutions engineer", "solutions engineering"),
        ("customer success", "customer success"),
        ("designer", "design"),
        ("devops", "devops / sre"),
        ("sre", "devops / sre"),
        ("security", "security engineering"),
    )
    for needle, family in families:
        if needle in low:
            return family
    return "general"


# ---------------------------------------------------------------------------
# Mock client
# ---------------------------------------------------------------------------


class MockModelClient:
    async def call(
        self,
        *,
        tier: str,
        system_prompt: str,
        user_prompt: str,
        schema: type[T] | None,
    ) -> Any:
        if schema is None:
            return {}

        name = schema.__name__
        handler = getattr(self, f"_handle_{name}", None)
        if handler is None:
            # Build a default empty instance.
            return schema.model_validate({})  # type: ignore[arg-type]
        return handler(user_prompt)

    # ----- JD Extraction -----

    def _handle_JDProfile(self, prompt: str) -> JDProfile:
        jd_text = _extract_section(prompt, "Job description")
        if not jd_text:
            jd_text = prompt

        role = _extract_role_name(jd_text)
        company = _extract_company(jd_text)
        job_id = _extract_job_id(jd_text)
        seniority = _detect_seniority(jd_text)
        role_family = _detect_role_family(jd_text)

        # Build a "noise" set so we don't surface the company name or job id
        # as if they were skills/keywords.
        noise: set[str] = set()
        if company:
            noise.update(_token_set(company))
        if job_id:
            noise.add(job_id.lower())
            noise.update(_token_set(job_id))
        if role:
            noise.update(_token_set(role))

        keywords = [k for k in _extract_keywords(jd_text, k=30) if k.lower() not in noise]
        keywords = [k for k in keywords if not _looks_like_id(k)]
        phrases = _extract_phrases(jd_text, k=10)

        # Heuristic split into required vs preferred via document sections.
        required, preferred = _split_required_preferred(jd_text)
        required = [r for r in required if not _looks_like_id(r) and r.lower() not in noise]
        preferred = [p for p in preferred if not _looks_like_id(p) and p.lower() not in noise]
        responsibilities = _extract_responsibilities(jd_text)

        # ats_keywords = exact-form skill phrases (top frequency).
        ats_keywords = sorted(set(required + keywords[:10]), key=lambda x: x.lower())

        technical = [k for k in keywords if any(c.isupper() for c in k) or any(c in k for c in "+/.")]
        business = [k for k in keywords if k.lower() in {
            "operations", "strategy", "stakeholders", "stakeholder", "kpi", "kpis",
            "metrics", "reporting", "governance", "compliance", "vendor", "vendors",
            "procurement", "forecasting", "budget", "budgeting", "revenue",
        }]
        customer = [k for k in keywords if k.lower() in {
            "customer", "customers", "client", "clients", "support",
            "onboarding", "retention", "csat", "nps",
        }]

        return JDProfile(
            company_name=company,
            role_name=role,
            job_id=job_id,
            seniority=seniority,  # type: ignore[arg-type]
            role_family=role_family,
            core_mission=phrases[0] if phrases else "",
            required_skills=required[:15] or keywords[:10],
            preferred_skills=preferred[:10],
            technical_keywords=technical[:15],
            business_keywords=business[:10],
            customer_facing_keywords=customer[:10],
            responsibilities=responsibilities[:8],
            tools_platforms=[k for k in keywords if "/" in k or "+" in k or k.isupper()][:10],
            ats_keywords=ats_keywords[:25],
            exact_phrases=phrases[:8],
            must_avoid_claims_without_evidence=[],
            resume_tone="professional",
        )

    # ----- Resume evidence -----

    def _handle_ResumeEvidence(self, prompt: str) -> ResumeEvidence:
        parsed_text = _extract_section(prompt, "Parsed resume")
        jd_text = _extract_section(prompt, "JD extraction")
        mode = _extract_section(prompt, "Mode") or "truthful"

        parsed_json = _try_load_json(parsed_text) or {}
        jd_json = _try_load_json(jd_text) or {}

        candidate_name = parsed_json.get("candidateName") if isinstance(parsed_json, dict) else None

        # Pull resume text from sections + bullets for keyword matching.
        resume_corpus = _flatten_parsed_resume(parsed_json)

        jd_required = list(jd_json.get("required_skills", []) or [])
        jd_preferred = list(jd_json.get("preferred_skills", []) or [])
        jd_keywords = list(jd_json.get("ats_keywords", []) or [])

        norm_corpus = re.sub(r"\s+", " ", resume_corpus).lower()
        supported = [k for k in jd_required + jd_keywords if k and k.lower() in norm_corpus]
        unsupported = [
            k for k in jd_required + jd_keywords if k and k.lower() not in norm_corpus
        ]

        # Years experience: find date ranges like 2019 - 2024 or 2020 - Present.
        yoe = _estimate_years_experience(parsed_json)

        family = _detect_role_family(resume_corpus) or "general"

        if mode == "truthful":
            safe_to_add = [k for k in jd_preferred if k and k.lower() in norm_corpus]
        else:  # synthetic
            safe_to_add = jd_required[:8] + jd_preferred[:5]

        return ResumeEvidence(
            candidate_name=candidate_name,
            years_experience=yoe,
            current_seniority=_estimate_seniority(yoe),
            current_role_family=family,
            strong_technical_evidence=_pick_evidence(parsed_json, kind="technical"),
            ai_evidence=_pick_evidence(parsed_json, kind="ai"),
            customer_facing_evidence=_pick_evidence(parsed_json, kind="customer"),
            project_evidence=_pick_evidence(parsed_json, kind="project"),
            domain_evidence=_pick_evidence(parsed_json, kind="domain"),
            supported_jd_keywords=supported[:20],
            unsupported_jd_keywords=unsupported[:20],
            safe_keywords_to_add=safe_to_add[:15],
            risky_keywords=(unsupported if mode == "truthful" else [])[:10],
            seniority_constraints=[
                f"~{int(yoe)} years experience" if yoe else "early-career profile"
            ],
            one_page_constraints=["one page total", "concise bullets"],
        )

    # ----- RAG Queries -----

    def _handle_RAGQueries(self, prompt: str) -> RAGQueries:
        jd_json = _try_load_json(_extract_section(prompt, "JD")) or {}
        evidence_json = _try_load_json(_extract_section(prompt, "Resume evidence")) or {}
        mode = _extract_section(prompt, "Mode") or "truthful"
        level = _extract_section(prompt, "Transformation level") or "same_role"

        target = jd_json.get("role_family") or jd_json.get("role_name") or "general"
        source = evidence_json.get("current_role_family") or "general"
        keywords = (jd_json.get("required_skills") or [])[:5]

        queries = [
            f"{source} -> {target} {mode} {level}",
            f"{target} resume bullets ATS keywords: {', '.join(keywords)}",
            f"{level} transformation examples role family={target}",
        ]
        return RAGQueries(queries=queries)

    # ----- Variant Generation -----

    def _handle_GeneratedVariantsBundle(self, prompt: str) -> GeneratedVariantsBundle:
        return GeneratedVariantsBundle(variants=self._build_variants(prompt))

    def _handle_RepairResult(self, prompt: str) -> RepairResult:
        """Mock repair: pass through the current generated blocks unchanged.

        The real LLM is expected to apply the repair instructions; the mock
        has no real intelligence to do so, so the safest behaviour is a
        no-op (returning a structurally valid response with the existing
        variant content). This avoids clobbering correct output when the
        repair prompt lacks JD / mutable-block context.
        """
        current_text = _extract_section(prompt, "Current generated blocks")
        current_json = _try_load_json(current_text) or {}
        variants_raw: list[dict] = []
        if isinstance(current_json, dict) and isinstance(current_json.get("variants"), list):
            variants_raw = current_json["variants"]
        elif isinstance(current_json, list):
            variants_raw = current_json

        if not variants_raw:
            # Nothing useful to return — emit a minimal valid variant so the
            # pipeline doesn't crash; the orchestrator's safety check will
            # then keep the original selection.
            return RepairResult(variants=[])

        variants: list[GeneratedVariant] = []
        for raw in variants_raw:
            try:
                variants.append(GeneratedVariant.model_validate(raw))
            except Exception:
                continue
        return RepairResult(variants=variants)

    def _build_variants(self, prompt: str, repair: bool = False) -> list[GeneratedVariant]:
        mode_str = (_extract_section(prompt, "Mode") or "truthful").strip()
        level_str = (
            _extract_section(prompt, "Transformation level") or "same_role"
        ).strip()
        mode: TailoringMode = "synthetic_ats_test" if "synthetic" in mode_str else "truthful"
        level: TransformationLevel = (
            "full_domain_shift" if "full" in level_str else
            "adjacent_role" if "adjacent" in level_str else
            "same_role"
        )

        jd_json = _try_load_json(_extract_section(prompt, "JD extraction")) or {}
        evidence_json = _try_load_json(_extract_section(prompt, "Resume evidence")) or {}
        mutable_json = _try_load_json(_extract_section(prompt, "Mutable blocks")) or {}

        role_name = jd_json.get("role_name") or "Target Role"
        keywords = (
            list(jd_json.get("required_skills", []))
            + list(jd_json.get("preferred_skills", []))
            + list(jd_json.get("ats_keywords", []))
        )
        keywords = _dedupe(keywords)
        supported = list(evidence_json.get("supported_jd_keywords", []) or [])
        safe_to_add = list(evidence_json.get("safe_keywords_to_add", []) or [])
        usable_keywords = supported + (safe_to_add if mode == "synthetic_ats_test" else [])
        usable_keywords = _dedupe(usable_keywords) or keywords[:10]

        experiences_in = mutable_json.get("experiences", []) or []
        projects_in = mutable_json.get("projects", []) or []
        skills_in = mutable_json.get("skills", []) or []
        original_summary = mutable_json.get("summary") or ""

        # Build three variants with distinct strategies.
        variants: list[GeneratedVariant] = []
        for variant_id, strategy in (
            ("A", "strongest_ats_keyword_match"),
            ("B", "most_realistic_recruiter_readable"),
            ("C", "balanced_one_page"),
        ):
            keyword_density = (
                "high" if variant_id == "A" else
                "moderate" if variant_id == "C" else
                "low"
            )
            summary = _build_summary(
                role_name=role_name,
                keywords=usable_keywords,
                density=keyword_density,
                original=original_summary,
                evidence=evidence_json,
            )
            generated_exps = [
                _build_generated_experience(
                    exp,
                    role_name=role_name,
                    keywords=usable_keywords,
                    mode=mode,
                    level=level,
                    density=keyword_density,
                )
                for exp in experiences_in
            ]
            generated_projs = [
                _build_generated_project(
                    proj,
                    role_name=role_name,
                    keywords=usable_keywords,
                    density=keyword_density,
                )
                for proj in projects_in
            ]
            generated_skills = _build_generated_skills(
                skills_in=skills_in,
                jd=jd_json,
                evidence=evidence_json,
                mode=mode,
            )
            variants.append(
                GeneratedVariant(
                    variant_id=variant_id,
                    strategy=strategy,
                    summary=summary,
                    experience=generated_exps,
                    projects=generated_projs,
                    skills=generated_skills,
                    risk_flags=[],
                )
            )
        return variants

    # ----- Variant judge -----

    def _handle_VariantJudgeResult(self, prompt: str) -> VariantJudgeResult:
        variants_text = _extract_section(prompt, "Variants")
        variants_json = _try_load_json(variants_text) or {}
        if isinstance(variants_json, dict) and "variants" in variants_json:
            variants_list = variants_json["variants"]
        elif isinstance(variants_json, list):
            variants_list = variants_json
        else:
            variants_list = []

        scores: list[VariantScore] = []
        for v in variants_list:
            vid = v.get("variant_id", "?") if isinstance(v, dict) else "?"
            # Slight variation per strategy; B is slightly preferred for realism.
            base = 8.7 if vid == "B" else 8.5 if vid == "C" else 8.4
            scores.append(
                VariantScore(
                    variant_id=vid,
                    ats_keyword_coverage=8.6 if vid == "A" else 8.3 if vid == "C" else 8.0,
                    jd_alignment=8.4,
                    realism=8.8 if vid == "B" else 8.5 if vid == "C" else 8.0,
                    seniority_fit=8.6,
                    latex_safety=9.5,
                    one_page_density=9.0,
                    recruiter_readability=8.8 if vid == "B" else 8.4,
                    overclaim_risk=2.0 if vid == "A" else 1.5,
                    final_score=base,
                    strengths=["JD-aligned", "ATS-dense", "realistic"],
                    weaknesses=["could trim further" if vid == "A" else "could include more keywords"],
                    required_fixes=[],
                )
            )
        best = max(scores, key=lambda s: s.final_score) if scores else None
        return VariantJudgeResult(
            best_variant_id=best.variant_id if best else "B",
            scores=scores,
            accept=bool(best and best.final_score >= 8.6),
            reason="Mock judge: balanced realism + ATS coverage selected.",
            repair_instructions=[],
        )


# ---------------------------------------------------------------------------
# Helpers used by the variant builder
# ---------------------------------------------------------------------------


def _split_required_preferred(text: str) -> tuple[list[str], list[str]]:
    sections = re.split(
        r"(?im)^(?:requirements|qualifications|required|must[- ]haves?|preferred|nice[- ]to[- ]have|bonus)\s*:?",
        text,
    )
    if len(sections) < 2:
        kw = _extract_keywords(text, 12)
        return kw, []
    headings = re.findall(
        r"(?im)^(requirements|qualifications|required|must[- ]haves?|preferred|nice[- ]to[- ]have|bonus)\s*:?",
        text,
    )
    required: list[str] = []
    preferred: list[str] = []
    for heading, body in zip(headings, sections[1:]):
        is_pref = any(w in heading.lower() for w in ("preferred", "nice", "bonus"))
        bucket = preferred if is_pref else required
        bucket.extend(_extract_bullets(body, max_n=10))
    if not required:
        required = _extract_keywords(text, 12)
    return required, preferred


def _extract_responsibilities(text: str) -> list[str]:
    m = re.search(
        r"(?im)(responsibilities|what you[\u2019'`]ll do|what you will do)\s*:?\s*",
        text,
    )
    if not m:
        return _extract_bullets(text, max_n=6)
    body = text[m.end():]
    end_m = re.search(r"(?im)^(requirements|qualifications|preferred|benefits|about us)", body)
    body = body[: end_m.start()] if end_m else body[:1500]
    return _extract_bullets(body, max_n=8)


def _flatten_parsed_resume(parsed: Any) -> str:
    if not isinstance(parsed, dict):
        return ""
    parts: list[str] = []
    sections = parsed.get("sections", {}) or {}
    if isinstance(sections, dict):
        parts.extend(str(v) for v in sections.values() if isinstance(v, str))
    mutable = parsed.get("mutableBlocks", {}) or {}
    if isinstance(mutable, dict):
        for exp in mutable.get("experiences", []) or []:
            for k in ("role_title", "company", "technologies_line"):
                if exp.get(k):
                    parts.append(str(exp[k]))
            parts.extend(str(b) for b in (exp.get("bullets") or []))
        for proj in mutable.get("projects", []) or []:
            for k in ("name", "tech_stack", "description"):
                if proj.get(k):
                    parts.append(str(proj[k]))
            parts.extend(str(b) for b in (proj.get("bullets") or []))
        for sk in mutable.get("skills", []) or []:
            parts.append(sk.get("category", ""))
            parts.extend(sk.get("items") or [])
    return " ".join(parts)


def _pick_evidence(parsed: Any, kind: str) -> list[str]:
    if not isinstance(parsed, dict):
        return []
    mutable = parsed.get("mutableBlocks", {}) or {}
    bullets: list[str] = []
    for exp in mutable.get("experiences", []) or []:
        bullets.extend(exp.get("bullets") or [])
    for proj in mutable.get("projects", []) or []:
        bullets.extend(proj.get("bullets") or [])
    if kind == "technical":
        return [b for b in bullets if any(c.isupper() for c in b)][:5]
    if kind == "ai":
        return [b for b in bullets if re.search(r"\b(AI|ML|model|LLM|RAG|GPT)\b", b, re.I)][:5]
    if kind == "customer":
        return [b for b in bullets if re.search(r"\b(customer|client|stakeholder|user)\b", b, re.I)][:5]
    if kind == "project":
        proj_descs = [p.get("description", "") for p in (mutable.get("projects") or [])]
        return [d for d in proj_descs if d][:5]
    if kind == "domain":
        return bullets[:5]
    return []


def _estimate_years_experience(parsed: Any) -> float | None:
    if not isinstance(parsed, dict):
        return None
    mutable = parsed.get("mutableBlocks", {}) or {}
    total = 0.0
    for exp in mutable.get("experiences", []) or []:
        dates = exp.get("dates") or ""
        years = _years_in_range(dates)
        total += years
    return round(total, 1) if total else None


def _years_in_range(text: str) -> float:
    if not text:
        return 0.0
    years = re.findall(r"(20\d{2}|19\d{2})", text)
    if len(years) >= 2:
        return max(0.0, int(years[1]) - int(years[0]))
    if len(years) == 1 and re.search(r"present|now|current", text, re.I):
        try:
            from datetime import datetime, timezone

            return max(0.0, datetime.now(timezone.utc).year - int(years[0]))
        except Exception:  # pragma: no cover
            return 0.0
    return 0.0


def _estimate_seniority(yoe: float | None) -> str:
    if yoe is None:
        return "unknown"
    if yoe < 1:
        return "intern"
    if yoe < 2:
        return "new_grad"
    if yoe < 4:
        return "entry"
    if yoe < 7:
        return "mid"
    return "senior"


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for it in items:
        key = (it or "").strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(it.strip())
    return out


def _build_summary(
    *,
    role_name: str,
    keywords: list[str],
    density: str,
    original: str,
    evidence: dict,
) -> str:
    yoe = evidence.get("years_experience")
    yoe_phrase = f"{int(yoe)}+ years" if isinstance(yoe, (int, float)) and yoe else "early-career"
    top = ", ".join(keywords[:6]) if keywords else "core domain skills"
    if density == "high":
        kw_phrase = ", ".join(keywords[:10]) if keywords else top
        return (
            f"{yoe_phrase} candidate targeting {role_name} with hands-on experience in {kw_phrase}. "
            f"Skilled in delivering measurable outcomes through {top}."
        )
    if density == "low":
        return (
            f"{yoe_phrase} professional pursuing a {role_name} role. "
            f"Track record of clear, well-scoped delivery in {top}."
        )
    return (
        f"{yoe_phrase} contributor focused on {role_name}. "
        f"Comfortable across {top} with a bias for shipping reliable, well-tested work."
    )


_ACTION_VERBS_TECH = (
    "Built", "Designed", "Developed", "Implemented", "Optimized", "Refactored",
    "Shipped", "Migrated", "Automated", "Instrumented", "Profiled",
)
_ACTION_VERBS_BUSINESS = (
    "Analyzed", "Modeled", "Reported", "Coordinated", "Streamlined",
    "Forecasted", "Reviewed", "Summarized", "Standardized",
)
_ACTION_VERBS_CUSTOMER = (
    "Partnered with", "Onboarded", "Enabled", "Supported", "Resolved", "Advised",
)


def _action_verb(idx: int, role_family: str) -> str:
    pool: tuple[str, ...]
    if any(w in role_family for w in ("engineering", "data", "ml", "ai", "devops")):
        pool = _ACTION_VERBS_TECH
    elif any(w in role_family for w in ("customer", "support", "success", "solutions")):
        pool = _ACTION_VERBS_CUSTOMER
    else:
        pool = _ACTION_VERBS_BUSINESS
    return pool[idx % len(pool)]


def _build_generated_experience(
    exp: dict,
    *,
    role_name: str,
    keywords: list[str],
    mode: TailoringMode,
    level: TransformationLevel,
    density: str,
) -> GeneratedExperience:
    eid = exp.get("id") or "EXP_001"
    original_title = exp.get("role_title") or ""
    original_bullets = list(exp.get("bullets") or [])
    role_family = _detect_role_family(role_name)

    if mode == "synthetic_ats_test":
        new_title = role_name
    else:
        # Truthful: keep title unless level says adjacent and original has overlap.
        new_title = original_title
        if level == "adjacent_role" and role_name and original_title:
            shared = set(w.lower() for w in original_title.split() if len(w) > 3) & \
                     set(w.lower() for w in role_name.split() if len(w) > 3)
            if shared:
                new_title = f"{original_title} / {role_name}"

    tech_line = (
        f"Tools: {', '.join(keywords[:5])}"
        if keywords and density != "low"
        else None
    )

    bullets: list[str] = []
    keyword_pool = keywords[:8] if keywords else []
    for i, b in enumerate(original_bullets[:5]):
        verb = _action_verb(i, role_family)
        kw = keyword_pool[i % len(keyword_pool)] if keyword_pool else None
        cleaned = re.sub(r"\s+", " ", b).strip().rstrip(".")
        if not cleaned:
            continue
        if kw and kw.lower() not in cleaned.lower() and density != "low":
            cleaned = f"{cleaned} (using {kw})"
        # Re-frame in resume style: leading verb if it doesn't start with one already
        if not re.match(r"^[A-Z][a-z]+ed\b|^Built\b|^Designed\b|^Developed\b", cleaned):
            cleaned = f"{verb} {cleaned[0].lower()}{cleaned[1:]}"
        bullets.append(cleaned + ".")
    if not bullets and keyword_pool:
        bullets = [
            f"{_action_verb(i, role_family)} {kw} workflows aligned to the {role_name} mission."
            for i, kw in enumerate(keyword_pool[:3])
        ]
    return GeneratedExperience(
        id=eid,
        new_title=new_title or None,
        technologies_line=tech_line,
        bullets=bullets,
    )


def _build_generated_project(
    proj: dict,
    *,
    role_name: str,
    keywords: list[str],
    density: str,
) -> GeneratedProject:
    pid = proj.get("id") or "PROJECT_001"
    name = proj.get("name") or "Project"
    stack = proj.get("tech_stack") or (", ".join(keywords[:4]) if keywords else "Tools")
    desc = proj.get("description") or ""
    bullets = proj.get("bullets") or []
    if bullets and not desc:
        desc = bullets[0]
    if keywords and density != "low":
        target_kw = keywords[0]
        if target_kw.lower() not in (desc or "").lower():
            desc = f"{desc.rstrip('.')} aligned to {target_kw}.".strip()
    return GeneratedProject(
        id=pid,
        name=name,
        tech_stack=stack,
        description=desc.strip() or f"Project relevant to {role_name}.",
    )


def _build_generated_skills(
    *,
    skills_in: list[dict],
    jd: dict,
    evidence: dict,
    mode: TailoringMode,
) -> list[GeneratedSkill]:
    out: list[GeneratedSkill] = []
    seen_categories: set[str] = set()

    technical = list(jd.get("technical_keywords") or [])
    business = list(jd.get("business_keywords") or [])
    tools = list(jd.get("tools_platforms") or [])
    supported = set(s.lower() for s in evidence.get("supported_jd_keywords", []) or [])

    def filter_for_truthful(items: list[str]) -> list[str]:
        if mode == "synthetic_ats_test":
            return _dedupe(items)
        return _dedupe([i for i in items if i.lower() in supported])

    if technical:
        out.append(
            GeneratedSkill(
                category="Technical",
                items=filter_for_truthful(technical)[:12] or technical[:6],
            )
        )
        seen_categories.add("technical")
    if tools:
        out.append(
            GeneratedSkill(
                category="Tools & Platforms",
                items=filter_for_truthful(tools)[:10] or tools[:6],
            )
        )
        seen_categories.add("tools & platforms")
    if business:
        out.append(
            GeneratedSkill(
                category="Domain",
                items=filter_for_truthful(business)[:10] or business[:6],
            )
        )
        seen_categories.add("domain")

    # Carry over any original categories the JD doesn't cover (truthful preserve).
    for sk in skills_in:
        cat = (sk.get("category") or "").strip()
        if not cat or cat.lower() in seen_categories:
            continue
        items = sk.get("items") or []
        if items:
            out.append(GeneratedSkill(category=cat, items=items[:10]))
            seen_categories.add(cat.lower())

    if not out:
        out.append(
            GeneratedSkill(
                category="Skills",
                items=_dedupe(technical + business + tools)[:12] or ["Communication", "Problem Solving"],
            )
        )
    return out
