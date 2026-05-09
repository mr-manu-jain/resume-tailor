// Mirror of backend Pydantic types. Keep in sync when the backend changes.

export type TailoringMode = "truthful" | "synthetic_ats_test";

export type TransformationLevel =
  | "same_role"
  | "adjacent_role"
  | "full_domain_shift";

export type ApplicationStatus =
  | "Applied"
  | "Screening"
  | "Interview"
  | "Assessment"
  | "Offer"
  | "Rejected"
  | "Withdrawn";

export const ALL_STATUSES: readonly ApplicationStatus[] = [
  "Applied",
  "Screening",
  "Interview",
  "Assessment",
  "Offer",
  "Rejected",
  "Withdrawn",
] as const;

export const ACTIVE_STATUSES: readonly ApplicationStatus[] = [
  "Applied",
  "Screening",
  "Interview",
  "Assessment",
] as const;

export const CLOSED_STATUSES: readonly ApplicationStatus[] = [
  "Rejected",
  "Withdrawn",
] as const;

export interface PreserveOptions {
  personalDetails: boolean;
  education: boolean;
  employerNames: boolean;
  employmentDates: boolean;
  latexStructure: boolean;
}

export const DEFAULT_PRESERVE: PreserveOptions = {
  personalDetails: true,
  education: true,
  employerNames: true,
  employmentDates: true,
  latexStructure: true,
};

export interface TailorRequest {
  latex: string;
  jobDescription: string;
  companyName?: string | null;
  roleName?: string | null;
  jobId?: string | null;
  mode: TailoringMode;
  transformationLevel: TransformationLevel;
  preserve: PreserveOptions;
}

export interface QualityReport {
  atsKeywordCoverage: number;
  jdAlignment: number;
  realism: number;
  seniorityFit: number;
  latexValidity: number;
  onePageFit: number;
  lockedFieldIntegrity: number;
  recruiterReadability: number;
  overclaimRisk: number;
  finalScore: number;
  pageCount: number;
  compileStatus: "success" | "failed" | "skipped";
  missingKeywords: string[];
  includedKeywords: string[];
  warnings: string[];
  errors: string[];
}

export interface ErrorEnvelope {
  error: true;
  code: string;
  message: string;
  details?: unknown;
}

export interface TailorResponse {
  tailoringJobId: string;
  tailoredLatex: string;
  pdfUrl: string;
  texUrl: string;
  filename: string;
  companyName: string;
  roleName: string;
  jobId: string | null;
  candidateName: string | null;
  qualityReport: QualityReport;
  compileWarning?: ErrorEnvelope;
  onePageWarning?: ErrorEnvelope;
}

export interface Application {
  id: string;
  userId: string;
  tailoringJobId: string;
  appliedDate: string;
  companyName: string;
  candidateName: string;
  roleName: string;
  jobId: string | null;
  resumeFilename: string;
  status: ApplicationStatus;
  notes: string;
  syntheticTest: boolean;
  createdAt: string;
  updatedAt: string;
}
