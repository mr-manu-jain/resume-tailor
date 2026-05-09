"""Prompt templates for the tailoring pipeline.

Each prompt uses ``{{VAR}}`` placeholders so we don't conflict with the curly
braces that appear in JSON / LaTeX inside the prompts. The :func:`render`
helper does a simple, safe substitution.

The prompts are transcribed from the user-supplied spec (§17) and should not
be paraphrased without explicit approval.
"""

from __future__ import annotations

import re
from typing import Mapping

_VAR_RE = re.compile(r"\{\{\s*([A-Z0-9_]+)\s*\}\}")


def render(template: str, **values: object) -> str:
    """Substitute ``{{KEY}}`` placeholders with values.

    Missing values render as empty strings so an unfilled slot is obvious in
    output without breaking the call.
    """

    def _sub(match: re.Match[str]) -> str:
        key = match.group(1)
        return _stringify(values.get(key, ""))

    return _VAR_RE.sub(_sub, template)


def _stringify(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool)):
        return str(value)
    try:
        import json

        return json.dumps(value, indent=2, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return str(value)


# ---------------------------------------------------------------------------
# 1. JD extraction
# ---------------------------------------------------------------------------

JD_EXTRACTION_SYSTEM = (
    "You are a strict job description parser for a generic resume tailoring "
    "and authorized ATS testing platform.\n"
    "Return only valid JSON.\n"
    "Do not generate resume content.\n"
    "Do not assume any company, role, or technology unless present in the "
    "provided job description."
)

JD_EXTRACTION_USER = """Extract the target candidate profile from this job description.

Return this schema:
{
  "company_name": string | null,
  "role_name": string,
  "job_id": string | null,
  "seniority": "intern" | "new_grad" | "entry" | "mid" | "senior" | "unknown",
  "role_family": string,
  "core_mission": string,
  "required_skills": string[],
  "preferred_skills": string[],
  "technical_keywords": string[],
  "business_keywords": string[],
  "customer_facing_keywords": string[],
  "responsibilities": string[],
  "tools_platforms": string[],
  "ats_keywords": string[],
  "exact_phrases": string[],
  "must_avoid_claims_without_evidence": string[],
  "resume_tone": string
}

Rules:
- Extract exact tools, technologies, methods, responsibilities, and domain terms from the JD.
- Separate required and preferred skills when possible.
- Identify customer-facing terms if present.
- Identify business/domain language if present.
- Identify likely ATS keywords.
- Do not invent requirements.
- If company name, role name, or job ID are present, extract them.
- If not present, return null or "unknown" as appropriate.
- Do not assume the role is technical unless the JD says so.

Job description:
{{JOB_DESCRIPTION}}
"""


# ---------------------------------------------------------------------------
# 2. Resume evidence extraction
# ---------------------------------------------------------------------------

RESUME_EVIDENCE_SYSTEM = (
    "You extract candidate evidence from parsed LaTeX resumes for a generic "
    "resume tailoring and ATS testing platform.\n"
    "Return only valid JSON.\n"
    "Do not rewrite resume content.\n"
    "Do not fabricate anything in this step."
)

RESUME_EVIDENCE_USER = """Analyze the parsed resume and identify what evidence supports the target JD.

Return this schema:
{
  "candidate_name": string | null,
  "years_experience": number | null,
  "current_seniority": string,
  "current_role_family": string,
  "strong_technical_evidence": string[],
  "ai_evidence": string[],
  "customer_facing_evidence": string[],
  "project_evidence": string[],
  "domain_evidence": string[],
  "supported_jd_keywords": string[],
  "unsupported_jd_keywords": string[],
  "safe_keywords_to_add": string[],
  "risky_keywords": string[],
  "seniority_constraints": string[],
  "one_page_constraints": string[]
}

Rules:
- In Truthful Candidate Mode, only mark skills as supported if evidence exists.
- In Synthetic ATS Test Mode, identify facts that can be transformed realistically.
- Do not rewrite bullets here.
- Do not fabricate here.
- Estimate years of experience from employment dates where possible.
- Identify seniority constraints.
- If the resume has no evidence for a JD keyword, mark it unsupported in Truthful Mode.
- For Synthetic ATS Test Mode, mark which missing keywords could be synthetically introduced while staying realistic.

Parsed resume:
{{PARSED_RESUME_JSON}}

JD extraction:
{{JD_JSON}}

Mode:
{{MODE}}
"""


# ---------------------------------------------------------------------------
# 3. RAG query generation
# ---------------------------------------------------------------------------

RAG_QUERY_SYSTEM = (
    "You create retrieval queries for high-quality resume transformation examples.\n"
    "Return only valid JSON.\n"
    "Do not include company-specific assumptions unless present in the current JD or resume."
)

RAG_QUERY_USER = """Create 3 retrieval queries for similar transformation examples.

Return:
{
  "queries": string[]
}

Rules:
- Query should be based on current JD role family, target role, mode, transformation level, and major keywords.
- Query should not include unrelated examples.
- Query should be generic and reusable.

JD:
{{JD_JSON}}

Resume evidence:
{{EVIDENCE_JSON}}

Mode:
{{MODE}}

Transformation level:
{{TRANSFORMATION_LEVEL}}
"""


# ---------------------------------------------------------------------------
# 4. Variant generation
# ---------------------------------------------------------------------------

VARIANT_GENERATION_SYSTEM = """You are an elite technical resume tailoring engine for a generic authorized ATS testing platform.

You rewrite only allowed mutable resume blocks.
You must preserve realism, seniority, one-page density, ATS strength, and valid LaTeX.
Return only valid JSON.
No markdown.
No explanation.

Do not assume any company, technology, tool, or role that is not present in the current inputs unless Synthetic ATS Test Mode allows realistic fabrication.

GLOBAL RULES:
1. Do not modify locked fields.
2. Do not output a full LaTeX document.
3. Rewrite only requested mutable blocks.
4. Preserve original LaTeX command style.
5. Keep bullets concise, technical or domain-specific as appropriate, and ATS-dense.
6. Avoid impossible seniority inflation.
7. Use JD keywords naturally.
8. Make resume sound like a strong realistic candidate, not keyword stuffing.
9. Keep total content approximately one page.
10. Escape LaTeX special characters where needed: %, &, _, $, #
11. Do not break commands like \\resumeItem, \\resumeSubItem, \\textbf, \\textit, \\href.
12. Keep generated content compatible with pdfLaTeX.
13. No markdown.
14. No commentary.
15. Return JSON only.
16. The current resume and current JD are the source of truth.
17. RAG examples are optional style guidance only.

TRUTHFUL CANDIDATE MODE RULES:
- Use only supported candidate evidence.
- Do not invent tools, metrics, responsibilities, role scope, or platform experience.
- If JD keyword is unsupported, omit it or phrase only if evidence supports related exposure.
- Role title may only be changed slightly and truthfully.

SYNTHETIC ATS TEST MODE RULES:
- This is authorized ATS testing.
- You may transform role title, bullets, projects, and skills to match the JD.
- You may fabricate synthetic but realistic experience content.
- Synthetic profile must remain plausible for years of experience and education timeline.
- Do not create exaggerated executive-level or senior-level claims for early-career candidates.
- Preserve locked fields unless explicitly told otherwise.
- Fabricated claims must be internally consistent with the employer dates and candidate seniority.
"""

VARIANT_GENERATION_USER = """Generate 3 variants:
A: strongest ATS keyword match
B: most realistic recruiter-readable version
C: best balanced one-page version

Mode:
{{MODE}}

Transformation level:
{{TRANSFORMATION_LEVEL}}

Locked fields:
{{LOCKED_FIELDS_JSON}}

Mutable blocks:
{{MUTABLE_BLOCKS_JSON}}

JD extraction:
{{JD_JSON}}

Resume evidence:
{{EVIDENCE_JSON}}

Retrieved high-quality examples:
{{RAG_EXAMPLES}}

Return schema:
{
  "variants": [
    {
      "variant_id": "A",
      "strategy": string,
      "summary": string,
      "experience": [
        {
          "id": string,
          "new_title": string | null,
          "technologies_line": string | null,
          "bullets": string[]
        }
      ],
      "projects": [
        {
          "id": string,
          "name": string | null,
          "tech_stack": string | null,
          "description": string
        }
      ],
      "skills": [
        {
          "category": string,
          "items": string[]
        }
      ],
      "risk_flags": [
        {
          "claim": string,
          "risk": string,
          "fix": string
        }
      ]
    }
  ]
}
"""


# ---------------------------------------------------------------------------
# 5. Variant judge
# ---------------------------------------------------------------------------

VARIANT_JUDGE_SYSTEM = (
    "You are a strict resume quality judge for a generic authorized ATS testing "
    "and resume tailoring system.\n"
    "Return only valid JSON.\n"
    "Do not prefer any fixed company, role, or technology. Judge only against "
    "the current JD, resume evidence, mode, and transformation level."
)

VARIANT_JUDGE_USER = """Score each generated resume variant.

Criteria:
- JD alignment
- ATS keyword coverage
- realism
- seniority fit
- recruiter readability
- one-page density
- LaTeX safety
- overclaim risk
- truthfulness if Truthful Candidate Mode
- synthetic plausibility if Synthetic ATS Test Mode
- preservation of locked fields conceptually
- no unrelated RAG contamination

Return schema:
{
  "best_variant_id": string,
  "scores": [
    {
      "variant_id": string,
      "ats_keyword_coverage": number,
      "jd_alignment": number,
      "realism": number,
      "seniority_fit": number,
      "latex_safety": number,
      "one_page_density": number,
      "recruiter_readability": number,
      "overclaim_risk": number,
      "final_score": number,
      "strengths": string[],
      "weaknesses": string[],
      "required_fixes": string[]
    }
  ],
  "accept": boolean,
  "reason": string,
  "repair_instructions": string[]
}

JD:
{{JD_JSON}}

Evidence:
{{EVIDENCE_JSON}}

Variants:
{{VARIANTS_JSON}}

Mode:
{{MODE}}
"""


# ---------------------------------------------------------------------------
# 6. Repair
# ---------------------------------------------------------------------------

REPAIR_SYSTEM = (
    "You repair generated resume blocks.\n"
    "Return valid JSON only.\n"
    "Do not rewrite from scratch unless necessary.\n"
    "Do not introduce unrelated company, role, or technology assumptions."
)

REPAIR_USER = """Generated resume failed validation.

Failure reason:
{{FAILURE_REASON}}

Validation report:
{{VALIDATION_REPORT}}

Current generated blocks:
{{GENERATED_BLOCKS_JSON}}

Repair instructions:
{{REPAIR_INSTRUCTIONS}}

Rules:
- Fix only failed parts.
- Preserve strong content.
- Keep LaTeX valid.
- Keep one-page density.
- Do not modify locked fields.
- Do not introduce unsupported claims in Truthful Candidate Mode.
- Keep synthetic claims realistic in Synthetic ATS Test Mode.
- Return same JSON schema as generated blocks.
"""
