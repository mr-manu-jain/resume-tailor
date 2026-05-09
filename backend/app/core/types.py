"""Strict typed models used everywhere in the pipeline.

These mirror the contract documented in the user prompt (§13). Pydantic v2 is
used so the same models can:

  * validate API request/response bodies,
  * serialize to JSON for filesystem storage,
  * be passed directly to LangChain's ``with_structured_output``.

Nothing here references a specific candidate, company, role, or industry.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from .constants import ApplicationStatus, TailoringMode, TransformationLevel

# ---------------------------------------------------------------------------
# Preserve options & input
# ---------------------------------------------------------------------------


class PreserveOptions(BaseModel):
    personalDetails: bool = True
    education: bool = True
    employerNames: bool = True
    employmentDates: bool = True
    latexStructure: bool = True


class TailorRequest(BaseModel):
    latex: str
    jobDescription: str
    companyName: str | None = None
    roleName: str | None = None
    jobId: str | None = None
    mode: TailoringMode = "truthful"
    transformationLevel: TransformationLevel = "same_role"
    preserve: PreserveOptions = Field(default_factory=PreserveOptions)


# ---------------------------------------------------------------------------
# LaTeX parsing artifacts
# ---------------------------------------------------------------------------


class ContactInfo(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    linkedin: str | None = None
    github: str | None = None
    portfolio: str | None = None
    website: str | None = None


class EducationEntry(BaseModel):
    school: str | None = None
    degree: str | None = None
    gpa: str | None = None
    dates: str | None = None
    location: str | None = None
    raw: str = ""


class ExperienceEntry(BaseModel):
    id: str
    company: str | None = None
    role_title: str | None = None
    location: str | None = None
    dates: str | None = None
    technologies_line: str | None = None
    bullets: list[str] = Field(default_factory=list)
    raw: str = ""


class ProjectEntry(BaseModel):
    id: str
    name: str | None = None
    tech_stack: str | None = None
    description: str = ""
    bullets: list[str] = Field(default_factory=list)
    raw: str = ""


class SkillCategory(BaseModel):
    category: str
    items: list[str] = Field(default_factory=list)


class LockedFields(BaseModel):
    contact: ContactInfo = Field(default_factory=ContactInfo)
    education: list[EducationEntry] = Field(default_factory=list)
    employer_names: list[str] = Field(default_factory=list)
    employment_dates: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    achievements_raw: str | None = None
    preamble: str = ""
    section_order: list[str] = Field(default_factory=list)


class MutableBlocks(BaseModel):
    summary: str | None = None
    experiences: list[ExperienceEntry] = Field(default_factory=list)
    projects: list[ProjectEntry] = Field(default_factory=list)
    skills: list[SkillCategory] = Field(default_factory=list)
    profile_or_objective: str | None = None


class ParsedResume(BaseModel):
    candidateName: str | None = None
    sections: dict[str, str] = Field(default_factory=dict)
    lockedFields: LockedFields = Field(default_factory=LockedFields)
    mutableBlocks: MutableBlocks = Field(default_factory=MutableBlocks)
    latexTemplateType: str = "generic"


# ---------------------------------------------------------------------------
# JD extraction & resume evidence (LLM step outputs)
# ---------------------------------------------------------------------------


class JDProfile(BaseModel):
    company_name: str | None = None
    role_name: str = "Unknown Role"
    job_id: str | None = None
    seniority: Literal["intern", "new_grad", "entry", "mid", "senior", "unknown"] = "unknown"
    role_family: str = "general"
    core_mission: str = ""
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    technical_keywords: list[str] = Field(default_factory=list)
    business_keywords: list[str] = Field(default_factory=list)
    customer_facing_keywords: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    tools_platforms: list[str] = Field(default_factory=list)
    ats_keywords: list[str] = Field(default_factory=list)
    exact_phrases: list[str] = Field(default_factory=list)
    must_avoid_claims_without_evidence: list[str] = Field(default_factory=list)
    resume_tone: str = "professional"


class ResumeEvidence(BaseModel):
    candidate_name: str | None = None
    years_experience: float | None = None
    current_seniority: str = "unknown"
    current_role_family: str = "general"
    strong_technical_evidence: list[str] = Field(default_factory=list)
    ai_evidence: list[str] = Field(default_factory=list)
    customer_facing_evidence: list[str] = Field(default_factory=list)
    project_evidence: list[str] = Field(default_factory=list)
    domain_evidence: list[str] = Field(default_factory=list)
    supported_jd_keywords: list[str] = Field(default_factory=list)
    unsupported_jd_keywords: list[str] = Field(default_factory=list)
    safe_keywords_to_add: list[str] = Field(default_factory=list)
    risky_keywords: list[str] = Field(default_factory=list)
    seniority_constraints: list[str] = Field(default_factory=list)
    one_page_constraints: list[str] = Field(default_factory=list)


class RAGQueries(BaseModel):
    queries: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Generated variant + judge + repair schemas
# ---------------------------------------------------------------------------


class GeneratedExperience(BaseModel):
    id: str
    new_title: str | None = None
    technologies_line: str | None = None
    bullets: list[str] = Field(default_factory=list)


class GeneratedProject(BaseModel):
    id: str
    name: str | None = None
    tech_stack: str | None = None
    description: str = ""


class GeneratedSkill(BaseModel):
    category: str
    items: list[str] = Field(default_factory=list)


class RiskFlag(BaseModel):
    claim: str
    risk: str
    fix: str


class GeneratedVariant(BaseModel):
    variant_id: str
    strategy: str = ""
    summary: str = ""
    experience: list[GeneratedExperience] = Field(default_factory=list)
    projects: list[GeneratedProject] = Field(default_factory=list)
    skills: list[GeneratedSkill] = Field(default_factory=list)
    risk_flags: list[RiskFlag] = Field(default_factory=list)


class GeneratedVariantsBundle(BaseModel):
    variants: list[GeneratedVariant]


class VariantScore(BaseModel):
    variant_id: str
    ats_keyword_coverage: float
    jd_alignment: float
    realism: float
    seniority_fit: float
    latex_safety: float
    one_page_density: float
    recruiter_readability: float
    overclaim_risk: float
    final_score: float
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    required_fixes: list[str] = Field(default_factory=list)


class VariantJudgeResult(BaseModel):
    best_variant_id: str
    scores: list[VariantScore]
    accept: bool
    reason: str = ""
    repair_instructions: list[str] = Field(default_factory=list)


class RepairResult(BaseModel):
    variants: list[GeneratedVariant]


# ---------------------------------------------------------------------------
# Validation + quality
# ---------------------------------------------------------------------------


class ValidationReport(BaseModel):
    locked_field_integrity: float = 10.0
    latex_validity: float = 10.0
    locked_field_changes: list[str] = Field(default_factory=list)
    latex_syntax_errors: list[str] = Field(default_factory=list)
    dangerous_commands: list[str] = Field(default_factory=list)
    accepted: bool = True


class QualityReport(BaseModel):
    model_config = ConfigDict(extra="allow")

    atsKeywordCoverage: float = 0.0
    jdAlignment: float = 0.0
    realism: float = 0.0
    seniorityFit: float = 0.0
    latexValidity: float = 0.0
    onePageFit: float = 0.0
    lockedFieldIntegrity: float = 0.0
    recruiterReadability: float = 0.0
    overclaimRisk: float = 0.0
    finalScore: float = 0.0
    pageCount: int = 0
    compileStatus: Literal["success", "failed", "skipped"] = "skipped"
    missingKeywords: list[str] = Field(default_factory=list)
    includedKeywords: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Storage records
# ---------------------------------------------------------------------------


class TailoringJob(BaseModel):
    id: str
    userId: str
    mode: TailoringMode
    transformationLevel: TransformationLevel
    companyName: str | None = None
    roleName: str | None = None
    jobId: str | None = None
    candidateName: str | None = None
    originalLatex: str = ""
    tailoredLatex: str = ""
    originalTexPath: str = ""
    templatePath: str = ""
    tailoredTexPath: str = ""
    tailoredPdfPath: str = ""
    generatedFilename: str = ""
    jobDescriptionText: str = ""
    qualityReport: QualityReport = Field(default_factory=QualityReport)
    lockedFields: LockedFields = Field(default_factory=LockedFields)
    mutableBlocks: MutableBlocks = Field(default_factory=MutableBlocks)
    syntheticTest: bool = False
    createdAt: str


class Application(BaseModel):
    id: str
    userId: str
    tailoringJobId: str
    appliedDate: str
    companyName: str
    candidateName: str
    roleName: str
    jobId: str | None = None
    resumeFilename: str
    status: ApplicationStatus = "Applied"
    notes: str = ""
    syntheticTest: bool = False
    createdAt: str
    updatedAt: str


# ---------------------------------------------------------------------------
# RAG
# ---------------------------------------------------------------------------


class TransformationExample(BaseModel):
    id: str
    sourceRoleFamily: str
    targetRoleFamily: str
    targetRoleName: str
    companyName: str | None = None
    mode: TailoringMode
    transformationLevel: TransformationLevel
    jdKeywords: list[str] = Field(default_factory=list)
    latexTemplateType: str = "generic"
    beforeBlocks: dict[str, Any] = Field(default_factory=dict)
    afterBlocks: dict[str, Any] = Field(default_factory=dict)
    qualityScore: float = 0.0
    notes: str = ""
    embeddingText: str = ""
    createdAt: str


class TransformationFilters(BaseModel):
    mode: TailoringMode | None = None
    transformationLevel: TransformationLevel | None = None
    targetRoleFamily: str | None = None
    sourceRoleFamily: str | None = None
    latexTemplateType: str | None = None
    minQualityScore: float = 0.0


class TransformationQuery(BaseModel):
    queries: list[str] = Field(default_factory=list)
    targetRoleFamily: str = "general"
    sourceRoleFamily: str = "general"
    mode: TailoringMode = "truthful"
    transformationLevel: TransformationLevel = "same_role"
    keywords: list[str] = Field(default_factory=list)
    latexTemplateType: str = "generic"


# ---------------------------------------------------------------------------
# Pipeline state (LangChain orchestration)
# ---------------------------------------------------------------------------


class TailorPipelineState(BaseModel):
    """Typed state object passed between chain steps."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    # --- User-supplied input ---
    request: TailorRequest

    # --- Parser outputs ---
    parsedResume: ParsedResume | None = None
    lockedFields: LockedFields | None = None
    mutableBlocks: MutableBlocks | None = None
    placeholderTemplate: str | None = None
    placeholderMap: dict[str, str] = Field(default_factory=dict)

    # --- LLM extraction outputs ---
    jdProfile: JDProfile | None = None
    resumeEvidence: ResumeEvidence | None = None

    # --- RAG ---
    ragQueries: RAGQueries | None = None
    ragExamples: list[TransformationExample] = Field(default_factory=list)

    # --- Generation / judging / repair ---
    variants: list[GeneratedVariant] = Field(default_factory=list)
    judgeResult: VariantJudgeResult | None = None
    selectedBlocks: GeneratedVariant | None = None
    repaired: bool = False

    # --- Render / validate / compile ---
    tailoredLatex: str | None = None
    validationReport: ValidationReport | None = None
    compileResult: dict[str, Any] = Field(default_factory=dict)
    pdfText: str | None = None
    qualityReport: QualityReport | None = None

    # --- Persistence ---
    tailoringJobId: str | None = None
    savedJob: TailoringJob | None = None

    # --- Diagnostics ---
    progressLog: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
