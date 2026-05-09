import type {
  Application,
  ApplicationStatus,
  ErrorEnvelope,
  TailorRequest,
  TailorResponse,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8787";

export class ApiError extends Error {
  envelope: ErrorEnvelope;
  status: number;
  constructor(status: number, envelope: ErrorEnvelope) {
    super(envelope.message);
    this.name = "ApiError";
    this.envelope = envelope;
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  const text = await res.text();
  let body: unknown = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      // Keep as text
    }
  }
  if (!res.ok) {
    const env =
      body && typeof body === "object" && "code" in (body as object)
        ? (body as ErrorEnvelope)
        : ({
            error: true,
            code: "UNKNOWN",
            message: res.statusText || "Request failed",
            details: body,
          } as ErrorEnvelope);
    throw new ApiError(res.status, env);
  }
  return body as T;
}

// ---------------------------------------------------------------------------
// Endpoints
// ---------------------------------------------------------------------------

export function tailor(req: TailorRequest): Promise<TailorResponse> {
  return request<TailorResponse>("/api/tailor", {
    method: "POST",
    body: JSON.stringify(req),
  });
}

export function tailorPdfUrl(jobId: string): string {
  return `${API_BASE}/api/tailor/${encodeURIComponent(jobId)}/download/pdf`;
}

export function tailorTexUrl(jobId: string): string {
  return `${API_BASE}/api/tailor/${encodeURIComponent(jobId)}/download/tex`;
}

export function listApplications(): Promise<Application[]> {
  return request<Application[]>("/api/applications");
}

export function createApplication(
  tailoringJobId: string,
  notes = ""
): Promise<Application> {
  return request<Application>("/api/applications", {
    method: "POST",
    body: JSON.stringify({ tailoringJobId, notes }),
  });
}

export function updateApplication(
  id: string,
  patch: { status?: ApplicationStatus; notes?: string }
): Promise<Application> {
  return request<Application>(`/api/applications/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

export function deleteApplication(id: string): Promise<{ deleted: boolean }> {
  return request<{ deleted: boolean }>(
    `/api/applications/${encodeURIComponent(id)}`,
    { method: "DELETE" }
  );
}

export function exportApplicationsCsvUrl(): string {
  return `${API_BASE}/api/applications/export`;
}

export function health(): Promise<{
  status: string;
  llm: { mock_fallback_active: boolean };
}> {
  return request("/api/health");
}
