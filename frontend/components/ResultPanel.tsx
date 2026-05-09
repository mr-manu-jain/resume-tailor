"use client";

import { useCallback, useState } from "react";
import { tailorPdfUrl, tailorTexUrl, createApplication } from "@/lib/api";
import type { QualityReport, TailorResponse } from "@/lib/types";

const SCORE_KEYS: { key: keyof QualityReport; label: string }[] = [
  { key: "atsKeywordCoverage", label: "ATS keyword coverage" },
  { key: "jdAlignment", label: "JD alignment" },
  { key: "realism", label: "Realism" },
  { key: "seniorityFit", label: "Seniority fit" },
  { key: "latexValidity", label: "LaTeX validity" },
  { key: "onePageFit", label: "One-page fit" },
  { key: "lockedFieldIntegrity", label: "Locked field integrity" },
  { key: "recruiterReadability", label: "Recruiter readability" },
  { key: "overclaimRisk", label: "Overclaim risk (lower=better)" },
];

export function ResultPanel({ result }: { result: TailorResponse }) {
  const q = result.qualityReport;
  const [appliedSaved, setAppliedSaved] = useState(false);
  const [savingApp, setSavingApp] = useState(false);
  const [savingError, setSavingError] = useState<string | null>(null);

  const onSaveApplication = useCallback(async () => {
    setSavingError(null);
    setSavingApp(true);
    try {
      await createApplication(result.tailoringJobId);
      setAppliedSaved(true);
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Failed to save application.";
      setSavingError(message);
    } finally {
      setSavingApp(false);
    }
  }, [result.tailoringJobId]);

  return (
    <div className="space-y-5">
      {/* Headline */}
      <div className="card flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="text-xs uppercase tracking-wider text-ink-400">
            Tailoring complete
          </div>
          <h3 className="text-lg font-semibold mt-0.5">
            {result.candidateName ?? "Candidate"} · {result.companyName} ·{" "}
            {result.roleName}
            {result.jobId ? <span className="text-ink-300"> · {result.jobId}</span> : null}
          </h3>
          <p className="text-xs text-ink-400 mt-1 font-mono">{result.filename}</p>
        </div>
        <div className="flex items-center gap-3">
          <div className="text-right">
            <div className="text-3xl font-semibold tabular-nums">
              {q.finalScore.toFixed(2)}
              <span className="text-ink-400 text-base">/10</span>
            </div>
            <div className="text-xs text-ink-400">Final score</div>
          </div>
        </div>
      </div>

      {/* Sub-scores */}
      <div className="card">
        <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
          {SCORE_KEYS.map(({ key, label }) => {
            const value = q[key] as number;
            return <ScoreTile key={key as string} label={label} value={value} />;
          })}
        </div>
        <div className="mt-4 grid sm:grid-cols-3 gap-3">
          <Stat label="Page count" value={`${q.pageCount} pg`} />
          <Stat
            label="Compile status"
            value={q.compileStatus}
            tone={
              q.compileStatus === "success"
                ? "success"
                : q.compileStatus === "skipped"
                  ? "warning"
                  : "danger"
            }
          />
          <Stat
            label="Locked fields"
            value={`${q.lockedFieldIntegrity.toFixed(0)}/10`}
            tone={q.lockedFieldIntegrity >= 9.5 ? "success" : "warning"}
          />
        </div>
      </div>

      {/* Keywords + warnings */}
      <div className="grid lg:grid-cols-2 gap-5">
        <KeywordList
          title="Included keywords"
          words={q.includedKeywords}
          tone="success"
        />
        <KeywordList
          title="Missing required / ATS keywords"
          words={q.missingKeywords}
          tone="warning"
          emptyHint="Nothing missing — JD coverage is complete."
        />
      </div>

      {(q.warnings.length > 0 || q.errors.length > 0) && (
        <div className="card space-y-2">
          {q.warnings.map((w, i) => (
            <div key={`w-${i}`} className="text-sm text-warning-400">
              ⚠ {w}
            </div>
          ))}
          {q.errors.map((e, i) => (
            <div key={`e-${i}`} className="text-sm text-danger-400">
              ✗ {e}
            </div>
          ))}
        </div>
      )}

      {/* Downloads + apply */}
      <div className="card space-y-4">
        <div className="flex flex-wrap items-center gap-3">
          <a
            className="btn-primary"
            href={tailorPdfUrl(result.tailoringJobId)}
            target="_blank"
            rel="noreferrer"
          >
            Download PDF
          </a>
          <a
            className="btn-secondary"
            href={tailorTexUrl(result.tailoringJobId)}
            target="_blank"
            rel="noreferrer"
          >
            Download .tex
          </a>
        </div>
        <div className="border-t border-ink-700 pt-4">
          <div className="text-sm text-ink-100 mb-2">
            Did you apply using this resume?
          </div>
          {appliedSaved ? (
            <div className="pill-success">
              Saved to Application Tracker. View it under{" "}
              <a className="underline ml-1" href="/applications">
                Applications
              </a>
              .
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <button
                type="button"
                className="btn-primary"
                disabled={savingApp}
                onClick={onSaveApplication}
              >
                {savingApp ? "Saving…" : "Yes, save application"}
              </button>
              <button
                type="button"
                className="btn-ghost"
                onClick={() => setAppliedSaved(true)}
              >
                No
              </button>
            </div>
          )}
          {savingError && (
            <p className="text-xs text-danger-400 mt-2">{savingError}</p>
          )}
        </div>
      </div>
    </div>
  );
}

function ScoreTile({ label, value }: { label: string; value: number }) {
  const pct = Math.max(0, Math.min(10, value)) * 10;
  const isLowerBetter = label.toLowerCase().includes("risk");
  const tone =
    (isLowerBetter ? value <= 3 : value >= 8.5)
      ? "bg-success-500"
      : (isLowerBetter ? value <= 5 : value >= 7)
        ? "bg-warning-500"
        : "bg-danger-500";
  return (
    <div className="rounded-xl border border-ink-700 bg-ink-900 p-3">
      <div className="text-xs text-ink-400">{label}</div>
      <div className="mt-1 flex items-baseline gap-1.5">
        <div className="text-xl font-semibold tabular-nums">
          {value.toFixed(1)}
        </div>
        <div className="text-[10px] text-ink-500">/10</div>
      </div>
      <div className="mt-2 h-1.5 rounded-full bg-ink-800 overflow-hidden">
        <div
          className={`h-full ${tone}`}
          style={{ width: `${pct}%` }}
          aria-hidden
        />
      </div>
    </div>
  );
}

function Stat({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: "success" | "warning" | "danger";
}) {
  const cls =
    tone === "success"
      ? "pill-success"
      : tone === "warning"
        ? "pill-warning"
        : tone === "danger"
          ? "pill-danger"
          : "pill-default";
  return (
    <div className="rounded-xl border border-ink-700 bg-ink-900 p-3 flex items-center justify-between">
      <span className="text-xs text-ink-400">{label}</span>
      <span className={cls}>{value}</span>
    </div>
  );
}

function KeywordList({
  title,
  words,
  tone,
  emptyHint,
}: {
  title: string;
  words: string[];
  tone: "success" | "warning";
  emptyHint?: string;
}) {
  return (
    <div className="card">
      <h4 className="text-sm font-semibold mb-3 flex items-center justify-between">
        {title}
        <span className="text-xs text-ink-400 font-normal">
          {words.length} {words.length === 1 ? "term" : "terms"}
        </span>
      </h4>
      {words.length === 0 ? (
        <p className="text-xs text-ink-400">
          {emptyHint ?? "—"}
        </p>
      ) : (
        <div className="flex flex-wrap gap-1.5">
          {words.map((w) => (
            <span
              key={w}
              className={tone === "success" ? "pill-success" : "pill-warning"}
            >
              {w}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
