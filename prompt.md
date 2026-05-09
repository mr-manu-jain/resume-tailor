You are my senior full-stack AI engineer, LangChain engineer, AI systems architect, and product engineer.
Build a LOCAL-FIRST MVP for an authorized ATS testing and LaTeX resume tailoring system.
This system is for authorized ATS testing and resume screening-quality evaluation. It must support both:
1. Truthful candidate tailoring
2. Synthetic ATS test profile generation
The most important goal is OUTPUT QUALITY.
The system must be generic. Do NOT hardcode any specific candidate's own info in prompts, company, job title, job description, employer, skill, or output.
All runtime behavior must be derived from:
1. the current user’s pasted/uploaded LaTeX resume
2. the current pasted job description
3. the selected mode
4. the selected transformation level
5. optional retrieved RAG examples that are actually similar to the current input
RAG examples are optional guidance only. They must not override the current resume or current JD.
Do NOT implement:
- Auth0
- MongoDB Atlas
- cloud user accounts
- cloud storage
- production Postgres pgvector
Implement now:
- frontend
- backend
- local filesystem storage
- local JSON storage
- LaTeX parser
- placeholder-based rewriting
- LangChain orchestration
- structured LLM calls
- local RAG provider
- multi-variant generation
- variant judge/rerank
- repair loop
- PDF compilation
- PDF text extraction
- ATS scoring
- local application tracker
- PDF and .tex downloads
Use:
const MOCK_USER_ID = "local_user_001"
============================================================
1. PRODUCT PURPOSE
============================================================
Build a local-first web app for authorized ATS testing.
The system allows a tester/user to provide:
- a LaTeX resume
- a target job description
- tailoring mode
- transformation level
The system then generates a tailored LaTeX resume and PDF that can be used to test:
- ATS parsing
- ATS keyword matching
- ATS ranking behavior
- Workday/Greenhouse-style screening behavior
- parser sensitivity to formatting
- candidate quality scoring
- keyword vs qualification behavior
The app must preserve LaTeX structure and generate high-quality, realistic output.
============================================================
2. USER FLOW
============================================================
User flow:
1. User opens the app.
2. User sees a generic Resume Tailor home screen.
3. User uploads a .tex file OR pastes complete LaTeX source.
4. User pastes a full target job description.
5. User optionally enters:
- company name
- role name
- job ID / requisition ID
6. User selects mode:
- Truthful Candidate Mode
- Synthetic ATS Test Mode
7. User selects transformation level:
- Same-role optimization
- Adjacent-role transformation
- Full domain transformation
8. User clicks "Tailor Resume".
9. System runs full pipeline:
- validate input
- normalize LaTeX
- parse LaTeX
- identify locked fields
- identify mutable blocks
- create internal placeholder template
- extract target JD profile
- extract resume evidence
- retrieve similar local RAG examples, if any
- generate 3 tailored variants
- judge/rerank variants
- select best variant
- repair if needed
- render final tailored LaTeX
- validate locked fields
- validate LaTeX syntax
- compile PDF
- extract PDF text
- calculate ATS quality score
- compress/repair once if over one page
- save artifacts locally
10. User sees result panel:
- final score
- ATS keyword coverage
- JD alignment
- realism
- seniority fit
- LaTeX validity
- one-page fit
- page count
- locked field status
- included keywords
- missing keywords
- warnings
11. User can download:
- tailored PDF
- tailored .tex
12. User sees:
"Did you apply using this resume?"
13. If user clicks Yes:
- save application locally
14. User can open Application Tracker.
15. Application Tracker shows saved applications.
16. User can:
- edit status
- edit notes
- delete application
- export applications as CSV or Excel.
============================================================
3. REQUIRED MODES
============================================================
Implement both modes.
------------------------------------------------------------
A. Truthful Candidate Mode
------------------------------------------------------------
Purpose:
Real candidate resume tailoring.
Rules:
- Preserve personal details.
- Preserve education institutions.
- Preserve degrees.
- Preserve GPA.
- Preserve education dates.
- Preserve employer/company names.
- Preserve employment dates.
- Preserve locations.
- Preserve LaTeX template structure.
- Role title can only be changed slightly if truthful.
- Rewrite only:
- summary
- experience bullets
- project descriptions
- skills
- technologies line if present
- Do not invent:
- companies
- tools
- metrics
- responsibilities
- leadership
- platform experience
- production claims
- Add only skills supported by resume evidence.
- If a JD keyword is unsupported, omit it or phrase carefully only if related evidence exists.
- Output should be truthful, realistic, ATS-aligned, and recruiter-readable.
Examples of acceptable truthful role title refinement:
- Software Engineer -> Backend Software Engineer
- Data Analyst -> Analytics Engineer
- Graduate Assistant -> Technical Support Graduate Assistant
Examples not allowed in Truthful Candidate Mode:
- Cashier -> Machine Learning Engineer
- Teaching Assistant -> Senior Software Engineer
- QA Intern -> Cloud Architect
- Data Entry Clerk -> Product Manager
------------------------------------------------------------
B. Synthetic ATS Test Mode
------------------------------------------------------------
Purpose:
Authorized synthetic ATS testing.
Rules:
- This mode is for synthetic ATS test profiles.
- The input resume acts as LaTeX template and baseline profile.
- The system may transform candidate profile across domains.
- The system may rewrite:
- role title
- summary
- experience bullets
- projects
- skills
- technologies line
- The system may fabricate synthetic experience when needed.
- Synthetic content must remain realistic for:
- years of experience
- employment duration
- education timeline
- target role seniority
- target role domain
- Do not create absurd seniority inflation.
- Do not make an early-career candidate sound like:
- director
- VP
- principal architect
- staff engineer
- executive
unless a future explicit setting allows it.
- Preserve original LaTeX structure.
- Preserve personal details, education, employer names, dates, and locations by default.
- Mark records from this mode:
syntheticTest = true
Examples allowed in Synthetic ATS Test Mode:
- Software Engineer -> Product Manager
- Software Engineer -> Supply Chain Analyst
- Software Engineer -> Business Analyst
- QA Intern -> Cloud Engineer
- Backend Engineer -> AI Builder
- Graduate Assistant -> Customer Success Analyst
- Data Analyst -> Product Operations Analyst
- Teacher -> Learning Experience Designer
- Support Engineer -> Solutions Engineer
Bad synthetic claim for an early-career candidate:
"Led global supply chain transformation across 40 countries and managed a $50M logistics budget."
Good synthetic claim:
"Analyzed procurement, fulfillment, and inventory datasets to identify delivery delays, summarize vendor performance trends, and support weekly operational reporting for stakeholders."
Core rule:
Role transformation is allowed.
Seniority inflation is not allowed.
============================================================
4. GENERIC BEHAVIOR REQUIREMENT
============================================================
The system must work for any:
- candidate
- LaTeX resume
- company
- job description
- role
- industry
- seniority level
- mode
- transformation level
Runtime behavior must be derived dynamically.
Do not assume:
- the candidate is a software engineer
- the target job is technical
- the company is known
- the JD contains a job ID
- the resume has exactly one employer
- the resume uses one exact LaTeX template
- the target role requires AI
- the target role requires any specific technology
At runtime:
- Extract candidate identity from the LaTeX.
- Extract company, role, job ID, seniority, skills, responsibilities, and domain from the JD.
- Extract existing candidate evidence from the resume.
- Use mode rules to decide how far transformation can go.
- Rewrite only mutable blocks.
- Preserve locked fields.
- Compile and validate final output.
============================================================
5. CORE TECHNICAL PRINCIPLE
============================================================
The LLM must NOT rewrite the whole LaTeX document from scratch.
Correct architecture:
1. Store original LaTeX unchanged.
2. Create internal working copy.
3. Identify locked fields.
4. Identify mutable blocks.
5. Replace mutable blocks with internal placeholders.
6. Send only mutable blocks + JD extraction + resume evidence + retrieved RAG examples to LLM.
7. LLM returns structured JSON only.
8. Backend renders final LaTeX by inserting generated blocks into original structure.
9. Backend validates locked fields.
10. Backend compiles PDF.
11. Backend extracts PDF text.
12. Backend scores ATS quality.
13. Backend saves artifacts locally.
Keep three versions:
1. original_latex
Exact user upload/paste.
Never modify.
2. template_with_placeholders
Internal only.
Do not show user unless debugging.
3. tailored_latex
Final user-facing LaTeX.
============================================================
6. LOCKED AND MUTABLE FIELDS
============================================================
Locked by default:
- candidate name
- email
- phone
- LinkedIn
- GitHub
- portfolio
- personal website
- education school names
- degree names
- GPA
- education dates
- employer/company names
- employment dates
- locations
- certifications and dates, unless future setting allows mutation
- achievements section by default
- LaTeX preamble
- documentclass
- packages
- custom commands
- section order
- layout structure
Mutable:
- summary
- experience role title
- truthful mode: minor truthful changes only
- synthetic mode: full role/domain transformation allowed
- experience technologies line
- experience bullets
- project names
- project tech stacks
- project descriptions
- skills section
- optional profile/objective section if present
============================================================
7. FRONTEND UI
============================================================
Build a clean dark-themed UI.
Home / Resume Tailor screen:
Inputs:
1. Upload .tex file
2. Paste LaTeX source textarea
3. Job description textarea
4. Company name optional
5. Role name optional
6. Job ID optional
7. Tailoring mode selector:
- Truthful Candidate
- Synthetic ATS Test
8. Transformation level selector:
- Same-role optimization
- Adjacent-role transformation
- Full domain transformation
9. Preserve options:
- Preserve personal details
- Preserve education
- Preserve employer names
- Preserve employment dates
- Preserve LaTeX structure
Default preserve options:
all true.
Button:
- Tailor Resume
Loading state:
Show progress:
- Parsing LaTeX
- Extracting job requirements
- Extracting resume evidence
- Retrieving examples
- Generating variants
- Judging variants
- Validating LaTeX
- Compiling PDF
- Scoring ATS quality
- Saving files
Success result panel:
- final score
- ATS keyword coverage
- JD alignment
- realism
- seniority fit
- LaTeX validity
- page count
- locked field status
- included keywords
- missing keywords
- warnings
- Download PDF
- Download .tex
- Did you apply using this resume? Yes / No
Application Tracker screen:
- stat cards:
- Total
- Active
- Offers
- Rejected / Withdrawn
- filters:
- company
- status
- table:
- Applied Date
- Company
- Candidate
- Role
- Job ID
- Resume
- Status
- Notes
- Actions
- actions:
- update status
- edit notes
- delete
- export CSV or Excel
Statuses:
- Applied
- Screening
- Interview
- Assessment
- Offer
- Rejected
- Withdrawn
Active count:
Applied + Screening + Interview + Assessment
Rejected / Withdrawn count:
Rejected + Withdrawn
============================================================
8. LOCAL STORAGE
============================================================
Implement local-first storage with provider interfaces.
Create:
interface StorageProvider {
saveTailoringJob(job: TailoringJob): Promise<TailoringJob>
getTailoringJob(id: string): Promise<TailoringJob | null>
listTailoringJobs(userId: string): Promise<TailoringJob[]>
saveApplication(application: Application): Promise<Application>
listApplications(userId: string): Promise<Application[]>
updateApplication(id: string, patch: Partial<Application>): Promise<Application>
deleteApplication(id: string): Promise<void>
}
Implement:
LocalStorageProvider
Use local directory:
/data
/jobs
/{tailoringJobId}
original.tex
template_with_placeholders.tex
tailored.tex
tailored.pdf
quality_report.json
metadata.json
/applications.json
/rag_examples.json
Every MVP record:
userId = "local_user_001"
Do not put storage logic directly in API routes.
Always use StorageProvider.
============================================================
9. FUTURE DATABASE ARCHITECTURE
============================================================
Do not implement now, but design interfaces for this future:
MongoDB Atlas:
- core user/product data only
- users
- tailoring_jobs
- applications
- resume metadata
- original/tailored LaTeX
- quality reports
Postgres + pgvector:
- RAG only
- transformation examples
- embeddings
- similarity search
- before/after examples
- tailoring patterns
Auth0:
- login later
Current local MVP:
- no Auth0
- no MongoDB
- no Postgres
- local JSON/filesystem only
============================================================
10. RAG REQUIREMENTS
============================================================
Implement local RAG now.
Do not implement Postgres yet.
Do not implement MongoDB RAG.
Do not hardcode any RAG example into every prompt.
RAG must retrieve examples only when similar to the current input.
Create:
interface VectorStoreProvider {
addExample(example: TransformationExample): Promise<void>
retrieveSimilarTransformations(
query: TransformationQuery,
filters: TransformationFilters,
limit: number
): Promise<TransformationExample[]>
}
Implement:
LocalVectorStoreProvider
Local RAG behavior:
- store examples in /data/rag_examples.json
- examples are optional
- retrieve examples using:
- keyword overlap
- target role similarity
- source role family similarity
- transformation level match
- mode match
- quality score
- LaTeX template type similarity
- return top 3 examples only if similarity passes a threshold
- if no relevant examples exist, return empty array
- do not block tailoring if RAG fails
- do not inject unrelated examples into prompt
- current resume and current JD are always the source of truth
TransformationExample type:
{
id: string
sourceRoleFamily: string
targetRoleFamily: string
targetRoleName: string
companyName: string | null
mode: "truthful" | "synthetic_ats_test"
transformationLevel: "same_role" | "adjacent_role" | "full_domain_shift"
jdKeywords: string[]
latexTemplateType: string
beforeBlocks: object
afterBlocks: object
qualityScore: number
notes: string
embeddingText: string
createdAt: string
}
For MVP:
- RAG may start empty.
- Optional test fixture examples are allowed, but they must not be forced into every runtime prompt.
- If using example fixtures, store them in /data/rag_examples.json and retrieve only by similarity.
Good behavior:
- If current JD is Supply Chain Analyst, retrieve supply chain/analyst examples if available.
- If current JD is Product Manager, retrieve PM examples if available.
- If current JD is AI Engineer, retrieve AI examples if available.
- If no similar examples exist, return empty RAG context.
Bad behavior:
- Always injecting one fixed company/job example into every generation.
- Using unrelated RAG examples.
- Letting RAG override the current JD or resume.
Use retrieved examples in generation prompt as:
Retrieved high-quality examples:
{{RAG_EXAMPLES}}
If no examples:
Retrieved high-quality examples:
[]
Do not expose RAG examples to user.
============================================================
11. LANGCHAIN ORCHESTRATION
============================================================
Use LangChain for orchestration where practical.
If project is TypeScript:
use LangChain JS.
If project backend is Python:
use LangChain Python.
Follow the existing project stack.
Use LangChain for:
- prompt templates
- structured output parsing
- model routing abstraction where practical
- sequential chain orchestration
- retry parsing
- traceable pipeline steps
Do NOT build an uncontrolled autonomous agent.
Build deterministic orchestration:
TailorResumeChain:
1. JDExtractionChain
2. ResumeEvidenceChain
3. RAGQueryGenerationChain
4. RAGRetrievalStep
5. VariantGenerationChain
6. VariantJudgeChain
7. RepairChain
8. RenderLatexStep
9. ValidationStep
10. CompileStep
11. PDFTextExtractionStep
12. QualityScoreStep
13. SaveArtifactsStep
The chain should pass a typed state object:
TailorPipelineState:
{
input,
parsedResume,
lockedFields,
mutableBlocks,
placeholderTemplate,
jdProfile,
resumeEvidence,
ragQueries,
ragExamples,
variants,
judgeResult,
selectedBlocks,
tailoredLatex,
validationReport,
compileResult,
pdfText,
qualityReport,
savedJob
}
Use schema validation for all LLM outputs.
If using TypeScript:
- use Zod schemas.
Define schemas for:
- JDProfile
- ResumeEvidence
- RAGQueries
- GeneratedVariant
- VariantJudgeResult
- RepairResult
- QualityReport
If JSON parsing fails:
- retry once with a JSON repair instruction
- if still fails, return clean error
============================================================
12. BACKEND API ROUTES
============================================================
Implement:
POST /api/tailor
Input:
{
"latex": string,
"jobDescription": string,
"companyName": string | null,
"roleName": string | null,
"jobId": string | null,
"mode": "truthful" | "synthetic_ats_test",
"transformationLevel": "same_role" | "adjacent_role" | "full_domain_shift",
"preserve": {
"personalDetails": boolean,
"education": boolean,
"employerNames": boolean,
"employmentDates": boolean,
"latexStructure": boolean
}
}
Output:
{
"tailoringJobId": string,
"tailoredLatex": string,
"pdfUrl": string,
"texUrl": string,
"filename": string,
"companyName": string,
"roleName": string,
"jobId": string | null,
"candidateName": string | null,
"qualityReport": object
}
GET /api/tailor/:id/download/pdf
Return generated PDF.
GET /api/tailor/:id/download/tex
Return generated tailored .tex.
POST /api/applications
Save application.
GET /api/applications
List applications for MOCK_USER_ID.
PATCH /api/applications/:id
Update status or notes.
DELETE /api/applications/:id
Delete application.
GET /api/applications/export
Export CSV or Excel.
CSV is acceptable for MVP.
============================================================
13. TYPES
============================================================
Create strict types.
TailoringMode:
"truthful" | "synthetic_ats_test"
TransformationLevel:
"same_role" | "adjacent_role" | "full_domain_shift"
ApplicationStatus:
"Applied" | "Screening" | "Interview" | "Assessment" | "Offer" | "Rejected" | "Withdrawn"
PreserveOptions:
{
personalDetails: boolean
education: boolean
employerNames: boolean
employmentDates: boolean
latexStructure: boolean
}
TailoringJob:
{
id: string
userId: string
mode: TailoringMode
transformationLevel: TransformationLevel
companyName: string | null
roleName: string | null
jobId: string | null
candidateName: string | null
originalLatex: string
tailoredLatex: string
originalTexPath: string
templatePath: string
tailoredTexPath: string
tailoredPdfPath: string
generatedFilename: string
jobDescriptionText: string
qualityReport: QualityReport
lockedFields: LockedFields
mutableBlocks: MutableBlocks
syntheticTest: boolean
createdAt: string
}
Application:
{
id: string
userId: string
tailoringJobId: string
appliedDate: string
companyName: string
candidateName: string
roleName: string
jobId: string | null
resumeFilename: string
status: ApplicationStatus
notes: string
syntheticTest: boolean
createdAt: string
updatedAt: string
}
QualityReport:
{
atsKeywordCoverage: number
jdAlignment: number
realism: number
seniorityFit: number
latexValidity: number
onePageFit: number
lockedFieldIntegrity: number
recruiterReadability: number
overclaimRisk: number
finalScore: number
pageCount: number
compileStatus: "success" | "failed"
missingKeywords: string[]
includedKeywords: string[]
warnings: string[]
errors: string[]
}
ParsedResume:
{
candidateName: string | null
sections: object
lockedFields: LockedFields
mutableBlocks: MutableBlocks
latexTemplateType: string
}
JDProfile:
{
company_name: string | null
role_name: string
job_id: string | null
seniority: "intern" | "new_grad" | "entry" | "mid" | "senior" | "unknown"
role_family: string
core_mission: string
required_skills: string[]
preferred_skills: string[]
technical_keywords: string[]
business_keywords: string[]
customer_facing_keywords: string[]
responsibilities: string[]
tools_platforms: string[]
ats_keywords: string[]
exact_phrases: string[]
must_avoid_claims_without_evidence: string[]
resume_tone: string
}
ResumeEvidence:
{
candidate_name: string | null
years_experience: number | null
current_seniority: string
current_role_family: string
strong_technical_evidence: string[]
ai_evidence: string[]
customer_facing_evidence: string[]
project_evidence: string[]
domain_evidence: string[]
supported_jd_keywords: string[]
unsupported_jd_keywords: string[]
safe_keywords_to_add: string[]
risky_keywords: string[]
seniority_constraints: string[]
one_page_constraints: string[]
}
============================================================
14. LATEX PARSER
============================================================
Create utilities:
parseLatexResume(latex: string): ParsedResume
extractLockedFields(
latex: string,
preserve: PreserveOptions
): LockedFields
extractMutableBlocks(latex: string): MutableBlocks
createPlaceholderTemplate(
latex: string,
mutableBlocks: MutableBlocks
): {
templateWithPlaceholders: string
placeholderMap: PlaceholderMap
}
renderTailoredLatex(
originalLatex: string,
placeholderMap: PlaceholderMap,
generatedBlocks: GeneratedBlocks
): string
validateLockedFields(
originalLatex: string,
tailoredLatex: string,
lockedFields: LockedFields
): ValidationResult
Support common resume commands:
- \section{Summary}
- \section{Education}
- \section{Experience}
- \section{Projects}
- \section{Skills}
- \section{Achievements}
- \resumeSubheading
- \resumeItemListStart
- \resumeItemListEnd
- \resumeItem
- \resumeSubItem
- \href
- tabular* heading blocks
Support common Jake-style/custom LaTeX resume templates.
Identify:
- contact heading
- candidate name
- email
- phone
- links
- summary
- education locked
- experience entries
- company names locked
- dates locked
- locations locked
- role title mutable depending mode
- technologies line mutable
- experience bullets mutable
- projects mutable
- skills mutable
- achievements locked by default
Parser must be generic and not tied to one candidate or template only.
If parser cannot confidently identify sections:
- return clean error
- show user that resume format could not be parsed
- do not generate broken output
============================================================
15. PLACEHOLDER STRATEGY
============================================================
Internal placeholders only.
Example internal template:
\section{Summary}
%%__SUMMARY_BLOCK__%%
\resumeSubheading
{Company Name}{Employment Dates}
{%%__EXP_001_TITLE__%%}{Location}
\resumeItemListStart
%%__EXP_001_TECHNOLOGIES__%%
%%__EXP_001_BULLET_001__%%
%%__EXP_001_BULLET_002__%%
\resumeItemListEnd
%%__PROJECT_001_BLOCK__%%
%%__PROJECT_002_BLOCK__%%
%%__SKILLS_BLOCK__%%
Do not modify original upload.
Do not show placeholders to user.
LLM returns JSON only.
Backend renders final LaTeX.
============================================================
16. LLM MODEL CLIENT
============================================================
Create a generic model client.
Environment variables:
OPENAI_API_KEY=
GROQ_API_KEY=
PRIMARY_CHEAP_MODEL=
PRIMARY_REWRITE_MODEL=
PREMIUM_MODEL=
Suggested:
PRIMARY_CHEAP_MODEL = cheap extraction model
PRIMARY_REWRITE_MODEL = strong rewrite model, e.g. Groq GPT-OSS-120B
PREMIUM_MODEL = GPT-5.2 or GPT-5.5 if configured
Do not hardcode model names in business logic.
Create:
callJsonModel({
modelTier: "cheap" | "rewrite" | "premium",
systemPrompt: string,
userPrompt: string,
schema?: object,
temperature?: number
})
Use:
- JD extraction: cheap
- evidence extraction: cheap
- RAG query generation: cheap
- variant generation: rewrite
- judge: rewrite
- repair: rewrite
- premium fallback only if configured and needed
Escalate to premium if:
- final score < 8.8
- JSON repeatedly fails
- LaTeX compile fails after repair
- locked fields change after repair
- page count remains > 1 after compression
- judge says quality is poor
============================================================
17. LLM PROMPTS
============================================================
Implement these prompts.
------------------------------------------------------------
PROMPT 1: JD EXTRACTION
------------------------------------------------------------
SYSTEM:
You are a strict job description parser for a generic resume tailoring and authorized ATS testing platform.
Return only valid JSON.
Do not generate resume content.
Do not assume any company, role, or technology unless present in the provided job description.
USER:
Extract the target candidate profile from this job description.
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
------------------------------------------------------------
PROMPT 2: RESUME EVIDENCE EXTRACTION
------------------------------------------------------------
SYSTEM:
You extract candidate evidence from parsed LaTeX resumes for a generic resume tailoring and ATS testing platform.
Return only valid JSON.
Do not rewrite resume content.
Do not fabricate anything in this step.
USER:
Analyze the parsed resume and identify what evidence supports the target JD.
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
------------------------------------------------------------
PROMPT 3: RAG QUERY GENERATION
------------------------------------------------------------
SYSTEM:
You create retrieval queries for high-quality resume transformation examples.
Return only valid JSON.
Do not include company-specific assumptions unless present in the current JD or resume.
USER:
Create 3 retrieval queries for similar transformation examples.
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
------------------------------------------------------------
PROMPT 4: VARIANT GENERATION
------------------------------------------------------------
SYSTEM:
You are an elite technical resume tailoring engine for a generic authorized ATS testing platform.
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
10. Escape LaTeX special characters where needed:
%, &, _, $, #
11. Do not break commands like \resumeItem, \resumeSubItem, \textbf, \textit, \href.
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
USER:
Generate 3 variants:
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
------------------------------------------------------------
PROMPT 5: VARIANT JUDGE
------------------------------------------------------------
SYSTEM:
You are a strict resume quality judge for a generic authorized ATS testing and resume tailoring system.
Return only valid JSON.
Do not prefer any fixed company, role, or technology. Judge only against the current JD, resume evidence, mode, and transformation level.
USER:
Score each generated resume variant.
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
------------------------------------------------------------
PROMPT 6: REPAIR
------------------------------------------------------------
SYSTEM:
You repair generated resume blocks.
Return valid JSON only.
Do not rewrite from scratch unless necessary.
Do not introduce unrelated company, role, or technology assumptions.
USER:
Generated resume failed validation.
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
============================================================
18. LATEX OUTPUT FORMAT
============================================================
If original uses:
\resumeItem{}
{Bullet text}
Generated bullet must be compatible.
If original uses:
\resumeSubItem{Project Name:}{
Project description
}
Generated project must be compatible.
No markdown fences.
No raw JSON inside LaTeX.
No explanations inside LaTeX.
Escape:
% as \%
& as \&
_ as \_
$ as \$
# as \#
Preserve:
\textbf{}
\textit{}
\href{}{}
\resumeItem{}{}
\resumeSubItem{}{}
============================================================
19. VALIDATION
============================================================
Implement programmatic validation.
1. Locked field integrity
Compare original locked fields to tailored LaTeX.
Fail if locked field missing or changed.
2. Basic LaTeX syntax
Check:
- balanced braces
- begin/end counts
- \resumeItemListStart and \resumeItemListEnd counts
- \resumeSubHeadingListStart and \resumeSubHeadingListEnd counts
- no markdown fences
- no accidental JSON inserted
3. Dangerous LaTeX
Reject/sanitize:
- \write18
- \input with external absolute paths
- \include with external absolute paths
- \openout
- \read
- obvious shell-escape abuse
4. Compile
Compile final .tex to PDF.
Preferred:
tectonic final_resume.tex
Fallback:
latexmk -pdf -interaction=nonstopmode final_resume.tex
No shell escape.
Use timeout.
Run in controlled job directory.
5. Page count
Use pdfinfo or equivalent.
If page count > 1, run compression/repair once.
6. PDF text extraction
Use pdftotext or PyMuPDF.
Extract final text.
Verify major keywords.
7. Link validation
Check:
- email preserved
- LinkedIn preserved
- GitHub preserved
- portfolio preserved
- href syntax valid
8. ATS keyword scoring
Compute:
- exact keyword hits
- normalized keyword hits
- required skill coverage
- preferred skill coverage
- technical keyword coverage
- business keyword coverage
- customer-facing keyword coverage
- missing required keywords
- included keywords
9. Realism checks
Flag:
- too-senior claims for years of experience
- huge budgets
- huge teams
- global executive ownership
- unsupported claims in truthful mode
- repeated keyword stuffing
- unnatural phrases
10. One-page compression
If PDF > 1 page:
- shorten summary
- reduce weakest bullet
- shorten project descriptions
- compact skills
- remove optional keywords
- recompile once
============================================================
20. QUALITY ACCEPTANCE
============================================================
Accept only if:
- LaTeX compiles
- PDF generated
- locked fields unchanged
- no broken hyperlinks
- no duplicate sections
- no malformed resumeItem/resumeSubItem
- content is recruiter-readable
- content is not keyword-stuffed
- output is aligned to the current JD, not a hardcoded role
Preferred thresholds:
- finalScore >= 8.8
- latexValidity = 10
- lockedFieldIntegrity = 10
- onePageFit >= 9
- overclaimRisk <= 3
If below:
- run targeted repair once
- revalidate
- if still below but PDF compiles, show warnings
- never silently return broken output
============================================================
21. PDF AND FILE NAMING
============================================================
Generate filenames dynamically.
Preferred:
User_Name_CompanyName_JobID.pdf
User_Name_CompanyName_JobID.tex
If job ID missing:
User_Name_CompanyName_RoleName.pdf
User_Name_CompanyName_RoleName.tex
Rules:
- replace spaces with underscores
- remove unsafe characters
- limit length
- infer company from JD if missing
- infer role from JD if missing
- if candidate missing, use Candidate
- never hardcode any candidate/company/role
Examples:
Candidate_Name_TargetCompany_REQ123.pdf
Candidate_Name_TargetCompany_TargetRole.pdf
============================================================
22. APPLICATION TRACKER
============================================================
After successful generation:
Show:
"Did you apply using this resume?"
If Yes:
Save local application.
Default:
userId = local_user_001
appliedDate = today
status = Applied
syntheticTest = true if mode is synthetic_ats_test
Application fields:
- id
- userId
- tailoringJobId
- appliedDate
- companyName
- candidateName
- roleName
- jobId
- resumeFilename
- status
- notes
- syntheticTest
- createdAt
- updatedAt
Tracker:
- read local applications
- update status
- update notes
- delete
- export CSV or Excel
============================================================
23. SECURITY
============================================================
Even local MVP must be safe.
- validate .tex input
- limit input size
- sanitize filenames
- do not execute arbitrary commands from user input
- compile in dedicated temp/job directory
- disable shell escape
- add compile timeout
- reject dangerous LaTeX commands
- do not expose arbitrary filesystem paths
- API returns controlled download URLs only
- no raw stack traces in UI
============================================================
24. ERROR RESPONSE
============================================================
Use:
{
"error": true,
"code": string,
"message": string,
"details": object | null
}
Friendly errors:
- Missing LaTeX input
- Missing job description
- Invalid LaTeX
- Could not parse sections
- LLM JSON parsing failed
- Tailoring failed
- LaTeX compile failed
- PDF generated but exceeds one page
- Locked fields changed
- Download file missing
- Application save failed
============================================================
25. TEST FIXTURES
============================================================
Test fixtures are allowed, but must never affect runtime behavior.
Create generic parser and validation tests using sample resumes and sample JDs.
Optional local fixtures may include:
- a sample software engineer resume + sample technical JD
- a sample analyst resume + sample business JD
- a sample student resume + sample internship JD
But do not hardcode:
- candidate name
- company name
- role name
- job ID
- keywords
- output bullets
- company-specific behavior
- role-specific behavior
All runtime values must come from user input and JD extraction.
Tests should verify:
- parser detects Summary
- parser detects Education locked
- parser detects employer/company names locked
- parser detects dates unchanged
- parser detects Experience bullets mutable
- parser detects Projects mutable
- parser detects Skills mutable
- contact unchanged
- education unchanged
- employer and dates unchanged
- tailored output aligns to the current test JD
- skills reflect the current test JD
- LaTeX compiles when a compiler is available
- application tracker can save generated application
============================================================
26. IMPLEMENTATION ORDER
============================================================
Inspect current codebase first.
Then implement the full local MVP in this order:
1. Types and constants
2. LocalStorageProvider
3. LocalVectorStoreProvider
4. LaTeX parser utilities
5. Placeholder creation/rendering
6. Validation utilities
7. LLM JSON model client
8. LangChain prompt templates and chains
9. TailorResumeChain orchestration
10. PDF compilation utility
11. PDF text extraction utility
12. ATS scoring utility
13. API routes
14. Frontend home/tailor screen
15. Result panel and downloads
16. Application tracker flow
17. Tests/fixtures
Do not implement Auth0.
Do not implement MongoDB.
Do not implement Postgres.
Do not implement cloud storage.
============================================================
27. FIRST DELIVERABLE
============================================================
After implementation, the app must support:
- paste/upload LaTeX
- paste JD
- select mode
- select transformation level
- click Tailor Resume
- local RAG retrieval
- LangChain orchestration
- 3 variant generation
- judge best variant
- repair if needed
- render tailored LaTeX
- compile PDF
- show quality report
- download PDF
- download .tex
- save application locally
- view application tracker
- export applications
Preserve existing dark UI style where possible.
Use clean production-ready code.
Add tests for parser, validators, and generic fixtures where practical.
Before coding:
1. Inspect the repo.
2. Tell me the current stack:
- frontend framework
- backend framework
- package manager
- whether LangChain is installed
- whether PDF/LaTeX tooling is available
3. Then implement using the existing stack instead of creating a new app from scratch.


