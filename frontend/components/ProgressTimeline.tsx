"use client";

import { ReactNode } from "react";

export interface PipelineStep {
  id: string;
  label: string;
  state: "pending" | "running" | "done" | "error";
  detail?: string;
}

export const DEFAULT_STEPS: Readonly<Pick<PipelineStep, "id" | "label">[]> = [
  { id: "parse", label: "Parsing LaTeX" },
  { id: "jd", label: "Extracting job requirements" },
  { id: "evidence", label: "Extracting resume evidence" },
  { id: "rag", label: "Retrieving examples" },
  { id: "variants", label: "Generating variants" },
  { id: "judge", label: "Judging variants" },
  { id: "validate", label: "Validating LaTeX" },
  { id: "compile", label: "Compiling PDF" },
  { id: "score", label: "Scoring ATS quality" },
  { id: "save", label: "Saving files" },
] as const;

export function ProgressTimeline({ steps }: { steps: PipelineStep[] }) {
  return (
    <ol className="space-y-2">
      {steps.map((step) => (
        <li key={step.id} className="flex items-start gap-3">
          <Indicator state={step.state} />
          <div>
            <div
              className={
                step.state === "done"
                  ? "text-ink-100 text-sm"
                  : step.state === "running"
                    ? "text-accent-400 text-sm font-medium"
                    : step.state === "error"
                      ? "text-danger-400 text-sm font-medium"
                      : "text-ink-400 text-sm"
              }
            >
              {step.label}
            </div>
            {step.detail && (
              <div className="text-xs text-ink-400 mt-0.5">{step.detail}</div>
            )}
          </div>
        </li>
      ))}
    </ol>
  );
}

function Indicator({ state }: { state: PipelineStep["state"] }): ReactNode {
  if (state === "done") {
    return (
      <span className="mt-0.5 h-4 w-4 rounded-full bg-success-500/20 text-success-400 flex items-center justify-center">
        <svg viewBox="0 0 16 16" className="h-3 w-3 fill-current">
          <path d="M6.564 12.182 2.93 8.55l1.06-1.06 2.575 2.574 5.475-5.474 1.06 1.06z" />
        </svg>
      </span>
    );
  }
  if (state === "running") {
    return (
      <span className="mt-1 h-3 w-3 rounded-full border-2 border-accent-500 border-t-transparent animate-spin" />
    );
  }
  if (state === "error") {
    return (
      <span className="mt-0.5 h-4 w-4 rounded-full bg-danger-500/20 text-danger-400 flex items-center justify-center">
        <svg viewBox="0 0 16 16" className="h-3 w-3 fill-current">
          <path d="M8 1.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13Zm-.75 3.5h1.5v4.5h-1.5V5Zm0 5.5h1.5v1.5h-1.5v-1.5Z" />
        </svg>
      </span>
    );
  }
  return <span className="mt-1 h-3 w-3 rounded-full bg-ink-700" />;
}
